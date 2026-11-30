from collections.abc import Iterator

from app.database import SessionLocal
from app.services.agent_log import finish_run, start_run
from app.services.sse import sse_event
from app.services.usage import LimitExceeded, assert_limits, current_user_id, record_run


def run_agent(user_id: int, kind: str, work) -> Iterator[str]:
    db = SessionLocal()
    run = None
    current_user_id.set(user_id)
    try:
        try:
            assert_limits(db, user_id)
        except LimitExceeded as exc:
            yield sse_event("error", {"detail": str(exc)})
            return
        record_run(db, user_id)
        run = start_run(db, user_id, kind)
        state = {"user_id": user_id, "run_id": run.id, "progress": []}
        yield sse_event("progress", {"message": "عامل شروع به کار کرد…", "run_id": run.id})
        # Starlette resumes sync generators across separate anyio threadpool calls per yield.
        current_user_id.set(user_id)
        result = work(db, state)
        finish_run(db, run, "done")
        payload = {"run_id": run.id}
        if isinstance(result, dict):
            payload.update(result)
        yield sse_event("done", payload)
    except LimitExceeded as exc:
        if run is not None:
            finish_run(db, run, "error", error=str(exc))
        yield sse_event("error", {"detail": str(exc), "run_id": getattr(run, "id", None)})
    except Exception as exc:
        if run is not None:
            finish_run(db, run, "error", error=str(exc))
        yield sse_event("error", {"detail": str(exc), "run_id": getattr(run, "id", None)})
    finally:
        current_user_id.set(None)
        db.close()
