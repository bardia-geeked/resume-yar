from unittest.mock import patch

from app.models.profile import EvidenceProfileRow
from app.schemas.job import (
    FitAssessment,
    GapItem,
    JobRequirements,
    LearningPlan,
    LearningPlanItem,
    MatchResult,
    ProvableItem,
    RewordItem,
)
from app.schemas.profile import EvidenceItem, EvidenceProfile, SkillClaim
from app.services.match import sanitize_match, sanitize_plan


def _profile() -> EvidenceProfile:
    return EvidenceProfile(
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


def test_unevidenced_skill_never_stays_in_provable():
    result = MatchResult(
        provable=[
            ProvableItem(requirement="Kubernetes", reason="claimed", evidence_ids=[]),
            ProvableItem(requirement="Python", reason="shop api", evidence_ids=["e1"]),
        ],
        reword=[],
        gaps=[],
        fit=FitAssessment(verdict="partial", reasons=["test"]),
    )
    out = sanitize_match(result, _profile())
    assert [p.requirement for p in out.provable] == ["Python"]
    assert any(g.requirement == "Kubernetes" for g in out.gaps)


def test_reword_without_evidence_becomes_gap():
    result = MatchResult(
        provable=[],
        reword=[RewordItem(requirement="Go", suggested_wording="I use Go", reason="x", evidence_ids=["missing"])],
        gaps=[],
        fit=FitAssessment(verdict="not_fit", reasons=["x"]),
    )
    out = sanitize_match(result, _profile())
    assert out.reword == []
    assert any(g.requirement == "Go" for g in out.gaps)


def test_plan_strips_urls_and_covers_must_haves():
    match = MatchResult(
        provable=[],
        reword=[],
        gaps=[GapItem(requirement="Kubernetes", priority="must_have", reason="missing")],
        fit=FitAssessment(verdict="not_fit", reasons=["x"]),
    )
    plan = LearningPlan(
        items=[
            LearningPlanItem(
                requirement="Kubernetes",
                what_to_learn="see https://k8s.io",
                mini_project="deploy nginx",
            )
        ]
    )
    out = sanitize_plan(plan, match)
    assert len(out.items) == 1
    assert "http" not in out.items[0].what_to_learn.lower()
    assert "http" not in out.items[0].mini_project.lower()


def _auth(client):
    res = client.post("/api/auth/signup", json={"email": "job@example.com", "password": "secret123"})
    return res.json()["access_token"]


def _seed_profile(client, token):
    from app.database import SessionLocal
    from app.services.auth import decode_access_token as dec

    payload = dec(token)
    user_id = int(payload["sub"])
    db = SessionLocal()
    db.add(
        EvidenceProfileRow(
            user_id=user_id,
            profile_json=_profile().model_dump(),
        )
    )
    db.commit()
    db.close()


def test_job_requires_profile(client):
    token = _auth(client)
    res = client.post(
        "/api/jobs",
        headers={"Authorization": f"Bearer {token}"},
        json={"text": "We need a senior Python engineer with Kubernetes and 5 years experience. Intern title."},
    )
    assert res.status_code == 200
    assert "event: error" in res.text


def test_job_match_end_to_end(client):
    token = _auth(client)
    _seed_profile(client, token)
    analysis = JobRequirements(
        title="Intern Python",
        seniority="intern",
        must_haves=["Python", "Kubernetes"],
        nice_to_haves=["Go"],
        red_flags=["intern title but senior skills"],
        summary="Intern role asking for Kubernetes",
    )
    match = MatchResult(
        provable=[ProvableItem(requirement="Python", reason="Shop API", evidence_ids=["e1"])],
        reword=[],
        gaps=[GapItem(requirement="Kubernetes", priority="must_have", reason="no evidence")],
        fit=FitAssessment(verdict="partial", score=40, reasons=["Python yes, K8s no"]),
    )
    plan = LearningPlan(
        items=[
            LearningPlanItem(
                requirement="Kubernetes",
                what_to_learn="pods and deployments",
                mini_project="Run a local k3s app and document it",
            )
        ]
    )
    with (
        patch("app.agent.match.structured_complete", side_effect=[analysis, match, plan]),
    ):
        res = client.post(
            "/api/jobs",
            headers={"Authorization": f"Bearer {token}"},
            json={"text": "Intern Python engineer. Must know Python and Kubernetes. Nice to have Go."},
        )
    assert res.status_code == 200
    assert "event: done" in res.text
    jobs = client.get("/api/jobs", headers={"Authorization": f"Bearer {token}"}).json()
    assert len(jobs) == 1
    detail = client.get(f"/api/jobs/{jobs[0]['id']}", headers={"Authorization": f"Bearer {token}"}).json()
    provable = [p["requirement"] for p in detail["match"]["provable"]]
    assert "Python" in provable
    assert "Kubernetes" not in provable
    assert any(g["requirement"] == "Kubernetes" for g in detail["match"]["gaps"])
    assert detail["plan"]["items"]
