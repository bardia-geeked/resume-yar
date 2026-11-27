import json
from typing import TypeVar

from openai import OpenAI
from pydantic import BaseModel, ValidationError
from sqlalchemy.orm import Session

from app.config import settings
from app.database import SessionLocal
from app.schemas.settings import LlmSettingsTestRequest
from app.services.llm_settings import is_placeholder_key, resolve_llm_config
from app.services.usage import LimitExceeded, assert_limits, current_user_id, estimate_cost, record_llm, spent_today

T = TypeVar("T", bound=BaseModel)

NO_FABRICATE = (
    "Never invent jobs, projects, skills, dates, metrics, or URLs. "
    "A skill may be listed only if a specific evidence item supports it. "
    "If evidence is missing, put the topic in gaps_mentioned or open_questions. "
    "Do not add courses or links that were not provided."
)


def _client(api_key: str, base_url: str) -> OpenAI:
    if not api_key or not base_url:
        raise RuntimeError("کلید API یا آدرس پایه مدل تنظیم نشده است. از بخش «تنظیمات مدل» آن را وارد کنید.")
    return OpenAI(api_key=api_key, base_url=base_url)


def test_llm_connection(db: Session, user_id: int, override: LlmSettingsTestRequest | None = None) -> str:
    """Verify that the effective or submitted LLM credentials and model respond."""
    cfg = resolve_llm_config(db, user_id)
    override_key = (override.api_key or "").strip() if override and override.api_key else ""
    if is_placeholder_key(override_key):
        override_key = ""
    api_key = override_key or cfg.api_key
    base_url = ((override.base_url or "").strip() if override and override.base_url else "") or cfg.base_url
    model = ((override.model or "").strip() if override and override.model else "") or cfg.model

    if not api_key or not base_url:
        raise ValueError("کلید API و آدرس پایه مدل هر دو الزامی هستند")
    if not model:
        raise ValueError("نام مدل الزامی است")

    client = OpenAI(api_key=api_key, base_url=base_url, timeout=20.0)
    client.chat.completions.create(
        model=model,
        temperature=0,
        max_tokens=10,
        messages=[{"role": "user", "content": "Reply with OK"}],
    )
    return model


def structured_complete(
    schema: type[T],
    system: str,
    user: str,
    *,
    strong: bool = False,
) -> T:
    user_id = current_user_id.get()
    db = SessionLocal() if user_id else None
    try:
        cfg = resolve_llm_config(db, user_id)
        model = cfg.model_strong if strong and cfg.model_strong else cfg.model
        if not model:
            raise RuntimeError("نام مدل تنظیم نشده است. از بخش «تنظیمات مدل» آن را وارد کنید.")
        if db is not None and user_id is not None:
            assert_limits(db, user_id)
        client = _client(cfg.api_key, cfg.base_url)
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
