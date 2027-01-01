"""Shared response shapes (design §6.3) and pagination."""

from __future__ import annotations

import unicodedata
from typing import Annotated, Generic, TypeVar

from fastapi import Depends, Query
from pydantic import BaseModel, BeforeValidator, ConfigDict

T = TypeVar("T")

# Zero-width (non-)joiners are invisible too, but Indian scripts and emoji need them
_KEPT = {"\u200c", "\u200d"}
# NUL is left in place, so the database refuses it (422) instead of the value being changed silently
_REMOVED_CATEGORIES = {"Cc", "Cf", "Cs"}


# ----------------------------------------------------------------------------- text typed by people
def clean_block(value: object) -> object:
    """Text of several lines: removes control and invisible characters (such as right-to-left overrides) and
    the surrounding spaces, so a value made only of them becomes empty and fails a minimum length."""
    if not isinstance(value, str):
        return value  # the type check that follows refuses it
    kept = "".join(c for c in value
                   if c in "\n\r\t\0" or c in _KEPT or unicodedata.category(c) not in _REMOVED_CATEGORIES)
    text = kept.strip()
    return "" if all(c in _KEPT for c in text) else text


def clean_line(value: object) -> object:
    """clean_block for a one-line value: line breaks and tabs become spaces."""
    if not isinstance(value, str):
        return value
    return clean_block(" ".join(value.replace("\t", " ").splitlines()))


Line = Annotated[str, BeforeValidator(clean_line)]
Block = Annotated[str, BeforeValidator(clean_block)]
# For optional fields: a blank value means "not given"
OptionalLine = Annotated[str | None, BeforeValidator(lambda v: clean_line(v) or None)]
OptionalBlock = Annotated[str | None, BeforeValidator(lambda v: clean_block(v) or None)]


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
