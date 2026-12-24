"""Student view of internships: search, detail, skill gap, save, dismiss, apply."""

from typing import Literal

from fastapi import APIRouter, Query

from app.core.deps import DB, Engine, Student, Today
from app.schemas.application import ApplicationOut, ApplyIn
from app.schemas.common import Page, Paging
from app.schemas.internship import DismissIn, SkillGap, Source, StudentInternshipDetail, StudentListing
from app.services import application_service, internship_service

router = APIRouter(prefix="/internships", tags=["internships"])


@router.get("", response_model=Page[StudentListing])
def search(
    user: Student, db: DB, engine: Engine, today: Today, paging: Paging,
    q: str | None = Query(None, max_length=100),
    category_id: int | None = None,
    city_id: int | None = None,
    work_mode: Literal["onsite", "remote", "hybrid"] | None = None,
    min_stipend: int | None = Query(None, ge=0),
    max_duration: int | None = Query(None, ge=1, le=12),
    skill_id: int | None = None,
    eligible_only: bool = False,
    sort: Literal["newest", "deadline", "stipend"] = "newest",
):
    return internship_service.search(db, engine, user, paging, today, eligible_only=eligible_only, q=q,
                                     category_id=category_id, city_id=city_id, work_mode=work_mode,
                                     min_stipend=min_stipend, max_duration=max_duration, skill_id=skill_id, sort=sort)


@router.get("/{internship_id}", response_model=StudentInternshipDetail)
def detail(internship_id: int, user: Student, db: DB, engine: Engine, today: Today, source: Source = "direct"):
    return internship_service.detail(db, engine, user, internship_id, source, today)


@router.get("/{internship_id}/skill-gap", response_model=SkillGap)
def skill_gap(internship_id: int, user: Student, db: DB):
    return internship_service.skill_gap(db, user, internship_id)


@router.put("/{internship_id}/save", status_code=204)
def save(internship_id: int, user: Student, db: DB, source: Source = "direct") -> None:
    internship_service.save(db, user, internship_id, source)


@router.delete("/{internship_id}/save", status_code=204)
def unsave(internship_id: int, user: Student, db: DB) -> None:
    internship_service.unsave(db, user, internship_id)


@router.post("/{internship_id}/dismiss", status_code=204)
def dismiss(internship_id: int, user: Student, db: DB, data: DismissIn | None = None,
            source: Source = "direct") -> None:
    internship_service.dismiss(db, user, internship_id, source)


@router.delete("/{internship_id}/dismiss", status_code=204)
def undo_dismiss(internship_id: int, user: Student, db: DB) -> None:
    internship_service.undo_dismiss(db, user, internship_id)


@router.post("/{internship_id}/applications", status_code=201, response_model=ApplicationOut)
def apply(internship_id: int, user: Student, db: DB, engine: Engine, today: Today, data: ApplyIn | None = None,
          source: Source = "direct"):
    cover_note = data.cover_note if data else None
    return application_service.apply(db, engine, user, internship_id, cover_note, source, today)
