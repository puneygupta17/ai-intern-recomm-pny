from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field

from .common import CityOut, OptionalLine, RefItem, Schema, SkillOut


class ProfileIn(BaseModel):
    institution: OptionalLine = Field(default=None, max_length=150)
    degree_id: int | None = None
    branch_id: int | None = None
    year_of_study: int | None = Field(default=None, ge=1, le=5)
    graduation_year: int | None = Field(default=None, ge=2000, le=2100)
    cgpa: float | None = Field(default=None, ge=0, le=10)


class SkillChoice(BaseModel):
    skill_id: int
    proficiency: Literal["beginner", "intermediate", "advanced"] | None = None


class SkillsIn(BaseModel):
    skills: list[SkillChoice] = Field(max_length=100)


class PreferencesIn(BaseModel):
    interest_category_ids: list[int] = Field(default_factory=list, max_length=20)
    preferred_city_ids: list[int] = Field(default_factory=list, max_length=20)
    work_mode: Literal["onsite", "remote", "hybrid", "any"] = "any"
    min_stipend: int | None = Field(default=None, ge=0, le=1_000_000)
    preferred_duration_months: int | None = Field(default=None, ge=1, le=12)
    available_from: date | None = None


class ConfirmSkillsIn(BaseModel):
    skill_ids: list[int] = Field(max_length=100)


class ResumeOut(BaseModel):
    original_filename: str
    size_bytes: int
    page_count: int
    uploaded_at: datetime


class StudentSkillOut(Schema):
    skill: SkillOut
    proficiency: str | None
    source: str


class Completeness(BaseModel):
    has_skills: bool
    has_interests: bool
    has_education: bool


class ProfileOut(BaseModel):
    institution: str | None
    degree: RefItem | None
    branch: RefItem | None
    year_of_study: int | None
    graduation_year: int | None
    cgpa: float | None
    skills: list[StudentSkillOut]
    interests: list[RefItem]
    preferred_cities: list[CityOut]
    work_mode: str
    min_stipend: int | None
    preferred_duration_months: int | None
    available_from: date | None
    resume: ResumeOut | None
    completeness: Completeness


class ResumeUploadOut(BaseModel):
    resume: ResumeOut
    extracted_skills: list[SkillOut]
