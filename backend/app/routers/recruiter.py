"""Recruiter endpoints. /recruiters/me works for any recruiter (so a pending one can see their status);
everything under /recruiter/ needs an APPROVED recruiter (★ in design §6.4, FR-R-02)."""

from typing import Literal

from fastapi import APIRouter
from fastapi.responses import FileResponse

from app.core.deps import DB, ApprovedRecruiter, Engine, Recruiter, Store, Today
from app.schemas.application import ApplicantDetail, ApplicantOut, StatusIn
from app.schemas.common import Page, Paging
from app.schemas.internship import InternshipCreate, InternshipPatch
from app.schemas.recruiter import (RecruiterOut, RecruiterPatch, RecruiterPostingDetail, RecruiterPostingSummary,
                                   StatusOut)
from app.services import application_service, internship_service, recruiter_service

router = APIRouter(tags=["recruiter"])

PostingStatus = Literal["pending_approval", "open", "rejected", "closed"]
AppStatus = Literal["applied", "under_review", "shortlisted", "selected", "rejected", "withdrawn"]


@router.get("/recruiters/me", response_model=RecruiterOut)
def me(user: Recruiter):
    return recruiter_service.recruiter_out(user)


@router.put("/recruiters/me", response_model=RecruiterOut)
def update_me(data: RecruiterPatch, user: Recruiter, db: DB):
    return recruiter_service.update(db, user, data)


# ----------------------------------------------------------------------------- postings
@router.get("/recruiter/internships", response_model=Page[RecruiterPostingSummary])
def my_postings(user: ApprovedRecruiter, db: DB, today: Today, paging: Paging, status: PostingStatus | None = None):
    return internship_service.recruiter_postings(db, user, paging, today, status)


@router.post("/recruiter/internships", status_code=201, response_model=RecruiterPostingDetail)
def create_posting(data: InternshipCreate, user: ApprovedRecruiter, db: DB, today: Today):
    return internship_service.create_posting(db, user, data, today)


@router.get("/recruiter/internships/{internship_id}", response_model=RecruiterPostingDetail)
def get_posting(internship_id: int, user: ApprovedRecruiter, db: DB, today: Today):
    return internship_service.recruiter_detail(internship_service.own_posting(db, user, internship_id), today)


@router.patch("/recruiter/internships/{internship_id}", response_model=RecruiterPostingDetail)
def update_posting(internship_id: int, data: InternshipPatch, user: ApprovedRecruiter, db: DB, engine: Engine,
                   today: Today):
    return internship_service.update_posting(db, engine, user, internship_id, data, today)


@router.post("/recruiter/internships/{internship_id}/close", response_model=StatusOut)
def close_posting(internship_id: int, user: ApprovedRecruiter, db: DB):
    return internship_service.close_posting(db, user, internship_id)


# ----------------------------------------------------------------------------- applicants
@router.get("/recruiter/internships/{internship_id}/applicants", response_model=Page[ApplicantOut])
def applicants(internship_id: int, user: ApprovedRecruiter, db: DB, engine: Engine, paging: Paging,
               status: AppStatus | None = None, sort: Literal["match", "applied_at"] = "match"):
    return application_service.applicants(db, engine, user, internship_id, paging, status, sort)


@router.get("/recruiter/applications/{application_id}", response_model=ApplicantDetail)
def applicant(application_id: int, user: ApprovedRecruiter, db: DB, engine: Engine):
    return application_service.applicant_detail(db, engine, user, application_id)


@router.get("/recruiter/applications/{application_id}/resume", response_class=FileResponse)
def applicant_resume(application_id: int, user: ApprovedRecruiter, db: DB, store: Store):
    path, filename = application_service.applicant_resume(db, user, application_id, store)
    return FileResponse(path, media_type="application/pdf", filename=filename, content_disposition_type="attachment",
                        headers={"X-Content-Type-Options": "nosniff"})


@router.patch("/recruiter/applications/{application_id}/status", response_model=ApplicantOut)
def change_status(application_id: int, data: StatusIn, user: ApprovedRecruiter, db: DB, engine: Engine):
    return application_service.change_status(db, engine, user, application_id, data.status, data.note)
