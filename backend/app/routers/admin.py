"""Admin endpoints (FR-A-02 to FR-A-07). Every route needs the admin role."""

from typing import Literal

from fastapi import APIRouter, Request

from app.core.deps import DB, Admin, Engine, Today
from app.schemas.admin import (AdminPostingOut, AdminSkillOut, AdminUserOut, AliasIn, AliasOut, MergeIn,
                               PerformanceOut, ReasonIn, RequiredReasonIn, SkillCreate, SkillPatch, UserPatch)
from app.schemas.common import Page, Paging, UserOut
from app.schemas.recruiter import AdminRecruiterOut, StatusOut
from app.services import admin_service, analytics_service, skill_service

router = APIRouter(prefix="/admin", tags=["admin"])


# ----------------------------------------------------------------------------- recruiters
@router.get("/recruiters", response_model=Page[AdminRecruiterOut])
def recruiters(admin: Admin, db: DB, paging: Paging,
               status: Literal["pending", "approved", "rejected"] = "pending"):
    return admin_service.list_recruiters(db, paging, status)


@router.post("/recruiters/{user_id}/approve", response_model=AdminRecruiterOut)
def approve_recruiter(user_id: int, admin: Admin, db: DB):
    return admin_service.review_recruiter(db, admin, user_id, approve=True, reason=None)


@router.post("/recruiters/{user_id}/reject", response_model=AdminRecruiterOut)
def reject_recruiter(user_id: int, admin: Admin, db: DB, data: ReasonIn | None = None):
    return admin_service.review_recruiter(db, admin, user_id, approve=False, reason=data.reason if data else None)


# ----------------------------------------------------------------------------- postings
@router.get("/internships", response_model=Page[AdminPostingOut])
def postings(admin: Admin, db: DB, paging: Paging,
             status: Literal["pending_approval", "open", "rejected", "closed"] = "pending_approval"):
    return admin_service.list_postings(db, paging, status)


@router.post("/internships/{internship_id}/approve", response_model=StatusOut)
def approve_posting(internship_id: int, admin: Admin, db: DB, engine: Engine, today: Today):
    return admin_service.approve_posting(db, engine, admin, internship_id, today)


@router.post("/internships/{internship_id}/reject", response_model=StatusOut)
def reject_posting(internship_id: int, data: RequiredReasonIn, admin: Admin, db: DB):
    return admin_service.reject_posting(db, internship_id, data.reason)


@router.post("/internships/{internship_id}/unpublish", response_model=StatusOut)
def unpublish_posting(internship_id: int, admin: Admin, db: DB, data: ReasonIn | None = None):
    return admin_service.unpublish_posting(db, internship_id, data.reason if data else None)


# ----------------------------------------------------------------------------- users
@router.get("/users", response_model=Page[AdminUserOut])
def users(admin: Admin, db: DB, paging: Paging, role: Literal["student", "recruiter", "admin"] | None = None,
          is_active: bool | None = None, q: str | None = None):
    return admin_service.list_users(db, paging, role, is_active, q)


@router.patch("/users/{user_id}", response_model=UserOut)
def update_user(user_id: int, data: UserPatch, admin: Admin, db: DB):
    return admin_service.set_active(db, admin, user_id, data.is_active)


# ----------------------------------------------------------------------------- skills
@router.get("/skills", response_model=Page[AdminSkillOut])
def skills(admin: Admin, db: DB, paging: Paging, q: str | None = None, is_active: bool | None = None):
    return skill_service.admin_list(db, paging, q, is_active)


@router.post("/skills", status_code=201, response_model=AdminSkillOut)
def create_skill(data: SkillCreate, admin: Admin, db: DB, engine: Engine):
    return skill_service.create(db, engine, data)


@router.patch("/skills/{skill_id}", response_model=AdminSkillOut)
def update_skill(skill_id: int, data: SkillPatch, admin: Admin, db: DB, engine: Engine):
    return skill_service.patch(db, engine, skill_id, data)


@router.post("/skills/{skill_id}/aliases", status_code=201, response_model=AliasOut)
def add_alias(skill_id: int, data: AliasIn, admin: Admin, db: DB, engine: Engine):
    return skill_service.add_alias(db, engine, skill_id, data.alias)


@router.delete("/skills/{skill_id}/aliases/{alias_id}", status_code=204)
def delete_alias(skill_id: int, alias_id: int, admin: Admin, db: DB, engine: Engine) -> None:
    skill_service.delete_alias(db, engine, skill_id, alias_id)


@router.post("/skills/{skill_id}/merge", response_model=AdminSkillOut)
def merge_skill(skill_id: int, data: MergeIn, admin: Admin, db: DB, engine: Engine):
    return skill_service.merge(db, engine, skill_id, data.into_skill_id)


# ----------------------------------------------------------------------------- analytics
@router.get("/analytics")
def analytics(admin: Admin, db: DB, today: Today) -> dict:
    return analytics_service.analytics(db, today)


@router.get("/performance", response_model=PerformanceOut)
def performance(admin: Admin, request: Request):
    """Response times per endpoint since this server process started."""
    return request.app.state.latency.report()
