"""Internships: the student view (FR-S-09, FR-S-11 to FR-S-13, FR-E-08) and recruiter postings
(FR-R-04 to FR-R-07). Admin moderation is in admin_service.

Visibility rules:
- Search, saved-list eligibility and recommendations use `status = 'open' AND deadline >= today` (design §9.5).
- A student can open the detail page of any PUBLISHED posting (status open or closed), so links from
  "My applications" and "Saved" keep working after a posting closes; eligibility then shows CLOSED/DEADLINE.
  Pending and rejected postings are never visible to students (404).
- A posting an admin unpublished (closed, with a reason) is visible only to students who had applied to it.
- The postings of a deactivated recruiter are hidden from search and recommendations and show CLOSED, until
  the account is reactivated. Import accounts are inactive by design and are not affected.
- SYNTHETIC demo postings (source 'synthetic') are treated as missing everywhere on the student side, unless
  the setting SHOW_SYNTHETIC_POSTINGS is on.
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import TYPE_CHECKING

from sqlalchemy import ColumnElement, Select, and_, delete, func, not_, or_, select, true
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import Conflict, Invalid, NotFound
from app.ingest.sources import IMPORT_SOURCES
from app.models import (Application, Branch, Category, City, Company, Degree, Interaction, Internship,
                        InternshipEligibleYear, InternshipSkill, RecruiterProfile, SavedInternship, User)
from app.schemas.common import PageParams
from app.schemas.internship import InternshipCreate, InternshipPatch, check_posting_rules
from app.services import presenters
from app.services.features import load_internship_features, open_condition
from app.services.lookups import like_pattern, require_row, require_rows, require_skills, two_decimals
from app.services.profile_service import load_profile, lock_student
from recsys.eligibility import Rule, eligibility_failures
from recsys.features import InternshipFeatures, StudentFeatures

if TYPE_CHECKING:  # type hints only; the engine module imports this one
    from app.services.recommendation_service import RecommendationEngine

PUBLISHED = ("open", "closed")
VIEW_INTERVAL = timedelta(hours=1)  # FR-E-08: at most one view per student per internship per hour


# ============================================================================ shared helpers
def real_posting() -> ColumnElement[bool]:
    """Query condition that leaves out synthetic demo postings (always true if the setting allows them)."""
    return true() if get_settings().show_synthetic_postings else Internship.source != "synthetic"


def owner_active() -> ColumnElement[bool]:
    """Query condition that leaves out the postings of a deactivated recruiter (not of the import accounts)."""
    inactive = select(User.id).where(User.is_active.is_(False))
    return or_(Internship.source.in_(IMPORT_SOURCES), Internship.posted_by_id.not_in(inactive))


def suspended_ids(db: Session, ids: list[int]) -> set[int]:
    """Those of `ids` whose recruiter is deactivated."""
    return set(db.scalars(select(Internship.id).where(Internship.id.in_(ids), not_(owner_active()))))


def readable_by(student_id: int) -> ColumnElement[bool]:
    """Query condition for one student: an unpublished posting (closed with a reason) stays readable only for
    those who had applied to it."""
    taken_down = and_(Internship.status == "closed", Internship.rejection_reason.is_not(None))
    applied = select(Application.internship_id).where(Application.student_id == student_id)
    return or_(not_(taken_down), Internship.id.in_(applied))


def visible_condition(today: date) -> ColumnElement[bool]:
    """The postings a student can be offered in search and recommendations: open, not expired, real and from an
    active recruiter."""
    return and_(open_condition(today), real_posting(), owner_active())


def record_interaction(db: Session, student_id: int, internship_id: int, kind: str, source: str) -> None:
    db.add(Interaction(student_id=student_id, internship_id=internship_id, type=kind, source=source))


def student_failures(s: StudentFeatures, i: InternshipFeatures, today: date) -> list[Rule]:
    """Eligibility as the student sees it on search and detail pages. A dismissal only hides an internship
    from recommendations (FR-S-13); it is not a reason to block applying (design §10.2, Phase 5)."""
    return [r for r in eligibility_failures(s, i, today) if r != Rule.DISMISSED]


def load_internships(db: Session, ids: list[int]) -> list[Internship]:
    """ORM rows for summaries/details, eager-loaded, in the order of `ids`."""
    if not ids:
        return []
    rows = {i.id: i for i in db.scalars(select(Internship).options(*presenters.INTERNSHIP_LOAD)
                                        .where(Internship.id.in_(ids)))}
    return [rows[i] for i in ids if i in rows]


def saved_ids(db: Session, student_id: int, ids: list[int] | None = None) -> set[int]:
    q = select(SavedInternship.internship_id).where(SavedInternship.student_id == student_id)
    if ids is not None:
        q = q.where(SavedInternship.internship_id.in_(ids))
    return set(db.scalars(q))


def listings(db: Session, s: StudentFeatures, ids: list[int], today: date) -> list[dict]:
    """StudentListing dicts (summary + eligibility + saved + applied) for `ids`, in order."""
    feats = {f.internship_id: f for f in load_internship_features(db, ids=ids)}
    saved = saved_ids(db, s.student_id, ids)
    suspended = suspended_ids(db, ids)
    out = []
    for i in load_internships(db, ids):
        failures = student_failures(s, feats[i.id], today) if i.id in feats else [Rule.CLOSED]
        if i.id in suspended and Rule.CLOSED not in failures:
            failures = [Rule.CLOSED, *failures]
        out.append({**presenters.internship_summary(i), "eligibility": presenters.eligibility(failures),
                    "saved": i.id in saved, "applied": i.id in s.applied_ids})
    return out


def published_internship(db: Session, internship_id: int, student_id: int | None = None) -> Internship:
    """The posting, or 404. With a student_id, an unpublished posting is also 404 unless they had applied."""
    stmt = (select(Internship).options(*presenters.INTERNSHIP_LOAD)
            .where(Internship.id == internship_id, Internship.status.in_(PUBLISHED), real_posting()))
    if student_id is not None:
        stmt = stmt.where(readable_by(student_id))
    i = db.scalar(stmt)
    if i is None:
        raise NotFound("Internship")
    return i


# ============================================================================ student view
def search_query(today: date, q: str | None, category_id: int | None, city_id: int | None, work_mode: str | None,
                 min_stipend: int | None, max_duration: int | None, skill_id: int | None, sort: str) -> Select:
    stmt = (select(Internship.id)
            .join(RecruiterProfile, RecruiterProfile.user_id == Internship.posted_by_id)
            .join(Company, Company.id == RecruiterProfile.company_id)
            .where(visible_condition(today)))
    if q and q.strip():
        pattern = like_pattern(q.strip())
        stmt = stmt.where(or_(Internship.title.ilike(pattern, escape="\\"),
                              Internship.description.ilike(pattern, escape="\\"),
                              Company.name.ilike(pattern, escape="\\")))
    if category_id is not None:
        stmt = stmt.where(Internship.category_id == category_id)
    if city_id is not None:
        stmt = stmt.where(Internship.city_id == city_id)
    if work_mode is not None:
        stmt = stmt.where(Internship.work_mode == work_mode)
    if min_stipend is not None:
        # Imported postings do not state a stipend or duration (the columns hold placeholders): unknown values
        # are kept in the results, not treated as failing the filter.
        stmt = stmt.where(or_(Internship.stipend_monthly >= min_stipend, Internship.source.in_(IMPORT_SOURCES)))
    if max_duration is not None:
        stmt = stmt.where(or_(Internship.duration_months <= max_duration, Internship.source.in_(IMPORT_SOURCES)))
    if skill_id is not None:
        stmt = stmt.where(Internship.id.in_(select(InternshipSkill.internship_id)
                                            .where(InternshipSkill.skill_id == skill_id)))
    order = {
        "newest": (Internship.approved_at.desc().nulls_last(), Internship.id.desc()),
        "deadline": (Internship.deadline.asc(), Internship.id.asc()),
        "stipend": (Internship.stipend_monthly.desc(), Internship.id.asc()),
    }[sort]
    return stmt.order_by(*order)


def search(db: Session, engine: RecommendationEngine, user: User, paging: PageParams, today: date,
           eligible_only: bool = False, **filters) -> dict:
    """FR-S-11. Ineligible internships are included and labelled unless eligible_only (OI-1)."""
    s = engine.student(db, load_profile(db, user))
    stmt = search_query(today, **filters)
    if eligible_only:
        # Eligibility needs the recommender's rules, so filter in Python, then paginate.
        all_ids = list(db.scalars(stmt))
        feats = {f.internship_id: f for f in load_internship_features(db, ids=all_ids)}
        all_ids = [i for i in all_ids if i in feats and not student_failures(s, feats[i], today)]
        total, page_ids = len(all_ids), all_ids[paging.offset:paging.offset + paging.size]
    else:
        total = db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery()))
        page_ids = list(db.scalars(stmt.offset(paging.offset).limit(paging.size)))
    return paging.wrap(listings(db, s, page_ids, today), total)


def detail(db: Session, engine: RecommendationEngine, user: User, internship_id: int, source: str,
           today: date) -> dict:
    """Detail with eligibility, saved/applied state and (when eligible) the same explanation the
    recommendation list would give. Records a view, at most one per hour (FR-E-08)."""
    i = published_internship(db, internship_id, user.id)
    profile = load_profile(db, user)
    s = engine.student(db, profile)
    feat = load_internship_features(db, ids=[i.id])[0]
    failures = student_failures(s, feat, today)
    if suspended_ids(db, [i.id]) and Rule.CLOSED not in failures:
        failures = [Rule.CLOSED, *failures]
    application_id = db.scalar(select(Application.id).where(Application.student_id == user.id,
                                                            Application.internship_id == i.id))
    explanation = None
    if not failures:
        item, _ = engine.explain_one(db, s, feat, today)
        if item is not None and item.explanation is not None:
            explanation = engine.explanation_out(db, item.explanation)

    lock_student(db, user.id)
    recent_view = db.scalar(select(Interaction.id).where(
        Interaction.student_id == user.id, Interaction.internship_id == i.id, Interaction.type == "view",
        Interaction.created_at > func.now() - VIEW_INTERVAL).limit(1))
    if recent_view is None:
        record_interaction(db, user.id, i.id, "view", source)

    return {**presenters.internship_detail(i), "eligibility": presenters.eligibility(failures),
            "saved": bool(saved_ids(db, user.id, [i.id])), "applied": application_id is not None,
            "application_id": application_id, "explanation": explanation}


def skill_gap(db: Session, user: User, internship_id: int) -> dict:
    """FR-S-09: exact set differences between the internship's skills and the student's skills."""
    i = published_internship(db, internship_id, user.id)
    have = {s.skill_id for s in load_profile(db, user).skills}
    req = [x.skill for x in i.skills if x.importance == "required"]
    pref = [x.skill for x in i.skills if x.importance == "preferred"]
    return {
        "matched_required": presenters.skills_sorted(s for s in req if s.id in have),
        "missing_required": presenters.skills_sorted(s for s in req if s.id not in have),
        "matched_preferred": presenters.skills_sorted(s for s in pref if s.id in have),
        "missing_preferred": presenters.skills_sorted(s for s in pref if s.id not in have),
    }


def save(db: Session, user: User, internship_id: int, source: str) -> None:
    """Idempotent (FR-S-12): saving twice leaves one row, and only the first save is an interaction."""
    lock_student(db, user.id)
    published_internship(db, internship_id, user.id)
    if db.get(SavedInternship, (user.id, internship_id)) is None:
        db.add(SavedInternship(student_id=user.id, internship_id=internship_id))
        record_interaction(db, user.id, internship_id, "save", source)


def unsave(db: Session, user: User, internship_id: int) -> None:
    lock_student(db, user.id)
    published_internship(db, internship_id)
    row = db.get(SavedInternship, (user.id, internship_id))
    if row is not None:
        db.delete(row)


def saved_list(db: Session, engine: RecommendationEngine, user: User, paging: PageParams, today: date) -> dict:
    """Saved internships, newest first, including ones that have since closed (labelled CLOSED/DEADLINE)."""
    s = engine.student(db, load_profile(db, user))
    stmt = (select(SavedInternship.internship_id)
            .join(Internship, Internship.id == SavedInternship.internship_id)
            .where(SavedInternship.student_id == user.id, Internship.status.in_(PUBLISHED), real_posting(),
                   readable_by(user.id)))
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    ids = list(db.scalars(stmt.order_by(SavedInternship.saved_at.desc(), SavedInternship.internship_id.desc())
                          .offset(paging.offset).limit(paging.size)))
    return paging.wrap(listings(db, s, ids, today), total)


def dismiss(db: Session, user: User, internship_id: int, source: str) -> None:
    """FR-S-13. One dismiss interaction per internship; repeating it changes nothing. The optional reason
    in the request is not stored in v1: the schema has no column for it (design §10.2, Phase 5)."""
    lock_student(db, user.id)
    published_internship(db, internship_id, user.id)
    exists = db.scalar(select(Interaction.id).where(
        Interaction.student_id == user.id, Interaction.internship_id == internship_id,
        Interaction.type == "dismiss").limit(1))
    if exists is None:
        record_interaction(db, user.id, internship_id, "dismiss", source)


def undo_dismiss(db: Session, user: User, internship_id: int) -> None:
    """Puts a dismissed internship back into recommendations. Idempotent."""
    lock_student(db, user.id)
    published_internship(db, internship_id)
    db.execute(delete(Interaction).where(Interaction.student_id == user.id,
                                         Interaction.internship_id == internship_id, Interaction.type == "dismiss"))


# ============================================================================ recruiter postings
def own_posting(db: Session, user: User, internship_id: int) -> Internship:
    """Someone else's posting is reported as missing (404), never as forbidden (NFR-06, D13)."""
    i = db.scalar(select(Internship).options(*presenters.INTERNSHIP_LOAD)
                  .where(Internship.id == internship_id, Internship.posted_by_id == user.id))
    if i is None:
        raise NotFound("Internship")
    return i


def _lock_own_posting(db: Session, user: User, internship_id: int) -> Internship:
    """own_posting for a change: locks the row first, so parallel changes to it happen one after another."""
    db.execute(select(Internship.id).where(Internship.id == internship_id, Internship.posted_by_id == user.id)
               .with_for_update(key_share=True))
    return own_posting(db, user, internship_id)


def is_expired(i: Internship, today: date) -> bool:
    return i.status == "open" and i.deadline < today


def recruiter_detail(i: Internship, today: date) -> dict:
    return {**presenters.internship_detail(i), "status": i.status, "expired": is_expired(i, today),
            "rejection_reason": i.rejection_reason}


def _apply_fields(db: Session, i: Internship, values: dict, today: date, deadline_changed: bool) -> None:
    """Validate the merged values against the reference tables and posting rules, then write them."""
    try:
        check_posting_rules(values["work_mode"], values["city_id"], values["start_date"], values["deadline"],
                            values["required_skill_ids"], values["preferred_skill_ids"], values["eligible_years"])
    except ValueError as exc:
        raise Invalid("Some fields are invalid.", details=[{"field": "", "message": str(exc)}]) from None
    if deadline_changed and values["deadline"] < today:
        raise Invalid("Some fields are invalid.",
                      details=[{"field": "deadline", "message": "deadline cannot be in the past"}])
    require_row(db, Category, values["category_id"], "category_id")
    require_row(db, City, values["city_id"], "city_id")  # the cities table holds Indian cities only
    linked = {s.skill_id for s in i.skills}
    require_skills(db, values["required_skill_ids"], "required_skill_ids", already_linked=linked)
    require_skills(db, values["preferred_skill_ids"], "preferred_skill_ids", already_linked=linked)

    for name in ("title", "description", "category_id", "work_mode", "city_id", "stipend_monthly",
                 "duration_months", "openings", "start_date", "deadline"):
        setattr(i, name, values[name].strip() if isinstance(values[name], str) else values[name])
    i.min_cgpa = two_decimals(values["min_cgpa"])

    # Skills: update in place so unchanged rows keep their primary key (internship_id, skill_id)
    wanted = {sid: "required" for sid in values["required_skill_ids"]}
    wanted.update({sid: "preferred" for sid in values["preferred_skill_ids"]})
    for row in list(i.skills):
        if row.skill_id not in wanted:
            i.skills.remove(row)
        else:
            row.importance = wanted.pop(row.skill_id)
    for sid, importance in wanted.items():
        i.skills.append(InternshipSkill(skill_id=sid, importance=importance))

    i.eligible_degrees = require_rows(db, Degree, values["eligible_degree_ids"], "eligible_degree_ids")
    i.eligible_branches = require_rows(db, Branch, values["eligible_branch_ids"], "eligible_branch_ids")
    years = set(values["eligible_years"])
    for row in list(i.eligible_year_rows):
        if row.year not in years:
            i.eligible_year_rows.remove(row)
        else:
            years.discard(row.year)
    for y in sorted(years):
        i.eligible_year_rows.append(InternshipEligibleYear(year=y))


def _reload(db: Session, i: Internship) -> Internship:
    db.flush()
    db.expire_all()
    return db.scalar(select(Internship).options(*presenters.INTERNSHIP_LOAD).where(Internship.id == i.id))


def create_posting(db: Session, user: User, data: InternshipCreate, today: date) -> dict:
    """FR-R-04. A new posting waits for admin approval (status pending_approval)."""
    i = Internship(posted_by_id=user.id, status="pending_approval")
    db.add(i)
    _apply_fields(db, i, data.model_dump(), today, deadline_changed=True)
    return recruiter_detail(_reload(db, i), today)


def _current_values(i: Internship) -> dict:
    return {
        "title": i.title, "description": i.description, "category_id": i.category_id, "work_mode": i.work_mode,
        "city_id": i.city_id, "stipend_monthly": i.stipend_monthly, "duration_months": i.duration_months,
        "openings": i.openings, "start_date": i.start_date, "deadline": i.deadline,
        "min_cgpa": float(i.min_cgpa) if i.min_cgpa is not None else None,
        "required_skill_ids": i.skill_ids("required"), "preferred_skill_ids": i.skill_ids("preferred"),
        "eligible_degree_ids": [d.id for d in i.eligible_degrees],
        "eligible_branch_ids": [b.id for b in i.eligible_branches], "eligible_years": i.eligible_years,
    }


NOT_NULL = ("title", "description", "category_id", "work_mode", "stipend_monthly", "duration_months", "openings",
            "start_date", "deadline", "required_skill_ids", "preferred_skill_ids", "eligible_degree_ids",
            "eligible_branch_ids", "eligible_years")


def update_posting(db: Session, engine: RecommendationEngine, user: User, internship_id: int,
                   data: InternshipPatch, today: date) -> dict:
    """FR-R-05. A rejected posting is resubmitted (→ pending_approval); an open one stays open (OI-3)."""
    i = _lock_own_posting(db, user, internship_id)
    if i.status == "closed":
        raise Conflict("A closed posting cannot be edited.", code="INVALID_TRANSITION", details={"allowed": []})
    changes = data.model_dump(exclude_unset=True)
    nulls = [k for k in NOT_NULL if k in changes and changes[k] is None]
    if nulls:
        raise Invalid("Some fields are invalid.", details=[{"field": k, "message": "cannot be null"} for k in nulls])
    values = {**_current_values(i), **changes}
    _apply_fields(db, i, values, today, deadline_changed="deadline" in changes)
    if i.status == "rejected":
        i.status, i.rejection_reason = "pending_approval", None
    i = _reload(db, i)
    if i.status == "open":
        engine.sync_internship(db, i.id)  # edits go live at once, so re-embed now (design §4.5)
    return recruiter_detail(i, today)


def close_posting(db: Session, user: User, internship_id: int) -> dict:
    """FR-R-06. Applications keep their status and can still be updated (BR-09)."""
    i = _lock_own_posting(db, user, internship_id)
    if i.status != "open":
        raise Conflict("Only an open posting can be closed.", code="INVALID_TRANSITION",
                       details={"allowed": []})
    i.status = "closed"
    return {"status": i.status}


def recruiter_postings(db: Session, user: User, paging: PageParams, today: date, status: str | None) -> dict:
    """FR-R-07: own postings, newest first, with applicant counts per status."""
    stmt = select(Internship.id).where(Internship.posted_by_id == user.id)
    if status is not None:
        stmt = stmt.where(Internship.status == status)
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    ids = list(db.scalars(stmt.order_by(Internship.created_at.desc(), Internship.id.desc())
                          .offset(paging.offset).limit(paging.size)))
    counts: dict[int, dict[str, int]] = {i: {} for i in ids}
    if ids:
        for iid, st, n in db.execute(select(Application.internship_id, Application.status, func.count())
                                     .where(Application.internship_id.in_(ids))
                                     .group_by(Application.internship_id, Application.status)):
            counts[iid][st] = n
    items = [{**presenters.internship_summary(i), "status": i.status, "expired": is_expired(i, today),
              "rejection_reason": i.rejection_reason,
              "applicant_counts": {"total": sum(counts[i.id].values()), "by_status": counts[i.id]}}
             for i in load_internships(db, ids)]
    return paging.wrap(items, total)
