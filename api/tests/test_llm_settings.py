from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from pydantic import BaseModel

from app.config import settings
from app.services.llm import structured_complete
from app.services.usage import current_user_id


def _auth(client, email="user@example.com"):
    res = client.post("/api/auth/signup", json={"email": email, "password": "secret123"})
    assert res.status_code == 201
    return res.json()["access_token"]


def test_llm_settings_requires_auth(client):
    assert client.get("/api/settings/llm").status_code == 401
    assert client.put("/api/settings/llm", json={"model": "gpt-4o-mini"}).status_code == 401


def test_placeholder_server_key_is_unconfigured(client):
    token = _auth(client)
    orig_key = settings.user_llm_api_key
    settings.user_llm_api_key = "your-api-key-here"
    try:
        res = client.get("/api/settings/llm", headers={"Authorization": f"Bearer {token}"})
        assert res.status_code == 200
        body = res.json()
        assert body["configured"] is False
        assert body["source"] == "unconfigured"
        assert body["has_api_key"] is False
    finally:
        settings.user_llm_api_key = orig_key


def test_save_mask_preserve_and_reset_llm_settings(client):
    token = _auth(client, "alice@example.com")
    other_token = _auth(client, "bob@example.com")
    headers = {"Authorization": f"Bearer {token}"}
    other_headers = {"Authorization": f"Bearer {other_token}"}

    put_res = client.put(
        "/api/settings/llm",
        headers=headers,
        json={
            "api_key": "sk-secret-1234567890abcd",
            "base_url": "https://openrouter.ai/api/v1/",
            "model": "openai/gpt-4o-mini",
            "model_strong": "openai/gpt-4o",
        },
    )
    assert put_res.status_code == 200
    body = put_res.json()
    assert body["configured"] is True
    assert body["source"] == "user"
    assert body["has_api_key"] is True
    assert body["api_key_masked"] == "sk-s…abcd"
    assert "1234567890" not in str(body)
    assert body["base_url"] == "https://openrouter.ai/api/v1"
    assert body["model"] == "openai/gpt-4o-mini"
    assert body["model_strong"] == "openai/gpt-4o"

    # Update only model without re-sending api_key -> existing key is preserved
    patch_res = client.put(
        "/api/settings/llm",
        headers=headers,
        json={"model": "anthropic/claude-3.5-haiku", "model_strong": ""},
    )
    assert patch_res.status_code == 200
    patched = patch_res.json()
    assert patched["has_api_key"] is True
    assert patched["api_key_masked"] == "sk-s…abcd"
    assert patched["model"] == "anthropic/claude-3.5-haiku"
    assert patched["model_strong"] == "anthropic/claude-3.5-haiku"

    # Other user does not see Alice's settings
    bob_res = client.get("/api/settings/llm", headers=other_headers).json()
    assert bob_res["has_api_key"] is False

    # /api/auth/me includes llm status
    me_res = client.get("/api/auth/me", headers=headers).json()
    assert me_res["llm"]["configured"] is True
    assert me_res["llm"]["source"] == "user"

    # Delete resets user overrides
    del_res = client.delete("/api/settings/llm", headers=headers)
    assert del_res.status_code == 200
    assert del_res.json()["using_user_settings"] is False
    assert del_res.json()["has_api_key"] is False


def test_invalid_base_url_rejected(client):
    token = _auth(client)
    res = client.put(
        "/api/settings/llm",
        headers={"Authorization": f"Bearer {token}"},
        json={"base_url": "ftp://invalid.example.com"},
    )
    assert res.status_code == 422


def test_structured_complete_uses_user_settings(client):
    token = _auth(client)
    client.put(
        "/api/settings/llm",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "api_key": "sk-user-key-9999",
            "base_url": "https://api.groq.com/openai/v1",
            "model": "llama-3.1-8b-instant",
            "model_strong": "",
        },
    )

    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"}).json()
    user_id = me["id"]

    class DummyOut(BaseModel):
        answer: str

    mock_client = MagicMock()
    mock_client.chat.completions.create.return_value = SimpleNamespace(
        usage=SimpleNamespace(prompt_tokens=10, completion_tokens=5),
        choices=[SimpleNamespace(message=SimpleNamespace(content='{"answer": "ok"}'))],
    )

    token_ctx = current_user_id.set(user_id)
    try:
        with patch("app.services.llm.OpenAI", return_value=mock_client) as openai_cls:
            out = structured_complete(DummyOut, "sys", "usr", strong=True)
        assert out.answer == "ok"
        openai_cls.assert_called_once_with(
            api_key="sk-user-key-9999",
            base_url="https://api.groq.com/openai/v1",
        )
        call_kwargs = mock_client.chat.completions.create.call_args.kwargs
        assert call_kwargs["model"] == "llama-3.1-8b-instant"
    finally:
        current_user_id.reset(token_ctx)


def test_llm_test_endpoint(client):
    token = _auth(client)
    mock_client = MagicMock()
    mock_client.chat.completions.create.return_value = SimpleNamespace(choices=[])
    with patch("app.services.llm.OpenAI", return_value=mock_client) as openai_cls:
        res = client.post(
            "/api/settings/llm/test",
            headers={"Authorization": f"Bearer {token}"},
            json={
                "api_key": "sk-test-1234",
                "base_url": "https://api.openai.com/v1",
                "model": "gpt-4o-mini",
            },
        )
    assert res.status_code == 200
    assert res.json()["ok"] is True
    assert res.json()["model"] == "gpt-4o-mini"
    openai_cls.assert_called_once()
