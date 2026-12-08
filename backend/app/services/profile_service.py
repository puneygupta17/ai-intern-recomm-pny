"""Student profile: education, skills, preferences (FR-S-03 to FR-S-05)."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import NotFound
from app.models import Branch, Category, City, Degree, StudentProfile, StudentSkill, User
from app.schemas.student import PreferencesIn, ProfileIn, SkillsIn
from app.services.lookups import require_row, require_rows, require_skills, two_decimals
from app.services.presenters import PROFILE_LOAD, profile_out


def load_profile(db: Session, user: User) -> StudentProfile:
    profile = db.scalar(select(StudentProfile).options(*PROFILE_LOAD).where(StudentProfile.user_id == user.id))
    if profile is None:  # every student gets a profile at registration; guard anyway
        raise NotFound("Profile")
    return profile


def fresh_profile(db: Session, user: User) -> dict:
    """Re-read after a change so the response shows exactly what was stored."""
    db.flush()
    db.expire_all()
    return profile_out(load_profile(db, user))


def get_profile(db: Session, user: User) -> dict:
    return profile_out(load_profile(db, user))


def update_education(db: Session, user: User, data: ProfileIn) -> dict:
    p = load_profile(db, user)
    require_row(db, Degree, data.degree_id, "degree_id")
    require_row(db, Branch, data.branch_id, "branch_id")
    p.institution = data.institution.strip() if data.institution else None
    p.degree_id, p.branch_id = data.degree_id, data.branch_id
    p.year_of_study, p.graduation_year = data.year_of_study, data.graduation_year
    p.cgpa = two_decimals(data.cgpa)  # BR-08
    return fresh_profile(db, user)


def replace_skills(db: Session, user: User, data: SkillsIn) -> dict:
    """PUT semantics: the request becomes the student's whole skill set. Skills kept from before keep their
    source (manual or resume); new ones are manual."""
    p = load_profile(db, user)
    current = {s.skill_id: s for s in p.skills}
    require_skills(db, [c.skill_id for c in data.skills], "skills", already_linked=current)
    wanted = {c.skill_id: c for c in data.skills}
    for skill_id, row in list(current.items()):
        if skill_id not in wanted:
            p.skills.remove(row)
    for skill_id, choice in wanted.items():
        if skill_id in current:
            current[skill_id].proficiency = choice.proficiency
        else:
            p.skills.append(StudentSkill(skill_id=skill_id, proficiency=choice.proficiency, source="manual"))
    return fresh_profile(db, user)


def update_preferences(db: Session, user: User, data: PreferencesIn) -> dict:
    p = load_profile(db, user)
    p.interests = require_rows(db, Category, data.interest_category_ids, "interest_category_ids")
    p.preferred_cities = require_rows(db, City, data.preferred_city_ids, "preferred_city_ids")
    p.work_mode = data.work_mode
    p.min_stipend = data.min_stipend
    p.preferred_duration_months = data.preferred_duration_months
    p.available_from = data.available_from
    return fresh_profile(db, user)
