import json

from langgraph.graph import END, START, StateGraph
from sqlalchemy.orm import Session

from app.agent.state import IngestState
from app.schemas.profile import EvidenceItem, EvidenceProfile, ExtractedBundle, InterviewEvaluation, JobInterviewState
from app.services.agent_log import add_step
from app.services.evidence import derive_skills, github_username_ok, merge_profiles, sanitize_urls
from app.services.llm import structured_complete
from app.services.tools import fetch_github_profile, load_profile, parse_pdf, save_evidence, update_profile

MAX_INTERVIEW_QUESTIONS = 6


def _progress(state: IngestState, db: Session, node: str, message: str, payload: dict | None = None) -> None:
    add_step(db, state["run_id"], node, message, payload)
    state.setdefault("progress", []).append(message)


def node_parse_pdf(state: IngestState, db: Session, file_bytes: bytes) -> IngestState:
    _progress(state, db, "ingest_profile", "در حال خواندن رزومه PDF…")
    text = parse_pdf(file_bytes)
    state["raw_text"] = text
    _progress(state, db, "ingest_profile", "متن رزومه استخراج شد", {"chars": len(text)})
    return state


def node_fetch_github(state: IngestState, db: Session) -> IngestState:
    username = state["github_username"].strip()
    if not github_username_ok(username):
        raise ValueError("نام کاربری گیت‌هاب نامعتبر است")
    _progress(state, db, "ingest_profile", f"در حال دریافت پروفایل گیت‌هاب {username}…")
    data = fetch_github_profile(username)
    state["github_data"] = data
    _progress(state, db, "ingest_profile", "پروفایل گیت‌هاب دریافت شد", {"repos": len(data.get("repos") or [])})
    return state


def _extract_from_pdf(text: str) -> EvidenceProfile:
    bundle = structured_complete(
        ExtractedBundle,
        system=(
            "Extract ONLY facts present in the resume text into EvidenceProfile. "
            "Each evidence item needs a unique id, kind, title, description, optional url, "
            "skills_demonstrated, source='pdf'. Skills without an evidence item must be omitted. "
            "Set next_question null and interview_complete false."
        ),
        user=text[:12000],
        strong=False,
    )
    profile = bundle.profile
    profile.evidence = [
        e.model_copy(update={"source": "pdf"}) if e.source != "pdf" else e for e in profile.evidence
    ]
    return derive_skills(sanitize_urls(profile, source_text=text))


def _extract_from_github(data: dict) -> EvidenceProfile:
    allowed = set()
    if data.get("html_url"):
        allowed.add(data["html_url"])
    for repo in data.get("repos") or []:
        if repo.get("html_url"):
            allowed.add(repo["html_url"])
    bundle = structured_complete(
        ExtractedBundle,
        system=(
            "Turn the GitHub JSON into EvidenceProfile. source='github' for every item. "
            "Use only repo names, descriptions, languages, and urls present in the JSON. "
            "Do not invent stars, roles, or skills not implied by language/description."
        ),
        user=json.dumps(data, ensure_ascii=False)[:12000],
        strong=False,
    )
    profile = bundle.profile
    profile.github_username = data.get("login") or profile.github_username
    profile.full_name = profile.full_name or data.get("name")
    profile.evidence = [
        e.model_copy(update={"source": "github", "kind": e.kind if e.kind in ("github_repo", "link", "project") else "github_repo"})
        for e in profile.evidence
    ]
    return derive_skills(sanitize_urls(profile, allowed_urls=allowed))


def _fallback_github(data: dict) -> EvidenceProfile:
    items = []
    for repo in data.get("repos") or []:
        skills = [repo["language"]] if repo.get("language") else []
        items.append(
            EvidenceItem(
                id="",
                kind="github_repo",
                title=repo.get("name") or "repo",
                description=repo.get("description") or "",
                url=repo.get("html_url"),
                skills_demonstrated=skills,
                source="github",
            )
        )
    profile = EvidenceProfile(
        full_name=data.get("name"),
        github_username=data.get("login"),
        evidence=items,
    )
    return derive_skills(profile)


def node_extract_and_save(state: IngestState, db: Session) -> IngestState:
    user_id = state["user_id"]
    current = load_profile(db, user_id)
    source = state.get("source")
    _progress(state, db, "ingest_profile", "در حال ساخت پروفایل شواهد…")
    if source == "pdf":
        incoming = _extract_from_pdf(state.get("raw_text") or "")
    elif source == "github":
        try:
            incoming = _extract_from_github(state.get("github_data") or {})
        except Exception:
            incoming = _fallback_github(state.get("github_data") or {})
    else:
        incoming = EvidenceProfile()
    merged = merge_profiles(current, incoming)
    save_evidence(db, user_id, merged)
    update_profile(db, user_id, merged)
    _progress(state, db, "ingest_profile", "پروفایل شواهد ذخیره شد", {"evidence": len(merged.evidence)})
    return state


def _evaluate_interview(
    history: list[dict],
    user_message: str,
    profile: EvidenceProfile,
    job_context: dict | None = None,
) -> InterviewEvaluation:
    transcript = list(history[-12:])
    if user_message:
        transcript.append({"role": "user", "content": user_message})
    payload: dict = {"transcript": transcript, "profile": profile.model_dump()}
    if job_context:
        payload["job_ad"] = job_context
    ev = structured_complete(
        InterviewEvaluation,
        system=(
            "Evaluate the candidate's interview responses in Persian. "
            "Give an honest integer score from 0 to 10 based on how clearly and concretely they demonstrated skills, "
            "projects, measurable outcomes, and verifiable details"
            + (" relevant to the target job ad." if job_context else ".")
            + " Provide strong_points (list of concrete strengths), weak_points (list of missing details or gaps), "
            "suggestions (list of actionable improvements), and a concise summary in Persian. "
            "Base everything strictly on the transcript and extracted evidence."
        ),
        user=json.dumps(payload, ensure_ascii=False)[:14000],
        strong=False,
    )
    score = max(0, min(10, int(ev.score)))
    return ev.model_copy(update={"score": score})


def node_interview(state: IngestState, db: Session) -> tuple[IngestState, str, bool]:
    user_id = state["user_id"]
    current = load_profile(db, user_id)
    history = state.get("history") or []
    user_message = (state.get("user_message") or "").strip()
    job_id = state.get("job_id")
    job_key = str(job_id) if job_id is not None else None
    job_context = state.get("job_context")

    if job_key is not None:
        job_state = current.job_interviews.get(job_key) or JobInterviewState()
        count = job_state.question_count
    else:
        job_state = None
        count = current.question_count

    if user_message:
        _progress(state, db, "ingest_profile", "در حال به‌روزرسانی شواهد از پاسخ مصاحبه…")
    else:
        _progress(state, db, "ingest_profile", "شروع مصاحبه برای تکمیل شواهد…")

    job_hint = ""
    if job_context:
        job_hint = " Focus questions on skills, projects, and requirements relevant to the provided job_ad."

    user_payload: dict = {
        "current_profile": current.model_dump(exclude={"job_interviews"}),
        "history": history[-12:],
        "latest_user_message": user_message,
    }
    if job_context:
        user_payload["job_ad"] = job_context

    start_hint = ""
    if not user_message:
        start_hint = (
            " The interview is just starting and the candidate has not answered yet: "
            "you MUST set interview_complete false and ask the first interview question in next_question."
        )

    bundle = structured_complete(
        ExtractedBundle,
        system=(
            "You interview a job seeker to collect evidence for a resume. "
            "Ask at most one short, focused question in Persian about a project, tool, architecture, measurable result, or link."
            + job_hint
            + start_hint
            + " Extract new evidence from the latest user message only (source='interview'). "
            f"question_count so far is {count}. After {MAX_INTERVIEW_QUESTIONS} questions set interview_complete true "
            "and next_question null. If the user says they are done, complete the interview. "
            "Never invent evidence. If a claim has no project/job/link, list it in gaps_mentioned."
        ),
        user=json.dumps(user_payload, ensure_ascii=False)[:14000],
        strong=False,
    )
    incoming = bundle.profile
    incoming.evidence = [e.model_copy(update={"source": "interview"}) for e in incoming.evidence]
    new_count = count + 1 if user_message else count
    # Never complete the interview before the user has sent an answer.
    is_complete = bool(user_message and (bundle.interview_complete or new_count >= MAX_INTERVIEW_QUESTIONS))

    if job_key is not None:
        # Keep general interview state untouched when running a job-specific interview.
        incoming.question_count = 0
        incoming.interview_complete = False
        merged = merge_profiles(current, incoming)
        merged.question_count = current.question_count
        merged.interview_complete = current.interview_complete
        evaluation = job_state.interview_evaluation if job_state else None
        if is_complete and evaluation is None:
            _progress(state, db, "ingest_profile", "در حال ارزیابی و نمره‌دهی مصاحبه…")
            evaluation = _evaluate_interview(history, user_message, merged, job_context=job_context)
        merged.job_interviews[job_key] = JobInterviewState(
            interview_complete=is_complete,
            question_count=new_count,
            interview_evaluation=evaluation,
        )
    else:
        incoming.question_count = new_count
        incoming.interview_complete = is_complete
        merged = merge_profiles(current, incoming)
        merged.question_count = new_count
        merged.interview_complete = is_complete
        if is_complete:
            merged.open_questions = []
            if merged.interview_evaluation is None:
                _progress(state, db, "ingest_profile", "در حال ارزیابی و نمره‌دهی مصاحبه…")
                merged.interview_evaluation = _evaluate_interview(history, user_message, merged)

    save_evidence(db, user_id, merged)
    question = None if is_complete else (bundle.next_question or "یک پروژه مشخص را با ابزارها و نتیجه آن توضیح دهید.")
    _progress(state, db, "ingest_profile", "مصاحبه به‌روز شد" if user_message else "سؤال مصاحبه آماده شد", {"complete": is_complete})
    return state, question or "", is_complete


def build_ingest_graph():
    graph = StateGraph(IngestState)

    def ingest_profile(state: IngestState) -> IngestState:
        return state

    graph.add_node("ingest_profile", ingest_profile)
    graph.add_edge(START, "ingest_profile")
    graph.add_edge("ingest_profile", END)
    return graph.compile()


ingest_graph = build_ingest_graph()
