"""/students/me/...: profile, resume, account deletion, recommendations, skill gap, saved, applications."""

from typing import Literal

from fastapi import APIRouter, File, Query, UploadFile
from fastapi.responses import FileResponse

from app.core.config import get_settings
from app.core.deps import DB, Engine, Store, Student, Today
from app.core.errors import NotFound
from app.schemas.application import ApplicationOut
from app.schemas.auth import PasswordIn
from app.schemas.common import Page, Paging
from app.schemas.internship import AggregateSkillGap, RecommendationsOut, StudentListing
from app.schemas.student import (ConfirmSkillsIn, PreferencesIn, ProfileIn, ProfileOut, ResumeOut, ResumeUploadOut,
                                 SkillsIn)
from app.services import (account_service, application_service, internship_service, presenters, profile_service,
                          recommendation_service, resume_service)

router = APIRouter(prefix="/students/me", tags=["student"])

AppStatus = Literal["applied", "under_review", "shortlisted", "selected", "rejected", "withdrawn"]


# ----------------------------------------------------------------------------- profile
@router.get("/profile", response_model=ProfileOut)
def get_profile(user: Student, db: DB):
    return profile_service.get_profile(db, user)


@router.put("/profile", response_model=ProfileOut)
def put_profile(data: ProfileIn, user: Student, db: DB):
    return profile_service.update_education(db, user, data)


@router.put("/skills", response_model=ProfileOut)
def put_skills(data: SkillsIn, user: Student, db: DB):
    return profile_service.replace_skills(db, user, data)


@router.put("/preferences", response_model=ProfileOut)
def put_preferences(data: PreferencesIn, user: Student, db: DB):
    return profile_service.update_preferences(db, user, data)


# ----------------------------------------------------------------------------- resume
@router.post("/resume", status_code=201, response_model=ResumeUploadOut)
def upload_resume(user: Student, db: DB, engine: Engine, store: Store, file: UploadFile = File(...)):
    max_bytes = get_settings().max_upload_mb * 1024 * 1024
    return resume_service.upload(db, user, store, engine.matcher, file.filename, file.content_type, file.file,
                                 max_bytes)


@router.get("/resume", response_model=ResumeOut)
def get_resume(user: Student, db: DB):
    return presenters.resume_out(resume_service.get(db, user))


@router.get("/resume/file", response_class=FileResponse)
def get_resume_file(user: Student, db: DB, store: Store):
    resume = resume_service.get(db, user)
    if not store.exists(resume.stored_filename):
        raise NotFound("Resume")
    return FileResponse(store.path(resume.stored_filename), media_type="application/pdf",
                        filename=resume.original_filename, content_disposition_type="attachment",
                        headers={"X-Content-Type-Options": "nosniff"})


@router.post("/resume/confirm", response_model=ProfileOut)
def confirm_resume_skills(data: ConfirmSkillsIn, user: Student, db: DB):
    return resume_service.confirm(db, user, data.skill_ids)


@router.delete("/resume", status_code=204)
def delete_resume(user: Student, db: DB, store: Store) -> None:
    resume_service.delete(db, user, store)


@router.post("/delete-account", status_code=204)
def delete_account(data: PasswordIn, user: Student, db: DB, store: Store) -> None:
    account_service.delete_student_account(db, user, data.password, store)


# ----------------------------------------------------------------------------- recommendations
@router.get("/recommendations", response_model=RecommendationsOut)
def recommendations(user: Student, db: DB, engine: Engine, today: Today, n: int | None = Query(None, ge=1, le=50)):
    profile = profile_service.load_profile(db, user)
    return recommendation_service.recommendations_out(db, engine, profile, today, n)


@router.get("/skill-gap", response_model=AggregateSkillGap)
def skill_gap(user: Student, db: DB, engine: Engine, today: Today, n: int = Query(10, ge=1, le=50)):
    profile = profile_service.load_profile(db, user)
    return recommendation_service.aggregate_skill_gap(db, engine, profile, today, n)


# ----------------------------------------------------------------------------- saved and applications
@router.get("/saved", response_model=Page[StudentListing])
def saved(user: Student, db: DB, engine: Engine, today: Today, paging: Paging):
    return internship_service.saved_list(db, engine, user, paging, today)


@router.get("/applications", response_model=Page[ApplicationOut])
def applications(user: Student, db: DB, paging: Paging, status: AppStatus | None = None):
    return application_service.my_applications(db, user, paging, status)
