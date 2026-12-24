"""three more import sources: Ashby, Workable and Recruitee

Extends the three CHECK constraints on `internships` that list the import sources. The lists are written out here,
not read from app/ingest/sources.py, because a migration must not change when the application code does.

Revision ID: 0009
Revises: 0008
"""
from __future__ import annotations

from alembic import op

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None

BEFORE = ("greenhouse", "lever", "himalayas")
AFTER = (*BEFORE, "ashby", "workable", "recruitee")


def _set_constraints(imported: tuple[str, ...]) -> None:
    """Rebuild the constraints for this list of import sources."""
    names = ", ".join(f"'{s}'" for s in imported)
    rules = {
        "ck_internships_source": f"source IN ('recruiter', 'synthetic', {names})",
        "ck_internships_city_unless_remote":
            f"work_mode = 'remote' OR city_id IS NOT NULL OR source IN ({names})",
        "ck_internships_imported_has_link":
            f"source NOT IN ({names}) OR (external_id IS NOT NULL AND external_url IS NOT NULL)",
    }
    for name, rule in rules.items():
        op.drop_constraint(op.f(name), "internships", type_="check")
        op.create_check_constraint(op.f(name), "internships", rule)


def upgrade() -> None:
    _set_constraints(AFTER)


def downgrade() -> None:
    # The old rules do not allow these rows, so they go with the downgrade. They can be imported again.
    op.execute("DELETE FROM internships WHERE source IN ('ashby', 'workable', 'recruitee')")
    _set_constraints(BEFORE)
