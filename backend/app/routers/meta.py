"""Reference data for forms: /meta/options (public) and /skills autocomplete (any logged-in user)."""

from fastapi import APIRouter, Depends
from sqlalchemy import select

from app.core.config import get_settings
from app.core.deps import DB, get_current_user
from app.models import Branch, Category, City, Degree
from app.models.internship import INTERNSHIP_WORK_MODES
from app.schemas.admin import MetaOptions
from app.schemas.common import Page, Paging, SkillOut
from app.services import presenters, skill_service

router = APIRouter(tags=["reference data"])


@router.get("/meta/options", response_model=MetaOptions)
def options(db: DB):
    def refs(model):
        return [presenters.ref(r) for r in db.scalars(select(model).order_by(model.id))]
    return {"degrees": refs(Degree), "branches": refs(Branch), "categories": refs(Category),
            "cities": [presenters.city(c) for c in db.scalars(select(City).order_by(City.name))],
            "work_modes": list(INTERNSHIP_WORK_MODES),
            "min_android_build": get_settings().min_android_build}


@router.get("/skills", response_model=Page[SkillOut], dependencies=[Depends(get_current_user)])
def skills(db: DB, paging: Paging, q: str | None = None):
    return skill_service.search(db, paging, q)
