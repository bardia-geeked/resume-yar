from unittest.mock import patch

from app.schemas.profile import EvidenceItem, EvidenceProfile, ExtractedBundle, SkillClaim
from app.services.pdf import render_sample_pdf


def _auth(client):
    res = client.post("/api/auth/signup", json={"email": "seeker@example.com", "password": "secret123"})
    return res.json()["access_token"]


def test_get_empty_profile(client):
    token = _auth(client)
    res = client.get("/api/profile", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 200
    body = res.json()
    assert body["evidence"] == []
    assert body["skills"] == []


def test_pdf_ingest_persists_only_evidenced_skills(client):
    token = _auth(client)
    pdf = render_sample_pdf()
    extracted = ExtractedBundle(
        profile=EvidenceProfile(
            full_name="Ali",
            skills=[SkillClaim(name="GhostSkill", evidence_ids=[])],
            evidence=[
                EvidenceItem(
                    id="p1",
                    kind="project",
                    title="رزومه‌یار",
                    description="PDF آزمایشی",
                    skills_demonstrated=["WeasyPrint"],
                    source="pdf",
                )
            ],
        )
    )
    with patch("app.agent.ingest.structured_complete", return_value=extracted):
        res = client.post(
            "/api/profile/pdf",
            headers={"Authorization": f"Bearer {token}"},
            files={"file": ("resume.pdf", pdf, "application/pdf")},
        )
    assert res.status_code == 200
    text = res.text
    assert "event: done" in text
    profile = client.get("/api/profile", headers={"Authorization": f"Bearer {token}"}).json()
    skill_names = [s["name"] for s in profile["skills"]]
    assert "GhostSkill" not in skill_names
    assert "WeasyPrint" in skill_names
    assert all(s["evidence_ids"] for s in profile["skills"])


def test_github_username_validation(client):
    token = _auth(client)
    res = client.post(
        "/api/profile/github",
        headers={"Authorization": f"Bearer {token}"},
        json={"username": "bad username"},
    )
    assert res.status_code == 200
    assert "event: error" in res.text


def test_runs_require_auth(client):
    res = client.get("/api/profile")
    assert res.status_code == 401
