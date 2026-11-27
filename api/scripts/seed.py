import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database import SessionLocal, ensure_schema
from app.models.job import JobAd
from app.models.profile import EvidenceProfileRow
from app.models.user import User
from app.schemas.job import FitAssessment, GapItem, JobRequirements, LearningPlan, LearningPlanItem, MatchResult, ProvableItem, RewordItem
from app.schemas.profile import EvidenceItem, EvidenceProfile, SkillClaim
from app.schemas.resume import Resume, ResumeBullet, ResumeSection
from app.services.auth import hash_password

DEMO_EMAIL = "demo@example.com"
DEMO_PASSWORD = "demo12345"


def build_profile() -> EvidenceProfile:
    return EvidenceProfile(
        full_name="علی رضایی",
        headline="توسعه‌دهنده بک‌اند پایتون",
        github_username="alirezaei",
        skills=[
            SkillClaim(name="Python", evidence_ids=["e1"]),
            SkillClaim(name="FastAPI", evidence_ids=["e1"]),
            SkillClaim(name="PostgreSQL", evidence_ids=["e2"]),
        ],
        evidence=[
            EvidenceItem(
                id="e1",
                kind="project",
                title="فروشگاه API",
                description="API فروشگاه با FastAPI و JWT",
                url="https://github.com/alirezaei/shop-api",
                skills_demonstrated=["Python", "FastAPI"],
                source="github",
            ),
            EvidenceItem(
                id="e2",
                kind="job",
                title="توسعه‌دهنده بک‌اند",
                description="طراحی جداول و کوئری‌های PostgreSQL برای گزارش فروش",
                skills_demonstrated=["PostgreSQL", "Python"],
                source="interview",
            ),
        ],
        interview_complete=True,
        question_count=3,
    )


def build_match() -> tuple[JobRequirements, MatchResult, LearningPlan, Resume]:
    analysis = JobRequirements(
        title="کارآموز پایتون",
        seniority="intern",
        must_haves=["Python", "FastAPI", "Kubernetes"],
        nice_to_haves=["Go"],
        red_flags=["عنوان کارآموز اما درخواست Kubernetes"],
        summary="نقش کارآموز با مهارت‌های سینیور",
    )
    match = MatchResult(
        provable=[
            ProvableItem(requirement="Python", reason="پروژه فروشگاه API", evidence_ids=["e1"]),
            ProvableItem(requirement="FastAPI", reason="همان پروژه", evidence_ids=["e1"]),
        ],
        reword=[
            RewordItem(
                requirement="PostgreSQL",
                current_wording="با دیتابیس کار کردم",
                suggested_wording="طراحی جداول و کوئری‌های PostgreSQL برای گزارش فروش",
                reason="شواهد هست اما بیان ضعیف است",
                evidence_ids=["e2"],
            )
        ],
        gaps=[GapItem(requirement="Kubernetes", priority="must_have", reason="هیچ شاهدی نیست")],
        fit=FitAssessment(verdict="partial", score=55, reasons=["پایتون و FastAPI قابل اثبات‌اند", "Kubernetes شکاف است"]),
    )
    plan = LearningPlan(
        items=[
            LearningPlanItem(
                requirement="Kubernetes",
                priority="must_have",
                what_to_learn="پاد، دیپلویمنت، سرویس",
                mini_project="یک API ساده را با k3s روی ماشین محلی بالا بیاورید و مراحل را بنویسید.",
            )
        ]
    )
    resume = Resume(
        language="fa",
        full_name="علی رضایی",
        headline="توسعه‌دهنده بک‌اند پایتون",
        summary="تجربه ساخت API فروشگاه با FastAPI.",
        skills=["Python", "FastAPI", "PostgreSQL"],
        sections=[
            ResumeSection(
                title="پروژه‌ها",
                bullets=[ResumeBullet(text="ساخت API فروشگاه با FastAPI و JWT", evidence_ids=["e1"])],
            )
        ],
    )
    return analysis, match, plan, resume


def seed() -> None:
    ensure_schema()
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.email == DEMO_EMAIL).one_or_none()
        if user is None:
            user = User(email=DEMO_EMAIL, password_hash=hash_password(DEMO_PASSWORD))
            db.add(user)
            db.commit()
            db.refresh(user)
        profile = build_profile()
        row = db.get(EvidenceProfileRow, user.id)
        if row is None:
            db.add(EvidenceProfileRow(user_id=user.id, profile_json=profile.model_dump()))
        else:
            row.profile_json = profile.model_dump()
        analysis, match, plan, resume = build_match()
        existing = db.query(JobAd).filter(JobAd.user_id == user.id).first()
        payload = dict(
            text="استخدام کارآموز پایتون. مسلط به Python و FastAPI. آشنایی با Kubernetes الزامی. Go امتیاز است.",
            analysis_json=analysis.model_dump(),
            match_json=match.model_dump(),
            plan_json=plan.model_dump(),
            resume_json=resume.model_dump(),
        )
        if existing is None:
            db.add(JobAd(user_id=user.id, **payload))
        else:
            for key, value in payload.items():
                setattr(existing, key, value)
        db.commit()
        print(f"demo user: {DEMO_EMAIL} / {DEMO_PASSWORD}")
    finally:
        db.close()


if __name__ == "__main__":
    seed()
