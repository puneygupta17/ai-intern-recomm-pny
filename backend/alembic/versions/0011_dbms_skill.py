"""add "Database Management Systems", so that "DBMS" on a resume is recognised

Added here and not in skills.yaml, like the skills of 0008, so the seeded ids and the synthetic evaluation data do
not change. A name or alias that already exists (an admin may have added it) is left as it is.

Revision ID: 0011
Revises: 0010
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

from recsys.skills import normalise

revision = "0011"
down_revision = "0010"
branch_labels = None
depends_on = None

NAME = "Database Management Systems"
ALIASES = ("DBMS", "RDBMS", "Database Management", "Database Management System")


def upgrade() -> None:
    bind = op.get_bind()
    taken = set(bind.scalars(sa.text("SELECT name_normalised FROM skills UNION "
                                     "SELECT alias_normalised FROM skill_aliases")))
    keys = {normalise(a) for a in (NAME, *ALIASES)}
    if keys & taken:
        return
    skill_id = bind.scalar(sa.text("INSERT INTO skills (name, name_normalised, skill_type) "
                                   "VALUES (:n, :k, 'concept') RETURNING id"), {"n": NAME, "k": normalise(NAME)})
    for alias in ALIASES:
        bind.execute(sa.text("INSERT INTO skill_aliases (skill_id, alias, alias_normalised) VALUES (:s, :a, :k)"),
                     {"s": skill_id, "a": alias, "k": normalise(alias)})


def downgrade() -> None:
    """Remove the skill only if nothing uses it (its aliases go with it)."""
    op.get_bind().execute(sa.text(
        "DELETE FROM skills s WHERE s.name = :n "
        "AND NOT EXISTS (SELECT 1 FROM internship_skills x WHERE x.skill_id = s.id) "
        "AND NOT EXISTS (SELECT 1 FROM student_skills x WHERE x.skill_id = s.id)"), {"n": NAME})
