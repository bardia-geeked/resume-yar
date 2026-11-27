from app.schemas.job import GapItem, LearningPlan, LearningPlanItem, MatchResult, ProvableItem, RewordItem
from app.schemas.profile import EvidenceProfile


def _known_ids(profile: EvidenceProfile) -> set[str]:
    return {item.id for item in profile.evidence}


def _has_evidence(ids: list[str], known: set[str]) -> bool:
    return bool(ids) and all(i in known for i in ids)


def sanitize_match(result: MatchResult, profile: EvidenceProfile) -> MatchResult:
    known = _known_ids(profile)
    evid_skills = {s.name.casefold() for s in profile.skills if s.evidence_ids}

    provable: list[ProvableItem] = []
    extra_gaps: list[GapItem] = []
    for item in result.provable:
        ids = [i for i in item.evidence_ids if i in known]
        if ids:
            provable.append(item.model_copy(update={"evidence_ids": ids}))
        else:
            extra_gaps.append(
                GapItem(
                    requirement=item.requirement,
                    priority="must_have",
                    reason="شواهد کافی برای این ادعا وجود ندارد",
                )
            )

    reword: list[RewordItem] = []
    for item in result.reword:
        ids = [i for i in item.evidence_ids if i in known]
        if ids:
            reword.append(item.model_copy(update={"evidence_ids": ids}))
        else:
            extra_gaps.append(
                GapItem(
                    requirement=item.requirement,
                    priority="must_have",
                    reason="بازنویسی بدون شواهد مجاز نیست",
                )
            )

    seen = {g.requirement.casefold() for g in result.gaps}
    gaps = list(result.gaps)
    for g in extra_gaps:
        if g.requirement.casefold() not in seen:
            gaps.append(g)
            seen.add(g.requirement.casefold())

    claimed = {p.requirement.casefold() for p in provable} | {r.requirement.casefold() for r in reword}
    for skill in evid_skills:
        pass
    _ = claimed
    return result.model_copy(update={"provable": provable, "reword": reword, "gaps": gaps})


def sanitize_plan(plan: LearningPlan, match: MatchResult) -> LearningPlan:
    gap_reqs = {g.requirement.casefold(): g for g in match.gaps}
    items: list[LearningPlanItem] = []
    seen: set[str] = set()
    for item in plan.items:
        key = item.requirement.casefold()
        gap = gap_reqs.get(key)
        if not gap:
            continue
        if "http://" in item.what_to_learn.lower() or "https://" in item.what_to_learn.lower():
            continue
        if "http://" in item.mini_project.lower() or "https://" in item.mini_project.lower():
            continue
        if key in seen:
            continue
        seen.add(key)
        items.append(
            item.model_copy(update={"priority": gap.priority, "requirement": gap.requirement})
        )
    for gap in match.gaps:
        if gap.priority != "must_have":
            continue
        if gap.requirement.casefold() in seen:
            continue
        items.append(
            LearningPlanItem(
                requirement=gap.requirement,
                priority="must_have",
                what_to_learn=f"موضوع: {gap.requirement}",
                mini_project=f"یک مینی‌پروژه کوچک بسازید که {gap.requirement} را نشان دهد و آن را مستند کنید.",
            )
        )
    return LearningPlan(items=items)


def evidence_lookup(profile: EvidenceProfile) -> dict[str, dict]:
    return {item.id: {"title": item.title, "kind": item.kind, "source": item.source} for item in profile.evidence}
