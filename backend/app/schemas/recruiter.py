from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field, HttpUrl

from .common import OptionalBlock, OptionalLine, UserOut
from .internship import InternshipDetail, InternshipSummary


class CompanyOut(BaseModel):
    id: int
    name: str
    website: str | None
    description: str | None


class RecruiterOut(BaseModel):
    user: UserOut
    company: CompanyOut
    job_title: str | None
    approval_status: str
    rejection_reason: str | None


class CompanyPatch(BaseModel):
    website: HttpUrl | None = None
    description: OptionalBlock = Field(default=None, max_length=2000)


class RecruiterPatch(BaseModel):
    job_title: OptionalLine = Field(default=None, max_length=100)
    company: CompanyPatch | None = None


class ApplicantCounts(BaseModel):
    total: int
    by_status: dict[str, int]


class RecruiterPostingSummary(InternshipSummary):
    status: str
    expired: bool
    rejection_reason: str | None
    applicant_counts: ApplicantCounts


class RecruiterPostingDetail(InternshipDetail):
    status: str
    expired: bool
    rejection_reason: str | None


class StatusOut(BaseModel):
    status: str


class AdminRecruiterOut(BaseModel):
    user: UserOut
    company: CompanyOut
    job_title: str | None
    approval_status: str
    rejection_reason: str | None
    created_at: datetime
