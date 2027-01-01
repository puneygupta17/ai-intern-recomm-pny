from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field, model_validator

from .common import Block, CityOut, CompanyRef, Line, OptionalBlock, RefItem, SkillOut

# Far more than there are degrees or branches to choose from; years are 1 to 5
MAX_ELIGIBLE = 50
MAX_ELIGIBLE_YEARS = 5

Source = Literal["recommendation", "search", "saved", "direct"]

# Shown in the API documentation for the two fields that say where an internship is
CITY_HELP = "India only: a city id from /meta/options. Required unless work_mode is remote."
WORK_MODE_HELP = "India only: a remote internship must be open to applicants in India."


class InternshipSummary(BaseModel):
    id: int
    title: str
    company: CompanyRef
    category: RefItem
    work_mode: str
    city: CityOut | None
    stipend_monthly: int | None  # None for imported postings (not listed on the source board)
    duration_months: int | None
    deadline: date | None
    source: str  # recruiter | synthetic | an import source (app/ingest/sources.py)
    external_url: str | None  # where to apply, for imported postings
    location_text: str | None  # free-text place when an imported posting has no matching city
    required_skills: list[SkillOut]


class InternshipDetail(InternshipSummary):
    description: str
    preferred_skills: list[SkillOut]
    openings: int
    start_date: date | None
    min_cgpa: float | None
    eligible_degrees: list[RefItem]
    eligible_branches: list[RefItem]
    eligible_years: list[int]


class EligibilityReason(BaseModel):
    rule: str
    message: str


class Eligibility(BaseModel):
    eligible: bool
    reasons: list[EligibilityReason]


class StudentListing(InternshipSummary):
    eligibility: Eligibility
    saved: bool
    applied: bool


class SkillGap(BaseModel):
    matched_required: list[SkillOut]
    missing_required: list[SkillOut]
    matched_preferred: list[SkillOut]
    missing_preferred: list[SkillOut]


class ExplanationReason(BaseModel):
    component: str
    text: str
    value: float


class MatchedPreference(BaseModel):
    type: str
    text: str


class Explanation(BaseModel):
    reasons: list[ExplanationReason]
    matched_skills: list[SkillOut]
    missing_skills: list[SkillOut]
    matched_preferences: list[MatchedPreference]
    components: dict[str, float | None]
    weights: dict[str, float]
    contributions: dict[str, float]


class StudentInternshipDetail(InternshipDetail):
    eligibility: Eligibility
    saved: bool
    applied: bool
    application_id: int | None = None
    explanation: Explanation | None = None


class RecommendationOut(BaseModel):
    rank: int
    score: float
    score_percent: int
    internship: InternshipSummary
    explanation: Explanation
    saved: bool


class RecommendationsOut(BaseModel):
    items: list[RecommendationOut]
    reason: Literal["PROFILE_INCOMPLETE", "NO_ELIGIBLE_INTERNSHIPS"] | None
    cold_start: bool
    model_version: str
    generated_at: datetime


class GapSkill(BaseModel):
    skill: SkillOut
    needed_by: int
    required_in: int


class AggregateSkillGap(BaseModel):
    based_on: int
    skills: list[GapSkill]


class DismissIn(BaseModel):
    reason: OptionalBlock = Field(default=None, max_length=200)


class InternshipBase(BaseModel):
    title: Line = Field(min_length=3, max_length=150)
    description: Block = Field(min_length=50, max_length=5000)
    category_id: int
    work_mode: Literal["onsite", "remote", "hybrid"] = Field(description=WORK_MODE_HELP)
    city_id: int | None = Field(default=None, description=CITY_HELP)
    stipend_monthly: int = Field(ge=0, le=1_000_000)
    duration_months: int = Field(ge=1, le=12)
    openings: int = Field(default=1, ge=1, le=1000)
    start_date: date
    deadline: date
    min_cgpa: float | None = Field(default=None, ge=0, le=10)
    required_skill_ids: list[int] = Field(min_length=1, max_length=30)
    preferred_skill_ids: list[int] = Field(default_factory=list, max_length=30)
    eligible_degree_ids: list[int] = Field(default_factory=list, max_length=MAX_ELIGIBLE)
    eligible_branch_ids: list[int] = Field(default_factory=list, max_length=MAX_ELIGIBLE)
    eligible_years: list[int] = Field(default_factory=list, max_length=MAX_ELIGIBLE_YEARS)


class InternshipCreate(InternshipBase):
    @model_validator(mode="after")
    def check(self):
        check_posting_rules(self.work_mode, self.city_id, self.start_date, self.deadline,
                            self.required_skill_ids, self.preferred_skill_ids, self.eligible_years)
        return self


class InternshipPatch(BaseModel):
    """Any subset of the create fields; the merged result is re-validated in the service."""

    title: Line | None = Field(default=None, min_length=3, max_length=150)
    description: Block | None = Field(default=None, min_length=50, max_length=5000)
    category_id: int | None = None
    work_mode: Literal["onsite", "remote", "hybrid"] | None = Field(default=None, description=WORK_MODE_HELP)
    city_id: int | None = Field(default=None, description=CITY_HELP)
    stipend_monthly: int | None = Field(default=None, ge=0, le=1_000_000)
    duration_months: int | None = Field(default=None, ge=1, le=12)
    openings: int | None = Field(default=None, ge=1, le=1000)
    start_date: date | None = None
    deadline: date | None = None
    min_cgpa: float | None = Field(default=None, ge=0, le=10)
    required_skill_ids: list[int] | None = Field(default=None, min_length=1, max_length=30)
    preferred_skill_ids: list[int] | None = Field(default=None, max_length=30)
    eligible_degree_ids: list[int] | None = Field(default=None, max_length=MAX_ELIGIBLE)
    eligible_branch_ids: list[int] | None = Field(default=None, max_length=MAX_ELIGIBLE)
    eligible_years: list[int] | None = Field(default=None, max_length=MAX_ELIGIBLE_YEARS)


def check_posting_rules(work_mode, city_id, start_date, deadline, required, preferred, years) -> None:
    if work_mode != "remote" and city_id is None:
        raise ValueError("city_id is required unless the internship is remote; choose a city in India")
    if deadline > start_date:
        raise ValueError("deadline must be on or before start_date")
    if set(required) & set(preferred):
        raise ValueError("a skill cannot be both required and preferred")
    if len(set(required)) != len(required) or len(set(preferred)) != len(preferred):
        raise ValueError("duplicate skills")
    if any(y < 1 or y > 5 for y in years):
        raise ValueError("eligible_years must be between 1 and 5")
