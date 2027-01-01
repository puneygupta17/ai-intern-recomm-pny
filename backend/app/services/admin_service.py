"""Admin moderation: recruiters (FR-A-02), postings (FR-A-03, FR-A-07) and users (FR-A-04).
The skill dictionary is in skill_service, analytics in analytics_service."""

from __future__ import annotations

from datetime import date, datetime, timezone

from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import Session, joinedload

from app.core.errors import Conflict, NotFound
from app.models import Internship, PasswordResetToken, RecruiterProfile, User
from app.schemas.common import PageParams, user_out
from app.services import presenters, session_service
from app.services.internship_service import load_internships
from app.services.lookups import like_pattern
from app.services.recommendation_service import RecommendationEngine

# Stored when the admin gives no reason. A closed posting WITH a reason means "taken down by an admin": students
# cannot read it (internship_service.readable_by) and an import must not reopen it (design §10.2).
UNPUBLISHED_REASON = "Removed by an administrator."


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _not_in_state(what: str, current: str, expected: str) -> Conflict:
    return Conflict(f"This {what} is '{current}', not '{expected}'.", code="INVALID_TRANSITION",
                    details={"allowed": []})


# ----------------------------------------------------------------------------- recruiters
def recruiter_out(r: RecruiterProfile) -> dict:
    return {"user": user_out(r.user), "company": presenters.company_out(r.company), "job_title": r.job_title,
            "approval_status": r.approval_status, "rejection_reason": r.rejection_reason,
            "created_at": r.created_at}


RECRUITER_LOAD = (joinedload(RecruiterProfile.user), joinedload(RecruiterProfile.company))


def list_recruiters(db: Session, paging: PageParams, status: str) -> dict:
    stmt = select(RecruiterProfile).where(RecruiterProfile.approval_status == status)
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = db.scalars(stmt.options(*RECRUITER_LOAD).order_by(RecruiterProfile.created_at, RecruiterProfile.user_id)
                      .offset(paging.offset).limit(paging.size))
    return paging.wrap([recruiter_out(r) for r in rows], total)


def _pending_recruiter(db: Session, user_id: int) -> RecruiterProfile:
    # Locked, so that of two parallel reviews the second one sees the first one's result
    r = db.scalar(select(RecruiterProfile).options(*RECRUITER_LOAD).where(RecruiterProfile.user_id == user_id)
                  .with_for_update(of=RecruiterProfile, key_share=True))
    if r is None:
        raise NotFound("Recruiter")
    if r.approval_status != "pending":
        raise _not_in_state("recruiter", r.approval_status, "pending")
    return r


def _forget_unverified_company_details(db: Session, rejected: RecruiterProfile) -> None:
    """The website and description of a company come from whoever registered its name first. If the admin rejects
    that person and the company has no approved recruiter, clear them, so a later recruiter does not inherit them."""
    same_company = RecruiterProfile.company_id == rejected.company_id
    first = db.scalar(select(RecruiterProfile.user_id).where(same_company)
                      .order_by(RecruiterProfile.created_at, RecruiterProfile.user_id).limit(1))
    approved = db.scalar(select(RecruiterProfile.user_id)
                         .where(same_company, RecruiterProfile.approval_status == "approved").limit(1))
    if first == rejected.user_id and approved is None:
        rejected.company.website = rejected.company.description = None


def review_recruiter(db: Session, admin: User, user_id: int, approve: bool, reason: str | None) -> dict:
    r = _pending_recruiter(db, user_id)
    r.approval_status = "approved" if approve else "rejected"
    r.rejection_reason = None if approve else (reason.strip() if reason and reason.strip() else None)
    r.reviewed_by, r.reviewed_at = admin.id, _now()
    db.flush()
    if not approve:
        _forget_unverified_company_details(db, r)
        db.flush()
    return recruiter_out(r)


# ----------------------------------------------------------------------------- postings
def list_postings(db: Session, paging: PageParams, status: str) -> dict:
    stmt = select(Internship.id).where(Internship.status == status)
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    ids = list(db.scalars(stmt.order_by(Internship.created_at, Internship.id).offset(paging.offset)
                          .limit(paging.size)))
    items = []
    for i in load_internships(db, ids):
        u = i.posted_by.user
        items.append({**presenters.internship_detail(i), "status": i.status,
                      "posted_by": {"id": u.id, "full_name": u.full_name, "email": u.email}})
    return paging.wrap(items, total)


def _posting(db: Session, internship_id: int) -> Internship:
    """The posting, locked until the transaction ends (parallel moderation happens one after another)."""
    i = db.get(Internship, internship_id, with_for_update={"key_share": True})
    if i is None:
        raise NotFound("Internship")
    return i


def approve_posting(db: Session, engine: RecommendationEngine, admin: User, internship_id: int,
                    today: date) -> dict:
    """pending_approval → open. The posting is embedded now, so the first student request doesn't pay (§4.5)."""
    i = _posting(db, internship_id)
    if i.status != "pending_approval":
        raise _not_in_state("posting", i.status, "pending_approval")
    if i.deadline < today:
        raise Conflict("The deadline of this posting has passed. Reject it, so the recruiter can set a new date.",
                       code="DEADLINE_PASSED")
    i.status, i.rejection_reason, i.approved_by, i.approved_at = "open", None, admin.id, _now()
    db.flush()
    engine.sync_internship(db, i.id)
    return {"status": i.status}


def reject_posting(db: Session, internship_id: int, reason: str) -> dict:
    i = _posting(db, internship_id)
    if i.status != "pending_approval":
        raise _not_in_state("posting", i.status, "pending_approval")
    i.status, i.rejection_reason = "rejected", reason.strip()
    return {"status": i.status}


def unpublish_posting(db: Session, internship_id: int, reason: str | None) -> dict:
    """FR-A-07: open → closed at once. The reason is shown to the recruiter in rejection_reason."""
    i = _posting(db, internship_id)
    if i.status != "open":
        raise _not_in_state("posting", i.status, "open")
    i.status = "closed"
    i.rejection_reason = reason.strip() if reason and reason.strip() else UNPUBLISHED_REASON
    return {"status": i.status}


# ----------------------------------------------------------------------------- users
def list_users(db: Session, paging: PageParams, role: str | None, is_active: bool | None, q: str | None) -> dict:
    stmt = select(User)
    if role is not None:
        stmt = stmt.where(User.role == role)
    if is_active is not None:
        stmt = stmt.where(User.is_active == is_active)
    if q and q.strip():
        pattern = like_pattern(q.strip())
        stmt = stmt.where(or_(User.full_name.ilike(pattern, escape="\\"), User.email.ilike(pattern, escape="\\")))
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = db.scalars(stmt.options(joinedload(User.recruiter_profile)).order_by(User.created_at.desc(), User.id.desc())
                      .offset(paging.offset).limit(paging.size))
    return paging.wrap([{**user_out(u).model_dump(), "created_at": u.created_at} for u in rows], total)


def set_active(db: Session, admin: User, user_id: int, is_active: bool) -> dict:
    """FR-A-04. Existing tokens of a deactivated user fail on the next request (deps.get_current_user).
    Deactivating also ends the user's sessions and reset links for good: reactivating does not bring them back."""
    # Locked first: a login or refresh running now finishes before the time below is taken, so its tokens are older
    user = session_service.lock_user(db, user_id)
    if user is None:
        raise NotFound("User")
    if user.id == admin.id and not is_active:
        raise Conflict("You cannot deactivate your own account.", code="CONFLICT")
    user.is_active = is_active
    if not is_active:
        user.password_changed_at = _now()  # access tokens issued before this moment are refused
        db.execute(update(PasswordResetToken).where(PasswordResetToken.user_id == user.id,
                                                    PasswordResetToken.used_at.is_(None)).values(used_at=_now()))
    db.flush()
    if not is_active:
        session_service.end_all(db, user.id)
    return user_out(user).model_dump()
