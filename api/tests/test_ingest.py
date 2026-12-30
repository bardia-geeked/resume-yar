from unittest.mock import patch

from app.schemas.profile import EvidenceItem, EvidenceProfile, ExtractedBundle, InterviewEvaluation, SkillClaim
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
    assert client.delete("/api/profile/runs").status_code == 401


def test_clear_runs_only_deletes_current_user(client):
    from app.database import SessionLocal
    from app.services.agent_log import add_step, start_run
    from app.services.auth import decode_access_token

    token_a = _auth(client)
    res_b = client.post("/api/auth/signup", json={"email": "other@example.com", "password": "secret123"})
    token_b = res_b.json()["access_token"]

    uid_a = int(decode_access_token(token_a)["sub"])
    uid_b = int(decode_access_token(token_b)["sub"])

    db = SessionLocal()
    try:
        run_a = start_run(db, uid_a, "ingest_pdf")
        add_step(db, run_a.id, "ingest_profile", "step a")
        run_b = start_run(db, uid_b, "ingest_github")
        add_step(db, run_b.id, "ingest_profile", "step b")
    finally:
        db.close()

    headers_a = {"Authorization": f"Bearer {token_a}"}
    headers_b = {"Authorization": f"Bearer {token_b}"}

    assert len(client.get("/api/profile/runs", headers=headers_a).json()) == 1
    del_res = client.delete("/api/profile/runs", headers=headers_a)
    assert del_res.status_code == 204
    assert client.get("/api/profile/runs", headers=headers_a).json() == []
    assert len(client.get("/api/profile/runs", headers=headers_b).json()) == 1


def test_interview_streams_done_and_persists_messages(client):
    token = _auth(client)
    headers = {"Authorization": f"Bearer {token}"}
    reply = ExtractedBundle(
        profile=EvidenceProfile(
            evidence=[
                EvidenceItem(
                    id="i1",
                    kind="project",
                    title="Shop API",
                    description="Built with FastAPI",
                    skills_demonstrated=["FastAPI"],
                    source="interview",
                )
            ]
        ),
        next_question="چند کاربر همزمان داشت؟",
        interview_complete=False,
    )
    with patch("app.agent.ingest.structured_complete", return_value=reply):
        res = client.post(
            "/api/profile/interview",
            headers=headers,
            json={"message": "یک API با FastAPI ساختم"},
        )
    assert res.status_code == 200
    assert "event: done" in res.text
    assert "چند کاربر همزمان داشت؟" in res.text
    history = client.get("/api/profile/interview", headers=headers).json()
    assert [m["role"] for m in history] == ["user", "assistant"]
    assert history[1]["content"] == "چند کاربر همزمان داشت؟"


def test_interview_completion_generates_evaluation_and_score(client):
    token = _auth(client)
    headers = {"Authorization": f"Bearer {token}"}
    reply = ExtractedBundle(
        profile=EvidenceProfile(
            evidence=[
                EvidenceItem(
                    id="i1",
                    kind="project",
                    title="Shop API",
                    description="Built with FastAPI and Postgres",
                    skills_demonstrated=["FastAPI", "PostgreSQL"],
                    source="interview",
                )
            ]
        ),
        next_question=None,
        interview_complete=True,
    )
    evaluation = InterviewEvaluation(
        score=8,
        strong_points=["توضیح دقیق معماری FastAPI"],
        weak_points=["ذکر نشدن معیارهای کارایی"],
        suggestions=["افزودن لینک گیت‌هاب پروژه"],
        summary="عملکرد خوب با شواهد فنی مشخص.",
    )
    with patch("app.agent.ingest.structured_complete", side_effect=[reply, evaluation]):
        res = client.post(
            "/api/profile/interview",
            headers=headers,
            json={"message": "یک API فروشگاهی با FastAPI و PostgreSQL ساختم"},
        )
    assert res.status_code == 200
    assert "event: done" in res.text
    profile = client.get("/api/profile", headers=headers).json()
    assert profile["interview_complete"] is True
    ev = profile["interview_evaluation"]
    assert ev["score"] == 8
    assert ev["strong_points"] == ["توضیح دقیق معماری FastAPI"]
    assert ev["weak_points"] == ["ذکر نشدن معیارهای کارایی"]
    assert ev["suggestions"] == ["افزودن لینک گیت‌هاب پروژه"]


def test_job_specific_interview_and_delete_job(client):
    from app.database import SessionLocal
    from app.models.job import JobAd
    from app.services.auth import decode_access_token

    token = _auth(client)
    headers = {"Authorization": f"Bearer {token}"}
    user_id = int(decode_access_token(token)["sub"])

    db = SessionLocal()
    try:
        job = JobAd(user_id=user_id, text="Backend Python Engineer with FastAPI", analysis_json={"title": "Backend Python"})
        db.add(job)
        db.commit()
        db.refresh(job)
        job_id = job.id
    finally:
        db.close()

    reply = ExtractedBundle(
        profile=EvidenceProfile(
            evidence=[
                EvidenceItem(
                    id="j1",
                    kind="project",
                    title="FastAPI Service",
                    description="Production API",
                    skills_demonstrated=["FastAPI"],
                    source="interview",
                )
            ]
        ),
        next_question="آیا تست خودکار هم نوشته‌اید؟",
        interview_complete=False,
    )
    with patch("app.agent.ingest.structured_complete", return_value=reply):
        res = client.post(
            "/api/profile/interview",
            headers=headers,
            json={"message": "سرویس FastAPI ساختم", "job_id": job_id},
        )
    assert res.status_code == 200
    assert "event: done" in res.text

    # General interview remains empty while job-specific interview has the conversation
    assert client.get("/api/profile/interview", headers=headers).json() == []
    job_chat = client.get(f"/api/profile/interview?job_id={job_id}", headers=headers).json()
    assert [m["role"] for m in job_chat] == ["user", "assistant"]

    profile = client.get("/api/profile", headers=headers).json()
    assert profile["interview_complete"] is False
    assert str(job_id) in profile["job_interviews"]
    assert profile["job_interviews"][str(job_id)]["question_count"] == 1

    # Deleting the job ad removes the ad and its interview messages
    del_res = client.delete(f"/api/jobs/{job_id}", headers=headers)
    assert del_res.status_code == 204
    assert client.get(f"/api/jobs/{job_id}", headers=headers).status_code == 404
    assert client.get(f"/api/profile/interview?job_id={job_id}", headers=headers).json() == []


def test_start_interview_always_asks_question_first(client):
    token = _auth(client)
    headers = {"Authorization": f"Bearer {token}"}
    # Even if LLM returns interview_complete=True on empty start message, server must ask first question
    premature = ExtractedBundle(
        profile=EvidenceProfile(),
        next_question="مهم‌ترین پروژه بک‌اندی که پیاده‌سازی کرده‌اید چیست؟",
        interview_complete=True,
    )
    with patch("app.agent.ingest.structured_complete", return_value=premature):
        res = client.post(
            "/api/profile/interview",
            headers=headers,
            json={"message": None},
        )
    assert res.status_code == 200
    assert "event: done" in res.text
    assert "مهم‌ترین پروژه بک‌اندی" in res.text
    profile = client.get("/api/profile", headers=headers).json()
    assert profile["interview_complete"] is False
    assert profile["interview_evaluation"] is None
    history = client.get("/api/profile/interview", headers=headers).json()
    assert len(history) == 1
    assert history[0]["role"] == "assistant"
