from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from .common import CityOut, RefItem, SkillOut, UserOut
from .internship import InternshipDetail

SkillType = Literal["language", "framework", "library", "tool", "platform", "concept", "soft"]


class ReasonIn(BaseModel):
    reason: str | None = Field(default=None, max_length=500)


class RequiredReasonIn(BaseModel):
    reason: str = Field(min_length=3, max_length=500)


class PostedBy(BaseModel):
    id: int
    full_name: str
    email: str


class AdminPostingOut(InternshipDetail):
    status: str
    posted_by: PostedBy


class AdminUserOut(UserOut):
    created_at: datetime


class UserPatch(BaseModel):
    is_active: bool


class AliasOut(BaseModel):
    id: int
    alias: str


class SkillUsage(BaseModel):
    students: int
    internships: int


class AdminSkillOut(SkillOut):
    aliases: list[AliasOut]
    is_active: bool
    usage: SkillUsage


class SkillCreate(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    skill_type: SkillType
    aliases: list[str] = Field(default_factory=list, max_length=20)


class SkillPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=80)
    skill_type: SkillType | None = None
    is_active: bool | None = None


class AliasIn(BaseModel):
    alias: str = Field(min_length=1, max_length=80)


class MergeIn(BaseModel):
    into_skill_id: int


class MetaOptions(BaseModel):
    degrees: list[RefItem]
    branches: list[RefItem]
    categories: list[RefItem]
    cities: list[CityOut]
    work_modes: list[str]
    min_android_build: int  # the Android app asks for an update when its build is older


