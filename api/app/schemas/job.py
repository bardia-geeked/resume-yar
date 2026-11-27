from typing import Literal

from pydantic import BaseModel, Field, field_validator


class JobRequirements(BaseModel):
    title: str | None = None
    seniority: Literal["intern", "junior", "mid", "senior", "unknown"] = "unknown"
    must_haves: list[str] = Field(default_factory=list)
    nice_to_haves: list[str] = Field(default_factory=list)
    red_flags: list[str] = Field(default_factory=list)
    summary: str = ""


class ProvableItem(BaseModel):
    requirement: str
    reason: str
    evidence_ids: list[str] = Field(default_factory=list)


class RewordItem(BaseModel):
    requirement: str
    current_wording: str = ""
    suggested_wording: str
    reason: str
    evidence_ids: list[str] = Field(default_factory=list)


class GapItem(BaseModel):
    requirement: str
    priority: Literal["must_have", "nice_to_have"]
    reason: str


class FitAssessment(BaseModel):
    verdict: Literal["fit", "partial", "not_fit"]
    score: int | None = None
    reasons: list[str] = Field(default_factory=list)

    @field_validator("score")
    @classmethod
    def score_range(cls, v: int | None) -> int | None:
        if v is None:
            return v
        return max(0, min(100, v))


class MatchResult(BaseModel):
    provable: list[ProvableItem] = Field(default_factory=list)
    reword: list[RewordItem] = Field(default_factory=list)
    gaps: list[GapItem] = Field(default_factory=list)
    fit: FitAssessment


class LearningPlanItem(BaseModel):
    requirement: str
    priority: Literal["must_have", "nice_to_have"] = "must_have"
    what_to_learn: str
    mini_project: str


class LearningPlan(BaseModel):
    items: list[LearningPlanItem] = Field(default_factory=list)


class JobAdRequest(BaseModel):
    text: str = Field(min_length=20, max_length=20000)
