"""add the PhD degree and drop the "Networking" skill alias (import data quality)

PhD-only imported postings need a degree to be restricted to. "Networking" matched "networking events" in
job descriptions, making Computer Networks a false requirement. Added here, not in reference.yaml, so the
seeded ids and the synthetic evaluation data do not change (SRS assumption A5).

Revision ID: 0006
Revises: 0005
"""
from __future__ import annotations

from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("INSERT INTO degrees (name) SELECT 'PhD' WHERE NOT EXISTS (SELECT 1 FROM degrees WHERE name = 'PhD')")
    op.execute("DELETE FROM skill_aliases WHERE alias_normalised = 'networking'")


def downgrade() -> None:
    op.execute("DELETE FROM degrees WHERE name = 'PhD'")
    op.execute("INSERT INTO skill_aliases (skill_id, alias, alias_normalised) "
               "SELECT id, 'Networking', 'networking' FROM skills WHERE name = 'Computer Networks'")
