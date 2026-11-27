import io

import httpx
import pdfplumber
from sqlalchemy.orm import Session

from app.models.profile import EvidenceProfileRow
from app.schemas.profile import EvidenceProfile
from app.schemas.resume import Resume
from app.services.evidence import empty_profile
from app.services.pdf import render_resume_pdf as _render_resume_pdf


def parse_pdf(file_bytes: bytes) -> str:
    with pdfplumber.open(io.BytesIO(file_bytes)) as pdf:
        parts = [(page.extract_text() or "").strip() for page in pdf.pages]
    text = "\n\n".join(p for p in parts if p).strip()
    if not text:
        raise ValueError("متن قابل استخراج در PDF پیدا نشد")
    return text[:20000]


def fetch_github_profile(username: str) -> dict:
    headers = {"User-Agent": "resumeyar", "Accept": "application/vnd.github+json"}
    with httpx.Client(timeout=10.0, headers=headers) as client:
        user_res = client.get(f"https://api.github.com/users/{username}")
        if user_res.status_code == 404:
            raise ValueError("کاربر گیت‌هاب پیدا نشد")
        user_res.raise_for_status()
        user = user_res.json()
        repos_res = client.get(
            f"https://api.github.com/users/{username}/repos",
            params={"sort": "updated", "per_page": 10, "type": "owner"},
        )
        repos_res.raise_for_status()
        repos = repos_res.json()
    return {
        "login": user.get("login"),
        "name": user.get("name"),
        "bio": user.get("bio"),
        "html_url": user.get("html_url"),
        "public_repos": user.get("public_repos"),
        "repos": [
            {
                "name": r.get("name"),
                "description": r.get("description"),
                "html_url": r.get("html_url"),
                "language": r.get("language"),
                "stargazers_count": r.get("stargazers_count"),
                "fork": r.get("fork"),
            }
            for r in repos
            if not r.get("fork")
        ],
    }


def load_profile(db: Session, user_id: int) -> EvidenceProfile:
    row = db.get(EvidenceProfileRow, user_id)
    if row is None or not row.profile_json:
        return empty_profile()
    return EvidenceProfile.model_validate(row.profile_json)


def save_evidence(db: Session, user_id: int, profile: EvidenceProfile) -> EvidenceProfile:
    row = db.get(EvidenceProfileRow, user_id)
    data = profile.model_dump()
    if row is None:
        row = EvidenceProfileRow(user_id=user_id, profile_json=data)
        db.add(row)
    else:
        row.profile_json = data
    db.commit()
    return profile


def update_profile(db: Session, user_id: int, profile: EvidenceProfile) -> EvidenceProfile:
    return save_evidence(db, user_id, profile)


def render_resume_pdf(resume: Resume) -> bytes:
    return _render_resume_pdf(resume)
