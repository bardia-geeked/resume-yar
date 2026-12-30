from typing import Literal

from pydantic import BaseModel, Field, field_validator


class EvidenceItem(BaseModel):
    id: str
    kind: Literal["project", "job", "education", "github_repo", "link"]
    title: str
    description: str = ""
    url: str | None = None
    skills_demonstrated: list[str] = Field(default_factory=list)
    source: Literal["pdf", "interview", "github"]


class SkillClaim(BaseModel):
    name: str
    evidence_ids: list[str] = Field(default_factory=list)
    note: str | None = None


class InterviewEvaluation(BaseModel):
    score: int = Field(ge=0, le=10)
    strong_points: list[str] = Field(default_factory=list)
    weak_points: list[str] = Field(default_factory=list)
    suggestions: list[str] = Field(default_factory=list)
    summary: str = ""


class JobInterviewState(BaseModel):
    interview_complete: bool = False
    question_count: int = 0
    interview_evaluation: InterviewEvaluation | None = None


class EvidenceProfile(BaseModel):
    full_name: str | None = None
    headline: str | None = None
    github_username: str | None = None
    skills: list[SkillClaim] = Field(default_factory=list)
    evidence: list[EvidenceItem] = Field(default_factory=list)
    gaps_mentioned: list[str] = Field(default_factory=list)
    open_questions: list[str] = Field(default_factory=list)
    interview_complete: bool = False
    question_count: int = 0
    interview_evaluation: InterviewEvaluation | None = None
    job_interviews: dict[str, JobInterviewState] = Field(default_factory=dict)

    @field_validator("skills")
    @classmethod
    def skills_must_have_evidence(cls, skills: list[SkillClaim]) -> list[SkillClaim]:
        return [s for s in skills if s.evidence_ids]


class ExtractedBundle(BaseModel):
    profile: EvidenceProfile
    next_question: str | None = None
    interview_complete: bool = False


class GithubIngestRequest(BaseModel):
    username: str = Field(min_length=1, max_length=39)


class InterviewRequest(BaseModel):
    message: str | None = None
    job_id: int | None = None
