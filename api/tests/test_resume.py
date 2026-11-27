from unittest.mock import patch

from app.database import SessionLocal
from app.models.job import JobAd
from app.models.profile import EvidenceProfileRow
from app.schemas.job import FitAssessment, GapItem, MatchResult, ProvableItem
from app.schemas.profile import EvidenceItem, EvidenceProfile, SkillClaim
from app.schemas.resume import Resume, ResumeBullet, ResumeSection
from app.services.auth import decode_access_token
from app.services.resume import sanitize_resume


def _profile() -> EvidenceProfile:
    return EvidenceProfile(
        full_name="Ali",
        skills=[SkillClaim(name="Python", evidence_ids=["e1"])],
        evidence=[
            EvidenceItem(
                id="e1",
                kind="project",
                title="Shop API",
                description="FastAPI shop",
                skills_demonstrated=["Python"],
                source="pdf",
            )
        ],
    )


def _match() -> MatchResult:
    return MatchResult(
        provable=[ProvableItem(requirement="Python", reason="Shop API", evidence_ids=["e1"])],
        reword=[],
        gaps=[GapItem(requirement="Kubernetes", priority="must_have", reason="no evidence")],
        fit=FitAssessment(verdict="partial", reasons=["python only"]),
    )


def test_skill_without_evidence_never_in_resume():
    resume = Resume(
        language="en",
        full_name="Ali",
        skills=["Python", "Kubernetes"],
        sections=[
            ResumeSection(
                title="Experience",
                bullets=[
                    ResumeBullet(text="Built Shop API", evidence_ids=["e1"]),
                    ResumeBullet(text="Ran Kubernetes clusters", evidence_ids=[]),
                ],
            )
        ],
    )
    out = sanitize_resume(resume, _profile(), _match())
    assert "Kubernetes" not in out.skills
    assert "Python" in out.skills
    texts = [b.text for s in out.sections for b in s.bullets]
    assert "Built Shop API" in texts
    assert not any("Kubernetes" in t for t in texts)
    for bullet in [b for s in out.sections for b in s.bullets]:
        assert bullet.evidence_ids


def _auth(client):
    res = client.post("/api/auth/signup", json={"email": "resume@example.com", "password": "secret123"})
    return res.json()["access_token"]


def _seed(token, match: MatchResult | None = None):
    user_id = int(decode_access_token(token)["sub"])
    db = SessionLocal()
    db.add(EvidenceProfileRow(user_id=user_id, profile_json=_profile().model_dump()))
    job = JobAd(
        user_id=user_id,
        text="Looking for a Python intern who also knows Kubernetes.",
        analysis_json={"title": "Intern Python", "seniority": "intern", "must_haves": ["Python", "Kubernetes"]},
        match_json=(match or _match()).model_dump(),
        plan_json={"items": []},
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    job_id = job.id
    db.close()
    return job_id


def test_generate_resume_drops_unevidenced_skill(client):
    token = _auth(client)
    job_id = _seed(token)
    fabricated = Resume(
        language="en",
        full_name="Ali",
        skills=["Python", "Kubernetes"],
        sections=[
            ResumeSection(
                title="Experience",
                bullets=[ResumeBullet(text="Python shop", evidence_ids=["e1"])],
            )
        ],
    )
    with patch("app.agent.resume.structured_complete", return_value=fabricated):
        res = client.post(
            f"/api/jobs/{job_id}/resume",
            headers={"Authorization": f"Bearer {token}"},
        )
    assert res.status_code == 200
    assert "event: done" in res.text
    detail = client.get(f"/api/jobs/{job_id}", headers={"Authorization": f"Bearer {token}"}).json()
    assert "Kubernetes" not in detail["resume"]["skills"]
    pdf = client.get(f"/api/jobs/{job_id}/resume.pdf", headers={"Authorization": f"Bearer {token}"})
    assert pdf.status_code == 200
    assert pdf.content[:4] == b"%PDF"


def test_feedback_requires_match(client):
    token = _auth(client)
    user_id = int(decode_access_token(token)["sub"])
    db = SessionLocal()
    db.add(EvidenceProfileRow(user_id=user_id, profile_json=_profile().model_dump()))
    job = JobAd(user_id=user_id, text="Python intern role needing kubernetes experience.")
    db.add(job)
    db.commit()
    db.refresh(job)
    job_id = job.id
    db.close()
    res = client.post(
        f"/api/jobs/{job_id}/feedback",
        headers={"Authorization": f"Bearer {token}"},
        json={"message": "I also built a CLI in Python"},
    )
    assert "event: error" in res.text
