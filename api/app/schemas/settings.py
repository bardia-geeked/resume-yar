from typing import Literal

from pydantic import BaseModel, Field, field_validator


def _validate_optional_http_url(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = value.strip()
    if not cleaned:
        return ""
    if not (cleaned.startswith("http://") or cleaned.startswith("https://")):
        raise ValueError("آدرس پایه باید با http:// یا https:// شروع شود")
    return cleaned.rstrip("/")


class LlmSettingsUpdate(BaseModel):
    api_key: str | None = Field(default=None, max_length=500)
    base_url: str | None = Field(default=None, max_length=500)
    model: str | None = Field(default=None, max_length=200)
    model_strong: str | None = Field(default=None, max_length=200)
    clear_api_key: bool = False

    @field_validator("base_url")
    @classmethod
    def check_base_url(cls, value: str | None) -> str | None:
        return _validate_optional_http_url(value)


class LlmSettingsTestRequest(BaseModel):
    api_key: str | None = Field(default=None, max_length=500)
    base_url: str | None = Field(default=None, max_length=500)
    model: str | None = Field(default=None, max_length=200)

    @field_validator("base_url")
    @classmethod
    def check_base_url(cls, value: str | None) -> str | None:
        return _validate_optional_http_url(value)


class LlmSettingsResponse(BaseModel):
    configured: bool
    source: Literal["user", "server", "unconfigured"]
    has_api_key: bool
    api_key_masked: str | None = None
    base_url: str
    model: str
    model_strong: str
    using_user_settings: bool
