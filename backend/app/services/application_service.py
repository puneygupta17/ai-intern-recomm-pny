"""Applications: apply, list, withdraw (FR-S-14, FR-S-15) and the recruiter side: ranked applicants,
applicant detail, resume download, status changes (FR-R-08 to FR-R-10). Sequence §4.4, state machine §9.4."""

from __future__ import annotations

from datetime import date

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload, selectinload

from app.core.errors import Conflict, Forbidden, NotFound
from app.models import (Application, ApplicationStatusHistory, Internship, Resume, StudentProfile, StudentSkill,
                        User)
from app.schemas.common import PageParams
from app.services import presenters, resume_service
from app.services.features import load_internship_features
from app.services.internship_service import own_posting, published_internship, record_interaction, suspended_ids
from app.services.profile_service import load_profile, lock_student
from app.services.recommendation_service import RecommendationEngine
from recsys.eligibility import Rule, eligibility_failures

# (from, to) → the role allowed to make that change (design §9.4, BR-05). Anything else is INVALID_TRANSITION.
TRANSITIONS: dict[tuple[str, str], str] = {
    ("applied", "under_review"): "recruiter",
    ("applied", "rejected"): "recruiter",
    ("applied", "withdrawn"): "student",
    ("under_review", "shortlisted"): "recruiter",
    ("under_review", "rejected"): "recruiter",
    ("under_review", "withdrawn"): "student",  # OI-4: withdrawal only before shortlisting
    ("shortlisted", "selected"): "recruiter",
    ("shortlisted", "rejected"): "recruiter",
}

PROFILE_RULES = {Rule.DEGREE, Rule.BRANCH, Rule.YEAR, Rule.CGPA}  # BR-02 eligibility checked on apply

APPLICATION_LOAD = (
    selectinload(Application.history),
    joinedload(Application.internship).options(*presenters.INTERNSHIP_LOAD),
)


def allowed_targets(status: str, role: str) -> list[str]:
    return sorted(to for (frm, to), who in TRANSITIONS.items() if frm == status and who == role)


def transition(db: Session, app: Application, new_status: str, role: str, by_user_id: int,
               note: str | None = None) -> None:
    if TRANSITIONS.get((app.status, new_status)) != role:
        raise Conflict(f"An application cannot move from '{app.status}' to '{new_status}'.",
                       code="INVALID_TRANSITION", details={"allowed": allowed_targets(app.status, role)})
    db.add(ApplicationStatusHistory(application_id=app.id, from_status=app.status, to_status=new_status,
                                    changed_by=by_user_id, note=note))
    app.status = new_status


def _load(db: Session, application_id: int) -> Application:
    db.flush()
    db.expire_all()
    return db.scalar(select(Application).options(*APPLICATION_LOAD).where(Application.id == application_id))


# ============================================================================ student
def apply(db: Session, engine: RecommendationEngine, user: User, internship_id: int, cover_note: str | None,
          source: str, today: date) -> dict:
    lock_student(db, user.id)
    i = published_internship(db, internship_id, user.id)
    if i.is_imported:
        raise Conflict("This internship is listed from another site. Apply on the company's page.",
                       code="EXTERNAL_POSTING")
    if i.status != "open" or i.deadline < today or suspended_ids(db, [i.id]):
        raise Conflict("This internship is no longer accepting applications.", code="INTERNSHIP_CLOSED")
    if db.scalar(select(Application.id).where(Application.student_id == user.id,
                                              Application.internship_id == i.id)) is not None:
        raise Conflict("You have already applied to this internship.", code="ALREADY_APPLIED")
    s = engine.student(db, load_profile(db, user))
    failures = [r for r in eligibility_failures(s, load_internship_features(db, ids=[i.id])[0], today)
                if r in PROFILE_RULES]
    if failures:
        raise Forbidden("You are not eligible for this internship.", code="NOT_ELIGIBLE",
                        details=presenters.eligibility(failures)["reasons"])

    app = Application(student_id=user.id, internship_id=i.id, status="applied",
                      cover_note=cover_note.strip() if cover_note and cover_note.strip() else None)
    try:
        # A savepoint, so that a duplicate from a simultaneous request (the unique constraint is the
        # final guard, BR-01) can be reported cleanly without spoiling the rest of the transaction.
        with db.begin_nested():
            db.add(app)
            db.flush()
    except IntegrityError:
        raise Conflict("You have already applied to this internship.", code="ALREADY_APPLIED") from None
    db.add(ApplicationStatusHistory(application_id=app.id, from_status=None, to_status="applied",
                                    changed_by=user.id))
    record_interaction(db, user.id, i.id, "apply", source)
    return presenters.application_out(_load(db, app.id))


def my_applications(db: Session, user: User, paging: PageParams, status: str | None) -> dict:
    stmt = select(Application.id).where(Application.student_id == user.id)
    if status is not None:
        stmt = stmt.where(Application.status == status)
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    ids = list(db.scalars(stmt.order_by(Application.applied_at.desc(), Application.id.desc())
                          .offset(paging.offset).limit(paging.size)))
    rows = {a.id: a for a in db.scalars(select(Application).options(*APPLICATION_LOAD)
                                        .where(Application.id.in_(ids)))} if ids else {}
    return paging.wrap([presenters.application_out(rows[i]) for i in ids], total)


def withdraw(db: Session, user: User, application_id: int) -> dict:
    lock_student(db, user.id)
    # The row lock makes a parallel status change wait, and then see the new status (same in change_status)
    app = db.scalar(select(Application).where(Application.id == application_id, Application.student_id == user.id)
                    .with_for_update(key_share=True))
    if app is None:
        raise NotFound("Application")
    transition(db, app, "withdrawn", "student", user.id)
    return presenters.application_out(_load(db, app.id))


# ============================================================================ recruiter
def _applicant_student(p: StudentProfile) -> dict:
    # Name and email are shown for contact only; they are never passed to the scoring code (NFR-11).
    return {"id": p.user_id, "full_name": p.user.full_name, "email": p.user.email, "institution": p.institution,
            "degree": presenters.ref(p.degree), "branch": presenters.ref(p.branch), "year_of_study": p.year_of_study,
            "cgpa": float(p.cgpa) if p.cgpa is not None else None}


def _match_out(engine: RecommendationEngine, db: Session, m: dict) -> dict:
    rows = engine.skill_rows(db, m["matched_ids"] | m["missing_ids"])
    return {"score": m["score"], "score_percent": m["score_percent"], "components": m["components"],
            "contributions": m["contributions"],
            "matched_skills": presenters.skills_sorted(rows[i] for i in m["matched_ids"] if i in rows),
            "missing_skills": presenters.skills_sorted(rows[i] for i in m["missing_ids"] if i in rows)}


def _applicant_out(engine: RecommendationEngine, db: Session, app: Application, match: dict) -> dict:
    return {"application_id": app.id, "status": app.status, "applied_at": app.applied_at,
            "student": _applicant_student(app.student), "match": _match_out(engine, db, match)}


APPLICANT_LOAD = (
    joinedload(Application.student).options(
        joinedload(StudentProfile.user), joinedload(StudentProfile.degree), joinedload(StudentProfile.branch),
        selectinload(StudentProfile.skills).joinedload(StudentSkill.skill)),
    selectinload(Application.history),
)


def _matches(db: Session, engine: RecommendationEngine, internship_id: int, apps: list[Application]) -> dict:
    feat = load_internship_features(db, ids=[internship_id])[0]
    return engine.applicant_matches(db, feat, [a.student for a in apps])


def applicants(db: Session, engine: RecommendationEngine, user: User, internship_id: int, paging: PageParams,
               status: str | None, sort: str) -> dict:
    """FR-R-08: every applicant is scored, then the page is cut from the sorted list."""
    own_posting(db, user, internship_id)
    stmt = select(Application).options(*APPLICANT_LOAD).where(Application.internship_id == internship_id)
    if status is not None:
        stmt = stmt.where(Application.status == status)
    apps = list(db.scalars(stmt))
    matches = _matches(db, engine, internship_id, apps)
    if sort == "match":
        apps.sort(key=lambda a: (-matches[a.student_id]["score"], a.applied_at, a.id))
    else:
        apps.sort(key=lambda a: (a.applied_at, a.id))
    page = apps[paging.offset:paging.offset + paging.size]
    return paging.wrap([_applicant_out(engine, db, a, matches[a.student_id]) for a in page], len(apps))


def own_application(db: Session, user: User, application_id: int) -> Application:
    """BR-04: only applications to the recruiter's own postings; anything else is 404."""
    app = db.scalar(select(Application).options(*APPLICANT_LOAD)
                    .join(Internship, Internship.id == Application.internship_id)
                    .where(Application.id == application_id, Internship.posted_by_id == user.id))
    if app is None:
        raise NotFound("Application")
    return app


def applicant_detail(db: Session, engine: RecommendationEngine, user: User, application_id: int) -> dict:
    app = own_application(db, user, application_id)
    match = _matches(db, engine, app.internship_id, [app])[app.student_id]
    return {**_applicant_out(engine, db, app, match), "cover_note": app.cover_note,
            "skills": presenters.skills_sorted(s.skill for s in app.student.skills),
            "history": presenters.history_out(app)}


def applicant_resume(db: Session, user: User, application_id: int) -> tuple[bytes, str]:
    app = own_application(db, user, application_id)
    resume = db.scalar(select(Resume).where(Resume.student_id == app.student_id))
    if resume is None:
        raise NotFound("Resume")
    return resume_service.file_content(db, resume), resume.original_filename


def change_status(db: Session, engine: RecommendationEngine, user: User, application_id: int, new_status: str,
                  note: str | None) -> dict:
    """FR-R-10. Works on closed postings too (BR-09)."""
    # Lock the row before reading its status; own_application below does the ownership check (404).
    db.execute(select(Application.id).join(Internship, Internship.id == Application.internship_id)
               .where(Application.id == application_id, Internship.posted_by_id == user.id)
               .with_for_update(of=Application, key_share=True))
    app = own_application(db, user, application_id)
    transition(db, app, new_status, "recruiter", user.id, note.strip() if note and note.strip() else None)
    db.flush()
    match = _matches(db, engine, app.internship_id, [app])[app.student_id]
    return _applicant_out(engine, db, app, match)
