"""Maps database rows to the recommender's plain data objects (design §3.2).

This is the only place where the backend decides what student data the recommender sees. StudentFeatures
has no field for name, email or resume text (NFR-11), and nothing here reads them.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date
from typing import Iterable

from sqlalchemy import and_, select
from sqlalchemy.orm import Session

from app.models import (Application, Branch, Category, City, Degree, Interaction, Internship, InternshipEligibleYear,
                        InternshipSkill, RecruiterProfile, Skill, SkillAlias, StudentProfile, StudentSkill,
                        internship_eligible_branches, internship_eligible_degrees, student_interests,
                        student_preferred_cities, SavedInternship)
from recsys.features import InternshipFeatures, StudentFeatures, Vocabulary
from recsys.skills import SkillEntry


def open_condition(today: date):
    """'Open' as every student-facing query sees it: approved AND deadline not passed (design §9.5)."""
    return and_(Internship.status == "open", Internship.deadline >= today)


# ----------------------------------------------------------------------------- reference data
def build_vocabulary(db: Session) -> Vocabulary:
    return Vocabulary(
        skills=dict(db.execute(select(Skill.id, Skill.name)).all()),
        categories=dict(db.execute(select(Category.id, Category.name)).all()),
        degrees=dict(db.execute(select(Degree.id, Degree.name)).all()),
        branches=dict(db.execute(select(Branch.id, Branch.name)).all()),
        cities=dict(db.execute(select(City.id, City.name)).all()),
    )


def skill_entries(db: Session) -> list[SkillEntry]:
    """Active skills with their aliases, for the resume matcher and name resolution."""
    aliases: dict[int, list[str]] = defaultdict(list)
    for skill_id, alias in db.execute(select(SkillAlias.skill_id, SkillAlias.alias).order_by(SkillAlias.id)):
        aliases[skill_id].append(alias)
    rows = db.scalars(select(Skill).where(Skill.is_active).order_by(Skill.id))
    return [SkillEntry(id=s.id, name=s.name, aliases=tuple(aliases[s.id]), skill_type=s.skill_type,
                       case_sensitive=s.case_sensitive) for s in rows]


# ----------------------------------------------------------------------------- students
def activity_events(db: Session, student_id: int | None = None) -> tuple[list[tuple[int, int, str]], set[tuple[int, int]]]:
    """(events, dismissed): the interactions that still count as interest, and the dismissed (student, internship)
    pairs. Nothing counts for a dismissed internship, a save counts only while the internship is still saved, and
    an application does not count once it is withdrawn."""
    log_q = select(Interaction.student_id, Interaction.internship_id, Interaction.type)
    saved_q = select(SavedInternship.student_id, SavedInternship.internship_id)
    withdrawn_q = (select(Application.student_id, Application.internship_id)
                   .where(Application.status == "withdrawn"))
    if student_id is not None:
        withdrawn_q = withdrawn_q.where(Application.student_id == student_id)
        log_q = log_q.where(Interaction.student_id == student_id)
        saved_q = saved_q.where(SavedInternship.student_id == student_id)
    rows = db.execute(log_q).all()
    saved = {(sid, iid) for sid, iid in db.execute(saved_q)}
    dismissed = {(sid, iid) for sid, iid, kind in rows if kind == "dismiss"}
    withdrawn = {(sid, iid) for sid, iid in db.execute(withdrawn_q)}
    events = [(sid, iid, kind) for sid, iid, kind in rows
              if (sid, iid) not in dismissed and kind != "dismiss" and (kind != "save" or (sid, iid) in saved)
              and (kind != "apply" or (sid, iid) not in withdrawn)]
    return events, dismissed


def student_features(db: Session, profile: StudentProfile, interaction_weights: dict[str, float] | None = None,
                     with_activity: bool = True) -> StudentFeatures:
    """with_activity=False skips applications, dismissals and history (used for applicant ranking)."""
    sid = profile.user_id
    skill_ids = frozenset(db.scalars(select(StudentSkill.skill_id).where(StudentSkill.student_id == sid)))
    interests = frozenset(db.scalars(select(student_interests.c.category_id).where(student_interests.c.student_id == sid)))
    cities = frozenset(db.scalars(select(student_preferred_cities.c.city_id)
                                  .where(student_preferred_cities.c.student_id == sid)))
    applied: frozenset[int] = frozenset()
    dismissed: frozenset[int] = frozenset()
    history: dict[int, float] = {}
    if with_activity:
        applied = frozenset(db.scalars(select(Application.internship_id).where(Application.student_id == sid)))
        weights = interaction_weights or {}
        events, dismissed_pairs = activity_events(db, sid)
        dismissed = frozenset(iid for _, iid in dismissed_pairs)
        for _, iid, kind in events:
            if kind in weights:
                history[iid] = max(history.get(iid, 0.0), weights[kind])
    return StudentFeatures(
        student_id=sid,
        degree_id=profile.degree_id,
        branch_id=profile.branch_id,
        year_of_study=profile.year_of_study,
        cgpa=float(profile.cgpa) if profile.cgpa is not None else None,
        skill_ids=skill_ids,
        interest_category_ids=interests,
        preferred_city_ids=cities,
        work_mode=profile.work_mode,
        min_stipend=profile.min_stipend,
        preferred_duration_months=profile.preferred_duration_months,
        applied_ids=applied,
        dismissed_ids=dismissed,
        history=history,
    )


# ----------------------------------------------------------------------------- internships
def load_internship_features(db: Session, where=None, ids: Iterable[int] | None = None) -> list[InternshipFeatures]:
    """Set-based loading: five queries in total, whatever the number of internships (design §7.11)."""
    q = (select(Internship, RecruiterProfile.company_id)
         .join(RecruiterProfile, RecruiterProfile.user_id == Internship.posted_by_id)
         .order_by(Internship.id))
    if where is not None:
        q = q.where(where)
    if ids is not None:
        q = q.where(Internship.id.in_(list(ids)))
    rows = db.execute(q).all()
    if not rows:
        return []
    id_list = [i.id for i, _ in rows]

    req, pref = defaultdict(set), defaultdict(set)
    for iid, skill_id, importance in db.execute(
            select(InternshipSkill.internship_id, InternshipSkill.skill_id, InternshipSkill.importance)
            .where(InternshipSkill.internship_id.in_(id_list))):
        (req if importance == "required" else pref)[iid].add(skill_id)
    degrees, branches, years = defaultdict(set), defaultdict(set), defaultdict(set)
    t = internship_eligible_degrees
    for iid, did in db.execute(select(t.c.internship_id, t.c.degree_id).where(t.c.internship_id.in_(id_list))):
        degrees[iid].add(did)
    t = internship_eligible_branches
    for iid, bid in db.execute(select(t.c.internship_id, t.c.branch_id).where(t.c.internship_id.in_(id_list))):
        branches[iid].add(bid)
    for iid, y in db.execute(select(InternshipEligibleYear.internship_id, InternshipEligibleYear.year)
                             .where(InternshipEligibleYear.internship_id.in_(id_list))):
        years[iid].add(y)

    out = []
    for i, company_id in rows:
        if not req[i.id]:  # cannot happen through the API (at least one required skill); skip defensively
            continue
        out.append(InternshipFeatures(
            internship_id=i.id, company_id=company_id, title=i.title, description=i.description,
            category_id=i.category_id, required_skill_ids=frozenset(req[i.id]),
            preferred_skill_ids=frozenset(pref[i.id]), work_mode=i.work_mode, city_id=i.city_id,
            stipend_monthly=i.stipend_monthly, duration_months=i.duration_months, deadline=i.deadline,
            stipend_known=not i.is_imported, duration_known=not i.is_imported,
            is_open=i.status == "open", eligible_degree_ids=frozenset(degrees[i.id]),
            eligible_branch_ids=frozenset(branches[i.id]), eligible_years=frozenset(years[i.id]),
            min_cgpa=float(i.min_cgpa) if i.min_cgpa is not None else None,
        ))
    return out
