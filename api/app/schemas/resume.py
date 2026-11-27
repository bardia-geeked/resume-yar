from typing import Literal

from pydantic import BaseModel, Field, field_validator


class ResumeBullet(BaseModel):
    text: str
    evidence_ids: list[str] = Field(default_factory=list)


class ResumeSection(BaseModel):
    title: str
    bullets: list[ResumeBullet] = Field(default_factory=list)


class Resume(BaseModel):
    language: Literal["fa", "en"] = "fa"
    full_name: str
    headline: str = ""
    summary: str = ""
    skills: list[str] = Field(default_factory=list)
    sections: list[ResumeSection] = Field(default_factory=list)

    @field_validator("skills")
    @classmethod
    def drop_empty_skills(cls, skills: list[str]) -> list[str]:
        return [s.strip() for s in skills if s.strip()]


class FeedbackRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)


class FeedbackBundle(BaseModel):
    profile: dict = Field(default_factory=dict)
    deemphasize: list[str] = Field(default_factory=list)
    reply: str = ""
