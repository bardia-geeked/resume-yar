from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.models.profile import AgentRun, AgentStep


def start_run(db: Session, user_id: int, kind: str) -> AgentRun:
    run = AgentRun(user_id=user_id, kind=kind, status="running")
    db.add(run)
    db.commit()
    db.refresh(run)
    return run


def add_step(db: Session, run_id: int, node: str, message: str, payload: dict | None = None) -> AgentStep:
    step = AgentStep(run_id=run_id, node=node, message=message, payload=payload)
    db.add(step)
    db.commit()
    db.refresh(step)
    return step


def finish_run(db: Session, run: AgentRun, status: str = "done", error: str | None = None) -> AgentRun:
    run.status = status
    run.error = error
    run.finished_at = datetime.now(timezone.utc)
    db.add(run)
    db.commit()
    db.refresh(run)
    return run
