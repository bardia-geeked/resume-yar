from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import Response, StreamingResponse
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.agent.match import match_graph, node_analyze_job_ad, node_match_and_classify, node_plan_gaps
from app.agent.resume import feedback_graph, node_collect_feedback, node_generate_resume, rematch_after_feedback, resume_graph
from app.database import get_db
from app.deps import get_current_user
from app.models.job import JobAd
from app.models.profile import InterviewMessage
from app.models.user import User
from app.schemas.job import JobAdRequest
from app.schemas.resume import FeedbackRequest, Resume
from app.services.agent_run import run_agent
from app.services.match import evidence_lookup
from app.services.pdf import render_resume_pdf
from app.services.tools import load_profile


router = APIRouter(prefix="/api/jobs", tags=["jobs"])


def _dump_job(job: JobAd, profile_lookup: dict | None = None) -> dict:
    return {
        "id": job.id,
        "text": job.text,
        "analysis": job.analysis_json,
        "match": job.match_json,
        "plan": job.plan_json,
        "resume": job.resume_json,
        "evidence_lookup": profile_lookup or {},
        "created_at": job.created_at.isoformat() if job.created_at else None,
    }


@router.get("")
def list_jobs(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    jobs = db.scalars(select(JobAd).where(JobAd.user_id == user.id).order_by(JobAd.id.desc()).limit(10)).all()
    return [{"id": j.id, "title": (j.analysis_json or {}).get("title") if j.analysis_json else None, "created_at": j.created_at.isoformat() if j.created_at else None} for j in jobs]


@router.get("/{job_id}")
def get_job(job_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    job = db.get(JobAd, job_id)
    if job is None or job.user_id != user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="آگهی پیدا نشد")
    profile = load_profile(db, user.id)
    return _dump_job(job, evidence_lookup(profile))


@router.delete("/{job_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_job(job_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    job = db.get(JobAd, job_id)
    if job is None or job.user_id != user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="آگهی پیدا نشد")
    db.execute(
        delete(InterviewMessage).where(
            InterviewMessage.user_id == user.id,
            InterviewMessage.job_id == job_id,
        )
    )
    db.delete(job)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("")
def analyze_job(body: JobAdRequest, user: User = Depends(get_current_user)):
    def work(db, state):
        profile = load_profile(db, user.id)
        if not profile.evidence:
            raise ValueError("ابتدا پروفایل شواهد بسازید")
        job = JobAd(user_id=user.id, text=body.text.strip())
        db.add(job)
        db.commit()
        db.refresh(job)
        state["job_id"] = job.id
        state["raw_text"] = job.text
        node_analyze_job_ad(state, db)
        node_match_and_classify(state, db)
        node_plan_gaps(state, db)
        match_graph.invoke(state)
        db.refresh(job)
        return _dump_job(job, evidence_lookup(profile))

    return StreamingResponse(run_agent(user.id, "match_job", work), media_type="text/event-stream")


@router.get("/{job_id}/feedback")
def feedback_history(job_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    job = db.get(JobAd, job_id)
    if job is None or job.user_id != user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="آگهی پیدا نشد")
    rows = db.scalars(
        select(InterviewMessage)
        .where(InterviewMessage.user_id == user.id)
        .order_by(InterviewMessage.id.desc())
        .limit(40)
    ).all()
    return [{"role": r.role, "content": r.content} for r in reversed(rows)]


@router.post("/{job_id}/feedback")
def send_feedback(job_id: int, body: FeedbackRequest, user: User = Depends(get_current_user)):
    def work(db, state):
        job = db.get(JobAd, job_id)
        if job is None or job.user_id != user.id:
            raise ValueError("آگهی پیدا نشد")
        if not job.match_json:
            raise ValueError("ابتدا آگهی را تطبیق دهید")
        state["job_id"] = job.id
        state["user_message"] = body.message.strip()
        node_collect_feedback(state, db)
        rematch_after_feedback(state, db)
        feedback_graph.invoke(state)
        db.refresh(job)
        profile = load_profile(db, user.id)
        payload = _dump_job(job, evidence_lookup(profile))
        payload["reply"] = state.get("feedback_reply")
        return payload

    return StreamingResponse(run_agent(user.id, "feedback", work), media_type="text/event-stream")


@router.post("/{job_id}/resume")
def generate_resume(job_id: int, user: User = Depends(get_current_user)):
    def work(db, state):
        job = db.get(JobAd, job_id)
        if job is None or job.user_id != user.id:
            raise ValueError("آگهی پیدا نشد")
        if not job.match_json:
            raise ValueError("ابتدا آگهی را تطبیق دهید")
        state["job_id"] = job.id
        node_generate_resume(state, db)
        resume_graph.invoke(state)
        db.refresh(job)
        profile = load_profile(db, user.id)
        return _dump_job(job, evidence_lookup(profile))

    return StreamingResponse(run_agent(user.id, "generate_resume", work), media_type="text/event-stream")


@router.get("/{job_id}/resume.pdf")
def download_resume_pdf(job_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    job = db.get(JobAd, job_id)
    if job is None or job.user_id != user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="آگهی پیدا نشد")
    if not job.resume_json:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="ابتدا رزومه را بسازید")
    resume = Resume.model_validate(job.resume_json)
    pdf_bytes = render_resume_pdf(resume)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": 'inline; filename="resume.pdf"'},
    )
