from datetime import datetime, timezone

from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile, status
from fastapi.responses import StreamingResponse
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.agent.ingest import ingest_graph, node_extract_and_save, node_fetch_github, node_interview, node_parse_pdf
from app.database import get_db
from app.deps import get_current_user
from app.models.job import JobAd
from app.models.profile import AgentRun, AgentStep, InterviewMessage
from app.models.user import User
from app.schemas.profile import GithubIngestRequest, InterviewRequest
from app.services.agent_run import run_agent
from app.services.tools import load_profile

router = APIRouter(prefix="/api/profile", tags=["profile"])


def _iso_utc(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.isoformat()


def _work_with_profile(user_id: int, inner):
    def work(db, state):
        result = inner(db, state)
        ingest_graph.invoke(state)
        profile = load_profile(db, user_id)
        payload = {"profile": profile.model_dump()}
        if isinstance(result, dict):
            payload.update(result)
        return payload

    return work


@router.get("")
def get_profile(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    profile = load_profile(db, user.id)
    return profile.model_dump()


@router.get("/runs")
def list_runs(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    runs = db.scalars(
        select(AgentRun).where(AgentRun.user_id == user.id).order_by(AgentRun.id.desc()).limit(20)
    ).all()
    out = []
    for run in runs:
        steps = db.scalars(select(AgentStep).where(AgentStep.run_id == run.id).order_by(AgentStep.id)).all()
        out.append(
            {
                "id": run.id,
                "kind": run.kind,
                "status": run.status,
                "error": run.error,
                "created_at": _iso_utc(run.created_at),
                "steps": [{"node": s.node, "message": s.message, "created_at": _iso_utc(s.created_at)} for s in steps],
            }
        )
    return out


@router.delete("/runs", status_code=status.HTTP_204_NO_CONTENT)
def clear_runs(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    run_ids = select(AgentRun.id).where(AgentRun.user_id == user.id)
    db.execute(delete(AgentStep).where(AgentStep.run_id.in_(run_ids)))
    db.execute(delete(AgentRun).where(AgentRun.user_id == user.id))
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/interview")
def interview_history(
    job_id: int | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stmt = select(InterviewMessage).where(InterviewMessage.user_id == user.id)
    if job_id is not None:
        stmt = stmt.where(InterviewMessage.job_id == job_id)
    else:
        stmt = stmt.where(InterviewMessage.job_id.is_(None))
    rows = db.scalars(stmt.order_by(InterviewMessage.id)).all()
    return [
        {
            "role": r.role,
            "content": r.content,
            "job_id": r.job_id,
            "created_at": _iso_utc(r.created_at),
        }
        for r in rows
    ]


@router.post("/pdf")
def ingest_pdf(
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
):
    if not (file.filename or "").lower().endswith(".pdf"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="فقط فایل PDF پذیرفته می‌شود")
    data = file.file.read()
    if len(data) > 5 * 1024 * 1024:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="حجم فایل بیش از ۵ مگابایت است")

    def work(db, state):
        state["source"] = "pdf"
        node_parse_pdf(state, db, data)
        node_extract_and_save(state, db)
        return {}

    return StreamingResponse(run_agent(user.id, "ingest_pdf", _work_with_profile(user.id, work)), media_type="text/event-stream")


@router.post("/github")
def ingest_github(
    body: GithubIngestRequest,
    user: User = Depends(get_current_user),
):
    def work(db, state):
        state["source"] = "github"
        state["github_username"] = body.username
        node_fetch_github(state, db)
        node_extract_and_save(state, db)
        return {}

    return StreamingResponse(run_agent(user.id, "ingest_github", _work_with_profile(user.id, work)), media_type="text/event-stream")


@router.post("/interview")
def interview(
    body: InterviewRequest,
    user: User = Depends(get_current_user),
):
    def work(db, state):
        state["source"] = "interview"
        job_id = body.job_id
        if job_id is not None:
            job = db.get(JobAd, job_id)
            if job is None or job.user_id != user.id:
                raise ValueError("آگهی پیدا نشد")
            state["job_id"] = job.id
            state["job_context"] = {
                "title": (job.analysis_json or {}).get("title") if job.analysis_json else None,
                "analysis": job.analysis_json,
                "text": job.text[:4000],
            }
            history_stmt = select(InterviewMessage).where(
                InterviewMessage.user_id == user.id,
                InterviewMessage.job_id == job.id,
            )
        else:
            history_stmt = select(InterviewMessage).where(
                InterviewMessage.user_id == user.id,
                InterviewMessage.job_id.is_(None),
            )
        history_rows = db.scalars(history_stmt.order_by(InterviewMessage.id)).all()
        state["history"] = [{"role": r.role, "content": r.content} for r in history_rows]
        state["user_message"] = (body.message or "").strip()
        if state["user_message"]:
            db.add(
                InterviewMessage(
                    user_id=user.id,
                    job_id=job_id,
                    role="user",
                    content=state["user_message"],
                    run_id=state["run_id"],
                )
            )
            db.commit()
        _, question, complete = node_interview(state, db)
        if question and not complete:
            db.add(
                InterviewMessage(
                    user_id=user.id,
                    job_id=job_id,
                    role="assistant",
                    content=question,
                    run_id=state["run_id"],
                )
            )
            db.commit()
        elif complete:
            done_msg = "مصاحبه تمام شد. پروفایل شواهد به‌روز شد."
            db.add(
                InterviewMessage(
                    user_id=user.id,
                    job_id=job_id,
                    role="assistant",
                    content=done_msg,
                    run_id=state["run_id"],
                )
            )
            db.commit()
            question = done_msg
        return {"question": question, "interview_complete": complete, "job_id": job_id}

    return StreamingResponse(run_agent(user.id, "ingest_interview", _work_with_profile(user.id, work)), media_type="text/event-stream")
