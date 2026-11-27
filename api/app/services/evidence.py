import re
import uuid
from urllib.parse import urlparse

from app.schemas.profile import EvidenceItem, EvidenceProfile, SkillClaim

_GITHUB_HOSTS = {"github.com", "www.github.com", "api.github.com"}


def empty_profile() -> EvidenceProfile:
    return EvidenceProfile()


def derive_skills(profile: EvidenceProfile) -> EvidenceProfile:
    mapping: dict[str, list[str]] = {}
    evidence_ids = {item.id for item in profile.evidence}
    for item in profile.evidence:
        for raw in item.skills_demonstrated:
            name = raw.strip()
            if not name:
                continue
            key = name.casefold()
            if key not in mapping:
                mapping[key] = [name, item.id]
            elif item.id not in mapping[key][1:]:
                mapping[key].append(item.id)
    skills = []
    for _key, values in mapping.items():
        name = values[0]
        ids = [i for i in values[1:] if i in evidence_ids]
        if ids:
            skills.append(SkillClaim(name=name, evidence_ids=ids))
    profile.skills = skills
    return profile


def assign_ids(items: list[EvidenceItem]) -> list[EvidenceItem]:
    seen: set[str] = set()
    out = []
    for item in items:
        eid = item.id.strip() if item.id else ""
        if not eid or eid in seen:
            eid = uuid.uuid4().hex[:12]
        seen.add(eid)
        out.append(item.model_copy(update={"id": eid}))
    return out


def sanitize_urls(profile: EvidenceProfile, source_text: str = "", allowed_urls: set[str] | None = None) -> EvidenceProfile:
    allowed = {u.rstrip("/") for u in (allowed_urls or set())}
    blob = source_text or ""
    cleaned = []
    for item in profile.evidence:
        url = (item.url or "").strip() or None
        if url and not _url_allowed(url, blob, allowed):
            url = None
        cleaned.append(item.model_copy(update={"url": url}))
    return profile.model_copy(update={"evidence": cleaned})


def _url_allowed(url: str, source_text: str, allowed: set[str]) -> bool:
    if url.rstrip("/") in allowed or url in source_text:
        return True
    host = urlparse(url).hostname or ""
    if host in _GITHUB_HOSTS and url in source_text:
        return True
    return False


def merge_profiles(base: EvidenceProfile, incoming: EvidenceProfile) -> EvidenceProfile:
    by_key: dict[str, EvidenceItem] = {}
    for item in base.evidence + incoming.evidence:
        key = f"{item.source}|{item.kind}|{item.title.strip().casefold()}"
        if key in by_key:
            prev = by_key[key]
            skills = list(dict.fromkeys(prev.skills_demonstrated + item.skills_demonstrated))
            url = prev.url or item.url
            desc = prev.description if len(prev.description) >= len(item.description) else item.description
            by_key[key] = prev.model_copy(update={"skills_demonstrated": skills, "url": url, "description": desc})
        else:
            by_key[key] = item
    merged = base.model_copy(
        update={
            "full_name": incoming.full_name or base.full_name,
            "headline": incoming.headline or base.headline,
            "github_username": incoming.github_username or base.github_username,
            "evidence": assign_ids(list(by_key.values())),
            "gaps_mentioned": list(dict.fromkeys(base.gaps_mentioned + incoming.gaps_mentioned)),
            "open_questions": incoming.open_questions or base.open_questions,
            "interview_complete": incoming.interview_complete or base.interview_complete,
            "question_count": max(base.question_count, incoming.question_count),
        }
    )
    return derive_skills(merged)


def github_username_ok(username: str) -> bool:
    return bool(re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?", username))
