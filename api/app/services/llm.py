import json
from typing import TypeVar

from openai import OpenAI
from pydantic import BaseModel, ValidationError

from app.config import settings
from app.database import SessionLocal
from app.services.usage import LimitExceeded, assert_limits, current_user_id, estimate_cost, record_llm, spent_today

T = TypeVar("T", bound=BaseModel)

NO_FABRICATE = (
    "Never invent jobs, projects, skills, dates, metrics, or URLs. "
    "A skill may be listed only if a specific evidence item supports it. "
    "If evidence is missing, put the topic in gaps_mentioned or open_questions. "
    "Do not add courses or links that were not provided."
)


def _client() -> OpenAI:
    if not settings.user_llm_api_key or not settings.user_llm_base_url:
        raise RuntimeError("کلید یا آدرس مدل تنظیم نشده است")
    return OpenAI(api_key=settings.user_llm_api_key, base_url=settings.user_llm_base_url)


def structured_complete(
    schema: type[T],
    system: str,
    user: str,
    *,
    strong: bool = False,
) -> T:
    model = settings.user_llm_model_strong if strong and settings.user_llm_model_strong else settings.user_llm_model
    if not model:
        raise RuntimeError("نام مدل تنظیم نشده است")
    user_id = current_user_id.get()
    db = SessionLocal() if user_id else None
    try:
        if db is not None and user_id is not None:
            assert_limits(db, user_id)
        client = _client()
        sys = f"{system}\n\n{NO_FABRICATE}\nReply with JSON only matching the schema."
        last_error = ""
        for attempt in range(2):
            extra = f"\nPrevious JSON was invalid: {last_error}" if last_error else ""
            completion = client.chat.completions.create(
                model=model,
                temperature=0,
                response_format={"type": "json_object"},
                messages=[
                    {"role": "system", "content": sys + extra},
                    {"role": "user", "content": user},
                ],
            )
            usage = getattr(completion, "usage", None)
            tokens_in = int(getattr(usage, "prompt_tokens", 0) or 0)
            tokens_out = int(getattr(usage, "completion_tokens", 0) or 0)
            cost = estimate_cost(tokens_in, tokens_out, strong)
            if db is not None and user_id is not None:
                record_llm(db, user_id, tokens_in, tokens_out, cost, strong)
                if spent_today(db, user_id) >= settings.daily_cost_cap_usd:
                    pass
            raw = completion.choices[0].message.content or "{}"
            try:
                data = json.loads(raw)
                return schema.model_validate(data)
            except (json.JSONDecodeError, ValidationError) as exc:
                last_error = str(exc)
        raise ValueError(f"خروجی مدل نامعتبر بود: {last_error}")
    except LimitExceeded:
        raise
    finally:
        if db is not None:
            db.close()
