from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from .common import OptionalBlock, RefItem, SkillOut
from .internship import InternshipSummary


class ApplyIn(BaseModel):
    cover_note: OptionalBlock = Field(default=None, max_length=1000)


class HistoryOut(BaseModel):
    from_status: str | None
    to_status: str
    changed_at: datetime
    note: str | None


class ApplicationOut(BaseModel):
    id: int
    internship: InternshipSummary
    status: str
    cover_note: str | None
    applied_at: datetime
    history: list[HistoryOut]


class StatusIn(BaseModel):
    status: Literal["under_review", "shortlisted", "selected", "rejected"]
    note: OptionalBlock = Field(default=None, max_length=500)


class ApplicantStudent(BaseModel):
    id: int
    full_name: str
    email: str
    institution: str | None
    degree: RefItem | None
    branch: RefItem | None
    year_of_study: int | None
    cgpa: float | None


class Match(BaseModel):
    score: float
    score_percent: int
    components: dict[str, float | None]
    contributions: dict[str, float]
    matched_skills: list[SkillOut]
    missing_skills: list[SkillOut]


class ApplicantOut(BaseModel):
    application_id: int
    status: str
    applied_at: datetime
    student: ApplicantStudent
    match: Match


class ApplicantDetail(ApplicantOut):
    cover_note: str | None
    skills: list[SkillOut]
    history: list[HistoryOut]
