"""Skill dictionary: public search (GET /skills) and admin management (FR-A-05, design §7.7).

Invariant kept by this service: a normalised key (normalise(name) or normalise(alias)) never points to two
different skills, so name resolution and resume extraction are unambiguous. Spelling variants of the SAME
skill that share a key ("Fast API", "FastAPI") are allowed: aliases are also resume surface forms.
"""

from __future__ import annotations

from sqlalchemy import delete, exists, func, or_, select, update
from sqlalchemy.orm import Session, selectinload

from app.core.errors import Conflict, NotFound
from app.db.session import SessionLocal, after_commit
from app.models import InternshipSkill, Skill, SkillAlias, StudentSkill
from app.schemas.admin import SkillCreate, SkillPatch
from app.schemas.common import PageParams
from app.services import presenters
from app.services.lookups import like_pattern
from app.services.recommendation_service import RecommendationEngine
from recsys.skills import normalise


def _conflict(message: str) -> Conflict:
    return Conflict(message, code="SKILL_CONFLICT")


def _refresh_engine_after_commit(db: Session, engine: RecommendationEngine) -> None:
    """New names and aliases reach the recommender and the resume matcher once they are committed."""
    def refresh():
        with SessionLocal() as fresh:
            engine.refresh_reference(fresh)
    after_commit(db, refresh)


def _lock_dictionary(db: Session) -> None:
    """One change to the dictionary at a time: "is this name free?" is checked before the insert, and two
    parallel requests would both pass it. A PostgreSQL advisory lock, held until the transaction ends."""
    db.execute(select(func.pg_advisory_xact_lock(func.hashtextextended("skill-dictionary", 0))))


def _key_owner(db: Session, key: str) -> int | None:
    owner = db.scalar(select(Skill.id).where(Skill.name_normalised == key))
    if owner is None:
        owner = db.scalar(select(SkillAlias.skill_id).where(SkillAlias.alias_normalised == key).limit(1))
    return owner


def _check_key_free(db: Session, text: str, skill_id: int | None) -> str:
    key = normalise(text)
    if not any(c.isalnum() for c in key):
        raise _conflict(f"'{text}' has no letters or digits.")
    owner = _key_owner(db, key)
    if owner is not None and owner != skill_id:
        raise _conflict(f"'{text}' is already used by another skill.")
    return key


def _check_alias(db: Session, skill: Skill, alias: str) -> str:
    alias = alias.strip()
    key = _check_key_free(db, alias, skill.id)
    if alias.lower() == skill.name.lower() or db.scalar(
            select(SkillAlias.id).where(func.lower(SkillAlias.alias) == alias.lower())) is not None:
        raise _conflict(f"'{alias}' is already a name or alias.")
    return key


# ----------------------------------------------------------------------------- public
def search(db: Session, paging: PageParams, q: str | None) -> dict:
    """Active skills whose name or any alias contains q (case-insensitive), alphabetically."""
    stmt = select(Skill).where(Skill.is_active)
    if q and q.strip():
        pattern = like_pattern(q.strip())
        alias_hit = exists().where(SkillAlias.skill_id == Skill.id, SkillAlias.alias.ilike(pattern, escape="\\"))
        stmt = stmt.where(or_(Skill.name.ilike(pattern, escape="\\"), alias_hit))
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = db.scalars(stmt.order_by(func.lower(Skill.name)).offset(paging.offset).limit(paging.size))
    return paging.wrap([presenters.skill(s) for s in rows], total)


# ----------------------------------------------------------------------------- admin
def _usage(db: Session, ids: list[int]) -> dict[int, dict]:
    usage = {i: {"students": 0, "internships": 0} for i in ids}
    if ids:
        for sid, n in db.execute(select(StudentSkill.skill_id, func.count()).where(StudentSkill.skill_id.in_(ids))
                                 .group_by(StudentSkill.skill_id)):
            usage[sid]["students"] = n
        for sid, n in db.execute(select(InternshipSkill.skill_id, func.count())
                                 .where(InternshipSkill.skill_id.in_(ids)).group_by(InternshipSkill.skill_id)):
            usage[sid]["internships"] = n
    return usage


def admin_skill_out(db: Session, skill: Skill, usage: dict | None = None) -> dict:
    usage = usage or _usage(db, [skill.id])[skill.id]
    return {**presenters.skill(skill), "aliases": [{"id": a.id, "alias": a.alias} for a in skill.aliases],
            "is_active": skill.is_active, "case_sensitive": skill.case_sensitive, "usage": usage}


def _get(db: Session, skill_id: int) -> Skill:
    skill = db.scalar(select(Skill).options(selectinload(Skill.aliases)).where(Skill.id == skill_id))
    if skill is None:
        raise NotFound("Skill")
    return skill


def admin_list(db: Session, paging: PageParams, q: str | None, is_active: bool | None) -> dict:
    stmt = select(Skill)
    if q and q.strip():
        pattern = like_pattern(q.strip())
        alias_hit = exists().where(SkillAlias.skill_id == Skill.id, SkillAlias.alias.ilike(pattern, escape="\\"))
        stmt = stmt.where(or_(Skill.name.ilike(pattern, escape="\\"), alias_hit))
    if is_active is not None:
        stmt = stmt.where(Skill.is_active == is_active)
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = list(db.scalars(stmt.options(selectinload(Skill.aliases)).order_by(func.lower(Skill.name))
                           .offset(paging.offset).limit(paging.size)))
    usage = _usage(db, [s.id for s in rows])
    return paging.wrap([admin_skill_out(db, s, usage[s.id]) for s in rows], total)


def create(db: Session, engine: RecommendationEngine, data: SkillCreate) -> dict:
    _lock_dictionary(db)
    name = data.name.strip()
    key = _check_key_free(db, name, None)
    if db.scalar(select(Skill.id).where(func.lower(Skill.name) == name.lower())) is not None:
        raise _conflict(f"'{name}' already exists.")
    skill = Skill(name=name, name_normalised=key, skill_type=data.skill_type, case_sensitive=data.case_sensitive)
    db.add(skill)
    db.flush()
    seen = {name.lower()}
    for alias in data.aliases:
        alias = alias.strip()
        if alias.lower() in seen:
            raise _conflict(f"'{alias}' is listed twice.")
        seen.add(alias.lower())
        skill.aliases.append(SkillAlias(alias=alias, alias_normalised=_check_alias(db, skill, alias)))
        db.flush()
    _refresh_engine_after_commit(db, engine)
    db.refresh(skill)
    return admin_skill_out(db, _get(db, skill.id))


def patch(db: Session, engine: RecommendationEngine, skill_id: int, data: SkillPatch) -> dict:
    _lock_dictionary(db)
    skill = _get(db, skill_id)
    if data.name is not None and data.name.strip() != skill.name:
        name = data.name.strip()
        key = _check_key_free(db, name, skill.id)
        if db.scalar(select(Skill.id).where(func.lower(Skill.name) == name.lower(), Skill.id != skill.id)):
            raise _conflict(f"'{name}' already exists.")
        skill.name, skill.name_normalised = name, key
    if data.skill_type is not None:
        skill.skill_type = data.skill_type
    if data.is_active is not None:
        skill.is_active = data.is_active
    if data.case_sensitive is not None:
        skill.case_sensitive = data.case_sensitive
    db.flush()
    _refresh_engine_after_commit(db, engine)
    return admin_skill_out(db, skill)


def add_alias(db: Session, engine: RecommendationEngine, skill_id: int, alias: str) -> dict:
    _lock_dictionary(db)
    skill = _get(db, skill_id)
    row = SkillAlias(skill_id=skill.id, alias=alias.strip(), alias_normalised=_check_alias(db, skill, alias))
    db.add(row)
    db.flush()
    _refresh_engine_after_commit(db, engine)
    return {"id": row.id, "alias": row.alias}


def delete_alias(db: Session, engine: RecommendationEngine, skill_id: int, alias_id: int) -> None:
    _lock_dictionary(db)
    row = db.scalar(select(SkillAlias).where(SkillAlias.id == alias_id, SkillAlias.skill_id == skill_id))
    if row is None:
        raise NotFound("Alias")
    db.delete(row)
    _refresh_engine_after_commit(db, engine)


def merge(db: Session, engine: RecommendationEngine, source_id: int, target_id: int) -> dict:
    """FR-A-05: every student and internship reference moves to the target, with no duplicates; the
    source's name becomes an alias of the target (so resumes and typed names still resolve), then the
    source is deleted. One transaction (design §9.6)."""
    if source_id == target_id:
        raise _conflict("A skill cannot be merged into itself.")
    _lock_dictionary(db)
    source, target = _get(db, source_id), _get(db, target_id)
    s, t = source.id, target.id

    # Students: move the link unless the student already has the target; then drop what is left.
    has_target = select(StudentSkill.student_id).where(StudentSkill.skill_id == t)
    db.execute(update(StudentSkill).where(StudentSkill.skill_id == s, StudentSkill.student_id.not_in(has_target))
               .values(skill_id=t))
    db.execute(delete(StudentSkill).where(StudentSkill.skill_id == s))

    # Internships: if a posting has both, "required" wins; otherwise move the link.
    required_source = select(InternshipSkill.internship_id).where(InternshipSkill.skill_id == s,
                                                                   InternshipSkill.importance == "required")
    db.execute(update(InternshipSkill).where(InternshipSkill.skill_id == t,
                                             InternshipSkill.internship_id.in_(required_source))
               .values(importance="required"))
    posting_has_target = select(InternshipSkill.internship_id).where(InternshipSkill.skill_id == t)
    db.execute(update(InternshipSkill).where(InternshipSkill.skill_id == s,
                                             InternshipSkill.internship_id.not_in(posting_has_target))
               .values(skill_id=t))
    db.execute(delete(InternshipSkill).where(InternshipSkill.skill_id == s))

    # Aliases move; the source name is kept as an alias of the target.
    db.execute(update(SkillAlias).where(SkillAlias.skill_id == s).values(skill_id=t))
    name, key = source.name, source.name_normalised
    db.execute(delete(Skill).where(Skill.id == s))
    if db.scalar(select(SkillAlias.id).where(func.lower(SkillAlias.alias) == name.lower())) is None:
        db.add(SkillAlias(skill_id=t, alias=name, alias_normalised=key))
    db.flush()
    db.expire_all()
    _refresh_engine_after_commit(db, engine)
    return admin_skill_out(db, _get(db, t))
