from app.schemas.profile import EvidenceItem, EvidenceProfile, SkillClaim
from app.services.evidence import derive_skills, merge_profiles, sanitize_urls


def test_skill_without_evidence_ids_is_stripped():
    profile = EvidenceProfile(
        skills=[SkillClaim(name="Kubernetes", evidence_ids=[])],
        evidence=[],
    )
    assert profile.skills == []


def test_derive_skills_only_from_evidence():
    profile = EvidenceProfile(
        evidence=[
            EvidenceItem(
                id="e1",
                kind="project",
                title="Shop API",
                description="FastAPI shop",
                skills_demonstrated=["Python", "FastAPI"],
                source="pdf",
            )
        ]
    )
    out = derive_skills(profile)
    names = {s.name for s in out.skills}
    assert names == {"Python", "FastAPI"}
    for skill in out.skills:
        assert skill.evidence_ids == ["e1"]


def test_fabricated_url_is_removed():
    profile = EvidenceProfile(
        evidence=[
            EvidenceItem(
                id="e1",
                kind="project",
                title="Shop",
                url="https://invented.example/project",
                source="pdf",
            )
        ]
    )
    out = sanitize_urls(profile, source_text="Shop built with Python")
    assert out.evidence[0].url is None


def test_url_kept_when_present_in_source():
    url = "https://github.com/ali/shop"
    profile = EvidenceProfile(
        evidence=[EvidenceItem(id="e1", kind="project", title="Shop", url=url, source="pdf")]
    )
    out = sanitize_urls(profile, source_text=f"See {url}")
    assert out.evidence[0].url == url


def test_merge_does_not_keep_skill_without_evidence():
    base = EvidenceProfile()
    incoming = EvidenceProfile(
        skills=[SkillClaim(name="Go", evidence_ids=["missing"])],
        evidence=[],
    )
    merged = merge_profiles(base, incoming)
    assert merged.skills == []
