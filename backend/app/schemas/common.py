"""Shared response shapes (design §6.3) and pagination."""

from __future__ import annotations

from typing import Annotated, Generic, TypeVar

from fastapi import Depends, Query
from pydantic import BaseModel, ConfigDict

T = TypeVar("T")


class Schema(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class RefItem(Schema):
    id: int
    name: str


class CityOut(Schema):
    id: int
    name: str
    state: str


class SkillOut(Schema):
    id: int
    name: str
    skill_type: str


class CompanyRef(Schema):
    id: int
    name: str


class UserOut(Schema):
    id: int
    email: str
    full_name: str
    role: str
    is_active: bool
    approval_status: str | None = None  # recruiters only


class Page(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int
    size: int


class PageParams:
    def __init__(self, page: int = Query(1, ge=1), size: int = Query(20, ge=1, le=100)):
        self.page = page
        self.size = size

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.size

    def wrap(self, items: list, total: int) -> dict:
        return {"items": items, "total": total, "page": self.page, "size": self.size}


Paging = Annotated[PageParams, Depends()]


def user_out(user) -> UserOut:
    out = UserOut.model_validate(user)
    if user.role == "recruiter" and user.recruiter_profile is not None:
        out.approval_status = user.recruiter_profile.approval_status
    return out
