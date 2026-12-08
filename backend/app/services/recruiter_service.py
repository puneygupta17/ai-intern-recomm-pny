"""The recruiter's own profile (FR-R-02, FR-R-03). The company NAME can only be changed by an admin."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.models import User
from app.schemas.common import user_out
from app.schemas.recruiter import RecruiterPatch
from app.services import presenters


def recruiter_out(user: User) -> dict:
    r = user.recruiter_profile
    return {"user": user_out(user), "company": presenters.company_out(r.company), "job_title": r.job_title,
            "approval_status": r.approval_status, "rejection_reason": r.rejection_reason}


def update(db: Session, user: User, data: RecruiterPatch) -> dict:
    r = user.recruiter_profile
    changes = data.model_dump(exclude_unset=True)
    if "job_title" in changes:
        r.job_title = data.job_title.strip() if data.job_title else None
    if data.company is not None:
        # Shared by every recruiter of the company; changes appear on all its postings (FR-R-03).
        company_changes = data.company.model_dump(exclude_unset=True)
        if "website" in company_changes:
            r.company.website = str(data.company.website) if data.company.website else None
        if "description" in company_changes:
            r.company.description = data.company.description
    db.flush()
    return recruiter_out(user)
