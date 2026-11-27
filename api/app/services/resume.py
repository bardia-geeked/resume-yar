from app.schemas.job import MatchResult
from app.schemas.profile import EvidenceProfile
from app.schemas.resume import Resume, ResumeBullet, ResumeSection


def allowed_evidence_ids(match: MatchResult) -> set[str]:
    ids: set[str] = set()
    for item in match.provable:
        ids.update(item.evidence_ids)
    for item in match.reword:
        ids.update(item.evidence_ids)
    return ids


def allowed_skill_names(profile: EvidenceProfile, match: MatchResult) -> set[str]:
    evid_ids = allowed_evidence_ids(match)
    names: set[str] = set()
    for skill in profile.skills:
        if skill.evidence_ids and all(i in evid_ids or i in {e.id for e in profile.evidence} for i in skill.evidence_ids):
            if any(eid in evid_ids for eid in skill.evidence_ids):
                names.add(skill.name.casefold())
    for item in match.provable + match.reword:
        names.add(item.requirement.casefold())
    return names


def sanitize_resume(resume: Resume, profile: EvidenceProfile, match: MatchResult) -> Resume:
    known = {item.id for item in profile.evidence}
    allowed_ids = allowed_evidence_ids(match) & known
    allowed_skills = allowed_skill_names(profile, match)

    skills = [s for s in resume.skills if s.casefold() in allowed_skills]
    if not skills:
        skills = [p.requirement for p in match.provable]

    sections: list[ResumeSection] = []
    for section in resume.sections:
        bullets: list[ResumeBullet] = []
        for bullet in section.bullets:
            ids = [i for i in bullet.evidence_ids if i in allowed_ids]
            if not ids:
                continue
            bullets.append(bullet.model_copy(update={"evidence_ids": ids}))
        if bullets:
            sections.append(ResumeSection(title=section.title, bullets=bullets))

    if not sections:
        bullets = []
        for item in match.provable:
            if item.evidence_ids:
                bullets.append(ResumeBullet(text=item.reason or item.requirement, evidence_ids=item.evidence_ids))
        for item in match.reword:
            if item.evidence_ids:
                bullets.append(
                    ResumeBullet(text=item.suggested_wording or item.reason, evidence_ids=item.evidence_ids)
                )
        if bullets:
            title = "تجربه" if resume.language == "fa" else "Experience"
            sections = [ResumeSection(title=title, bullets=bullets)]

    name = resume.full_name.strip() or (profile.full_name or "").strip() or ("جوینده کار" if resume.language == "fa" else "Job seeker")
    return resume.model_copy(update={"full_name": name, "skills": skills, "sections": sections})
