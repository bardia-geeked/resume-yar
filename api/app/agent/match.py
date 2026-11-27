import json

from langgraph.graph import END, START, StateGraph
from sqlalchemy.orm import Session

from app.agent.state import IngestState
from app.models.job import JobAd
from app.schemas.job import JobRequirements, LearningPlan, MatchResult
from app.services.agent_log import add_step
from app.services.llm import structured_complete
from app.services.match import sanitize_match, sanitize_plan
from app.services.tools import load_profile


def _progress(state: IngestState, db: Session, node: str, message: str, payload: dict | None = None) -> None:
    add_step(db, state["run_id"], node, message, payload)
    state.setdefault("progress", []).append(message)


def node_analyze_job_ad(state: IngestState, db: Session) -> IngestState:
    _progress(state, db, "analyze_job_ad", "در حال تحلیل آگهی شغلی…")
    text = state.get("raw_text") or ""
    analysis = structured_complete(
        JobRequirements,
        system=(
            "Analyze a job ad. Separate real must-have requirements from nice-to-haves. "
            "Infer seniority from the text (intern/junior/mid/senior/unknown). "
            "List red flags such as intern title with years of experience, unpaid work, or contradictory skills. "
            "Do not invent requirements that are not in the ad. Write summary in the ad language."
        ),
        user=text[:14000],
        strong=False,
    )
    job_id = state.get("job_id")
    job = db.get(JobAd, job_id)
    if job is None:
        raise ValueError("آگهی پیدا نشد")
    job.analysis_json = analysis.model_dump()
    db.add(job)
    db.commit()
    state["analysis"] = analysis.model_dump()
    _progress(
        state,
        db,
        "analyze_job_ad",
        "آگهی تحلیل شد",
        {"must_haves": len(analysis.must_haves), "seniority": analysis.seniority},
    )
    return state


def node_match_and_classify(state: IngestState, db: Session) -> IngestState:
    _progress(state, db, "match_and_classify", "در حال تطبیق آگهی با شواهد شما…")
    profile = load_profile(db, state["user_id"])
    if not profile.evidence:
        raise ValueError("ابتدا پروفایل شواهد بسازید")
    analysis = state.get("analysis") or {}
    result = structured_complete(
        MatchResult,
        system=(
            "Compare JobRequirements with EvidenceProfile. "
            "provable: only requirements the user can claim, each with evidence_ids that exist on the profile. "
            "reword: things the user has but worded poorly; suggest rewrite WITHOUT inventing new claims. "
            "gaps: real missing skills, must_have vs nice_to_have. "
            "If a requirement has no matching evidence, it MUST go to gaps, never provable. "
            "Fit verdict must include reasons. Score is optional 0-100."
        ),
        user=json.dumps(
            {"job": analysis, "profile": profile.model_dump()},
            ensure_ascii=False,
        )[:16000],
        strong=True,
    )
    result = sanitize_match(result, profile)
    job = db.get(JobAd, state["job_id"])
    if job is None:
        raise ValueError("آگهی پیدا نشد")
    job.match_json = result.model_dump()
    db.add(job)
    db.commit()
    state["match"] = result.model_dump()
    _progress(
        state,
        db,
        "match_and_classify",
        "سه فهرست ساخته شد",
        {
            "provable": len(result.provable),
            "reword": len(result.reword),
            "gaps": len(result.gaps),
        },
    )
    return state


def node_plan_gaps(state: IngestState, db: Session) -> IngestState:
    _progress(state, db, "plan_gaps", "در حال تهیه برنامه یادگیری برای شکاف‌ها…")
    match = MatchResult.model_validate(state.get("match") or {})
    must = [g for g in match.gaps if g.priority == "must_have"]
    if not must:
        plan = LearningPlan(items=[])
    else:
        plan = structured_complete(
            LearningPlan,
            system=(
                "For each must-have gap, give a short learning plan: what to learn (topics only) "
                "and one small concrete mini-project that would become evidence. "
                "Do not invent URLs, course names, or platforms. No http links."
            ),
            user=json.dumps({"gaps": [g.model_dump() for g in must]}, ensure_ascii=False)[:8000],
            strong=True,
        )
    plan = sanitize_plan(plan, match)
    job = db.get(JobAd, state["job_id"])
    if job is None:
        raise ValueError("آگهی پیدا نشد")
    job.plan_json = plan.model_dump()
    db.add(job)
    db.commit()
    state["plan"] = plan.model_dump()
    _progress(state, db, "plan_gaps", "برنامه یادگیری آماده شد", {"items": len(plan.items)})
    return state


def build_match_graph():
    graph = StateGraph(IngestState)

    def analyze_job_ad(state: IngestState) -> IngestState:
        return state

    def match_and_classify(state: IngestState) -> IngestState:
        return state

    def plan_gaps(state: IngestState) -> IngestState:
        return state

    graph.add_node("analyze_job_ad", analyze_job_ad)
    graph.add_node("match_and_classify", match_and_classify)
    graph.add_node("plan_gaps", plan_gaps)
    graph.add_edge(START, "analyze_job_ad")
    graph.add_edge("analyze_job_ad", "match_and_classify")
    graph.add_edge("match_and_classify", "plan_gaps")
    graph.add_edge("plan_gaps", END)
    return graph.compile()


match_graph = build_match_graph()
