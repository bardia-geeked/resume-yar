from contextvars import ContextVar
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import settings
from app.models.usage import UsageEvent

current_user_id: ContextVar[int | None] = ContextVar("current_user_id", default=None)


class LimitExceeded(Exception):
    def __init__(self, message: str):
        super().__init__(message)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def day_start(now: datetime | None = None) -> datetime:
    n = now or _utcnow()
    return datetime(n.year, n.month, n.day, tzinfo=timezone.utc)


def spent_today(db: Session, user_id: int) -> float:
    start = day_start()
    total = db.scalar(
        select(func.coalesce(func.sum(UsageEvent.cost_usd), 0.0)).where(
            UsageEvent.user_id == user_id, UsageEvent.created_at >= start
        )
    )
    return float(total or 0.0)


def runs_last_hour(db: Session, user_id: int) -> int:
    since = _utcnow() - timedelta(hours=1)
    count = db.scalar(
        select(func.count(UsageEvent.id)).where(
            UsageEvent.user_id == user_id,
            UsageEvent.kind == "agent_run",
            UsageEvent.created_at >= since,
        )
    )
    return int(count or 0)


def assert_limits(db: Session, user_id: int) -> None:
    if runs_last_hour(db, user_id) >= settings.rate_limit_per_hour:
        raise LimitExceeded("محدودیت تعداد درخواست در این ساعت پر شده است. بعداً تلاش کنید.")
    if spent_today(db, user_id) >= settings.daily_cost_cap_usd:
        raise LimitExceeded("سقف هزینه روزانه شما پر شده است. فردا دوباره تلاش کنید.")


def record_run(db: Session, user_id: int) -> None:
    db.add(UsageEvent(user_id=user_id, kind="agent_run", cost_usd=0.0))
    db.commit()


def record_llm(db: Session, user_id: int, tokens_in: int, tokens_out: int, cost_usd: float, strong: bool) -> None:
    db.add(
        UsageEvent(
            user_id=user_id,
            kind="llm_strong" if strong else "llm",
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            cost_usd=cost_usd,
        )
    )
    db.commit()


def estimate_cost(tokens_in: int, tokens_out: int, strong: bool) -> float:
    if strong:
        inp = settings.llm_strong_input_cost_per_mtok
        out = settings.llm_strong_output_cost_per_mtok
    else:
        inp = settings.llm_input_cost_per_mtok
        out = settings.llm_output_cost_per_mtok
    return (tokens_in / 1_000_000) * inp + (tokens_out / 1_000_000) * out


def usage_summary(db: Session, user_id: int) -> dict:
    spent = spent_today(db, user_id)
    cap = settings.daily_cost_cap_usd
    hour = runs_last_hour(db, user_id)
    return {
        "spent_usd_today": round(spent, 4),
        "daily_cap_usd": cap,
        "remaining_usd_today": round(max(0.0, cap - spent), 4),
        "runs_last_hour": hour,
        "rate_limit_per_hour": settings.rate_limit_per_hour,
    }
