"""Checks that ids sent by a client refer to existing (and, for skills, active) reference rows."""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal
from typing import Iterable

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import Invalid
from app.models import Skill


def _invalid(field: str, message: str) -> Invalid:
    return Invalid("Some fields are invalid.", details=[{"field": field, "message": message}])


def require_rows(db: Session, model, ids: Iterable[int], field: str) -> list:
    """The rows for `ids`, in the given order; 422 if any id is unknown or repeated."""
    ids = list(ids)
    if len(set(ids)) != len(ids):
        raise _invalid(field, "contains duplicates")
    if not ids:
        return []
    rows = {r.id: r for r in db.scalars(select(model).where(model.id.in_(ids)))}
    missing = [i for i in ids if i not in rows]
    if missing:
        raise _invalid(field, f"unknown id(s): {missing}")
    return [rows[i] for i in ids]


def require_row(db: Session, model, id_: int | None, field: str):
    """None stays None; otherwise the row, or 422."""
    if id_ is None:
        return None
    return require_rows(db, model, [id_], field)[0]


def require_skills(db: Session, ids: Iterable[int], field: str, already_linked: Iterable[int] = ()) -> list[Skill]:
    """Skills must exist and be active. An inactive skill that is already on the record may stay
    (design §5.3: inactive skills cannot be newly added but remain on existing records)."""
    rows = require_rows(db, Skill, ids, field)
    keep = set(already_linked)
    inactive = [s.id for s in rows if not s.is_active and s.id not in keep]
    if inactive:
        raise _invalid(field, f"inactive skill id(s): {inactive}")
    return rows


def like_pattern(text: str) -> str:
    """'%text%' for ILIKE ... ESCAPE '\\', with the user's own % and _ matched literally."""
    escaped = text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def two_decimals(value: float | None) -> Decimal | None:
    """CGPA to two decimal places, half-up (BR-08). Via str(), because round(7.255, 2) on a float gives 7.25."""
    if value is None:
        return None
    return Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
