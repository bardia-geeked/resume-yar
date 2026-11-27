from datetime import datetime, timezone

from app.config import settings
from app.database import SessionLocal
from app.models.usage import UsageEvent
from app.services.auth import decode_access_token
from app.services.usage import LimitExceeded, assert_limits, record_run, spent_today


def _auth(client):
    res = client.post("/api/auth/signup", json={"email": "cap@example.com", "password": "secret123"})
    return res.json()["access_token"]


def test_rate_limit_blocks_after_cap(client):
    token = _auth(client)
    user_id = int(decode_access_token(token)["sub"])
    db = SessionLocal()
    original = settings.rate_limit_per_hour
    settings.rate_limit_per_hour = 2
    try:
        record_run(db, user_id)
        record_run(db, user_id)
        try:
            assert_limits(db, user_id)
            raised = False
        except LimitExceeded:
            raised = True
        assert raised
    finally:
        settings.rate_limit_per_hour = original
        db.close()


def test_daily_cost_cap(client):
    token = _auth(client)
    user_id = int(decode_access_token(token)["sub"])
    db = SessionLocal()
    original = settings.daily_cost_cap_usd
    settings.daily_cost_cap_usd = 0.01
    try:
        db.add(
            UsageEvent(
                user_id=user_id,
                kind="llm",
                cost_usd=0.05,
                created_at=datetime.now(timezone.utc),
            )
        )
        db.commit()
        assert spent_today(db, user_id) >= 0.05
        try:
            assert_limits(db, user_id)
            raised = False
        except LimitExceeded:
            raised = True
        assert raised
    finally:
        settings.daily_cost_cap_usd = original
        db.close()


def test_me_includes_usage(client):
    token = _auth(client)
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    usage = me.json()["usage"]
    assert "daily_cap_usd" in usage
    assert "rate_limit_per_hour" in usage
