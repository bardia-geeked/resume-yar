from dataclasses import dataclass
from typing import Literal

from sqlalchemy.orm import Session

from app.config import settings
from app.models.user import UserLlmSettings
from app.schemas.settings import LlmSettingsResponse, LlmSettingsUpdate

PLACEHOLDER_KEYS = {"", "your-api-key-here", "change-me", "sk-your-key"}


def is_placeholder_key(value: str | None) -> bool:
    cleaned = (value or "").strip()
    return cleaned in PLACEHOLDER_KEYS


def mask_api_key(value: str | None) -> str | None:
    cleaned = (value or "").strip()
    if not cleaned:
        return None
    if len(cleaned) <= 4:
        return "••••"
    if len(cleaned) <= 8:
        return f"••••{cleaned[-2:]}"
    return f"{cleaned[:4]}…{cleaned[-4:]}"


@dataclass(frozen=True)
class ResolvedLlmConfig:
    api_key: str
    base_url: str
    model: str
    model_strong: str
    configured: bool
    source: Literal["user", "server", "unconfigured"]
    has_user_api_key: bool
    user_api_key_masked: str | None
    using_user_settings: bool


def resolve_llm_config(db: Session | None, user_id: int | None) -> ResolvedLlmConfig:
    """Resolve effective LLM configuration for a user, falling back to server defaults."""
    row = db.get(UserLlmSettings, user_id) if (db is not None and user_id is not None) else None

    user_key = (row.api_key or "").strip() if row else ""
    if is_placeholder_key(user_key):
        user_key = ""
    user_base_url = (row.base_url or "").strip() if row else ""
    user_model = (row.model or "").strip() if row else ""
    user_model_strong = (row.model_strong or "").strip() if row else ""

    server_key = "" if is_placeholder_key(settings.user_llm_api_key) else settings.user_llm_api_key.strip()
    server_base_url = settings.user_llm_base_url.strip()
    server_model = settings.user_llm_model.strip()
    server_model_strong = settings.user_llm_model_strong.strip()

    using_user_settings = bool(user_key or user_base_url or user_model or user_model_strong)

    api_key = user_key or server_key
    base_url = user_base_url or server_base_url
    model = user_model or server_model

    if user_model_strong:
        model_strong = user_model_strong
    elif user_model or user_key or user_base_url:
        # Avoid sending a server-default strong model name to a user-chosen provider/model.
        model_strong = model
    else:
        model_strong = server_model_strong or model

    configured = bool(api_key and base_url and model)
    if not configured:
        source: Literal["user", "server", "unconfigured"] = "unconfigured"
    elif using_user_settings:
        source = "user"
    else:
        source = "server"

    return ResolvedLlmConfig(
        api_key=api_key,
        base_url=base_url,
        model=model,
        model_strong=model_strong,
        configured=configured,
        source=source,
        has_user_api_key=bool(user_key),
        user_api_key_masked=mask_api_key(user_key),
        using_user_settings=using_user_settings,
    )


def to_response(cfg: ResolvedLlmConfig) -> LlmSettingsResponse:
    return LlmSettingsResponse(
        configured=cfg.configured,
        source=cfg.source,
        has_api_key=cfg.has_user_api_key,
        api_key_masked=cfg.user_api_key_masked,
        base_url=cfg.base_url,
        model=cfg.model,
        model_strong=cfg.model_strong,
        using_user_settings=cfg.using_user_settings,
    )


def get_llm_settings_response(db: Session, user_id: int) -> LlmSettingsResponse:
    return to_response(resolve_llm_config(db, user_id))


def upsert_llm_settings(db: Session, user_id: int, body: LlmSettingsUpdate) -> LlmSettingsResponse:
    row = db.get(UserLlmSettings, user_id)
    if row is None:
        row = UserLlmSettings(user_id=user_id)
        db.add(row)

    if body.clear_api_key:
        row.api_key = None
    elif body.api_key is not None:
        cleaned_key = body.api_key.strip()
        if cleaned_key:
            row.api_key = cleaned_key

    if body.base_url is not None:
        row.base_url = body.base_url.strip() or None
    if body.model is not None:
        row.model = body.model.strip() or None
    if body.model_strong is not None:
        row.model_strong = body.model_strong.strip() or None

    db.commit()
    db.refresh(row)
    return get_llm_settings_response(db, user_id)


def delete_llm_settings(db: Session, user_id: int) -> LlmSettingsResponse:
    row = db.get(UserLlmSettings, user_id)
    if row is not None:
        db.delete(row)
        db.commit()
    return get_llm_settings_response(db, user_id)
