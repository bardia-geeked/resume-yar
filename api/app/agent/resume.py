import json

from langgraph.graph import END, START, StateGraph
from sqlalchemy.orm import Session

from app.agent.match import node_match_and_classify, node_plan_gaps
from app.agent.state import IngestState
from app.models.job import JobAd
from app.models.profile import InterviewMessage
from app.schemas.job import MatchResult
from app.schemas.profile import ExtractedBundle
from app.schemas.resume import Resume
from app.services.agent_log import add_step
from app.services.evidence import merge_profiles, sanitize_urls
from app.services.llm import structured_complete
from app.services.resume import sanitize_resume
from app.services.tools import load_profile, save_evidence


def _progress(state: IngestState, db: Session, node: str, message: str, payload: dict | None = None) -> None:
    add_step(db, state["run_id"], node, message, payload)
    state.setdefault("progress", []).append(message)


def node_collect_feedback(state: IngestState, db: Session) -> IngestState:
    _progress(state, db, "collect_feedback", "در حال اعمال بازخورد شما…")
    user_id = state["user_id"]
    message = (state.get("user_message") or "").strip()
    if not message:
        raise ValueError("پیام خالی است")
    current = load_profile(db, user_id)
    bundle = structured_complete(
        ExtractedBundle,
        system=(
            "Apply user feedback to the evidence profile. "
            "If they add a project/link/experience, extract it as interview evidence. "
            "If they finished a mini-project and give a URL, store that URL only if present in the message. "
            "If they want to de-emphasize Y, do not delete evidence; add Y to gaps_mentioned and note it. "
            "Never invent evidence. source='interview'. "
            "Set next_question to a short Persian acknowledgement, interview_complete true."
        ),
        user=json.dumps(
            {"current_profile": current.model_dump(), "feedback": message},
            ensure_ascii=False,
        )[:14000],
        strong=False,
    )
    incoming = bundle.profile
    incoming.evidence = [e.model_copy(update={"source": "interview"}) for e in incoming.evidence]
    incoming = sanitize_urls(incoming, source_text=message)
    merged = merge_profiles(current, incoming)
    save_evidence(db, user_id, merged)
    db.add(InterviewMessage(user_id=user_id, role="user", content=message, run_id=state["run_id"]))
    reply = bundle.next_question or "بازخورد اعمال شد و فهرست‌ها به‌روز می‌شوند."
    db.add(InterviewMessage(user_id=user_id, role="assistant", content=reply, run_id=state["run_id"]))
    db.commit()
    state["feedback_reply"] = reply
    _progress(state, db, "collect_feedback", "پروفایل شواهد به‌روز شد")
    return state


def node_generate_resume(state: IngestState, db: Session) -> IngestState:
    _progress(state, db, "generate_resume", "در حال نوشتن رزومه فقط از موارد قابل اثبات…")
    profile = load_profile(db, state["user_id"])
    job = db.get(JobAd, state["job_id"])
    if job is None or not job.match_json:
        raise ValueError("ابتدا آگهی را تطبیق دهید")
    match = MatchResult.model_validate(job.match_json)
    if not match.provable and not match.reword:
        raise ValueError("مورد قابل اثباتی برای ساخت رزومه نیست")
    ad_text = job.text or ""
    lang = "fa" if any("\u0600" <= ch <= "\u06FF" for ch in ad_text[:400]) else "en"
    resume = structured_complete(
        Resume,
        system=(
            "Write a tailored resume using ONLY provable and reworded items. "
            "Every bullet MUST include evidence_ids from those items. "
            "Do not include gap skills. Do not invent employers, dates, metrics, or URLs. "
            f"language must be '{lang}'. Keep it concise."
        ),
        user=json.dumps(
            {
                "profile": profile.model_dump(),
                "match": match.model_dump(),
                "job_title": (job.analysis_json or {}).get("title") if job.analysis_json else None,
            },
            ensure_ascii=False,
        )[:16000],
        strong=True,
    )
    resume = resume.model_copy(update={"language": lang})
    resume = sanitize_resume(resume, profile, match)
    job.resume_json = resume.model_dump()
    db.add(job)
    db.commit()
    state["resume"] = resume.model_dump()
    _progress(state, db, "generate_resume", "رزومه آماده شد")
    return state


def rematch_after_feedback(state: IngestState, db: Session) -> IngestState:
    job = db.get(JobAd, state["job_id"])
    if job is None or not job.analysis_json:
        raise ValueError("آگهی پیدا نشد")
    state["analysis"] = job.analysis_json
    node_match_and_classify(state, db)
    node_plan_gaps(state, db)
    return state


def build_feedback_graph():
    graph = StateGraph(IngestState)

    def collect_feedback(state: IngestState) -> IngestState:
        return state

    def match_and_classify(state: IngestState) -> IngestState:
        return state

    def plan_gaps(state: IngestState) -> IngestState:
        return state

    graph.add_node("collect_feedback", collect_feedback)
    graph.add_node("match_and_classify", match_and_classify)
    graph.add_node("plan_gaps", plan_gaps)
    graph.add_edge(START, "collect_feedback")
    graph.add_edge("collect_feedback", "match_and_classify")
    graph.add_edge("match_and_classify", "plan_gaps")
    graph.add_edge("plan_gaps", END)
    return graph.compile()


def build_resume_graph():
    graph = StateGraph(IngestState)

    def generate_resume(state: IngestState) -> IngestState:
        return state

    graph.add_node("generate_resume", generate_resume)
    graph.add_edge(START, "generate_resume")
    graph.add_edge("generate_resume", END)
    return graph.compile()


feedback_graph = build_feedback_graph()
resume_graph = build_resume_graph()
