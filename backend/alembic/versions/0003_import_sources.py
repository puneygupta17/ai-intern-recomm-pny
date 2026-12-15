"""internship source, external link and free-text location (data ingestion)

Adds where a posting came from (recruiter, synthetic demo data, or an imported Greenhouse board), the id and
URL on the source site, and a free-text location for imports whose city is not in the cities table.
Existing demo rows (recruiters with an @demo.example address) are marked 'synthetic'.

Revision ID: 0003
Revises: 0002
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("internships", sa.Column("source", sa.String(10), server_default="recruiter", nullable=False))
    op.add_column("internships", sa.Column("external_id", sa.String(100), nullable=True))
    op.add_column("internships", sa.Column("external_url", sa.String(500), nullable=True))
    op.add_column("internships", sa.Column("location_text", sa.String(200), nullable=True))
    op.execute(
        "UPDATE internships SET source = 'synthetic' WHERE posted_by_id IN ("
        "SELECT rp.user_id FROM recruiter_profiles rp JOIN users u ON u.id = rp.user_id "
        "WHERE u.email LIKE '%@demo.example')")
    op.create_check_constraint(op.f("ck_internships_source"), "internships",
                               "source IN ('recruiter', 'synthetic', 'greenhouse')")
    op.drop_constraint(op.f("ck_internships_city_unless_remote"), "internships", type_="check")
    op.create_check_constraint(op.f("ck_internships_city_unless_remote"), "internships",
                               "work_mode = 'remote' OR city_id IS NOT NULL OR source = 'greenhouse'")
    op.create_check_constraint(op.f("ck_internships_imported_has_link"), "internships",
                               "source <> 'greenhouse' OR (external_id IS NOT NULL AND external_url IS NOT NULL)")
    op.create_unique_constraint(op.f("uq_internships_source"), "internships", ["source", "external_id"])


def downgrade() -> None:
    op.drop_constraint(op.f("uq_internships_source"), "internships", type_="unique")
    op.drop_constraint(op.f("ck_internships_imported_has_link"), "internships", type_="check")
    op.drop_constraint(op.f("ck_internships_city_unless_remote"), "internships", type_="check")
    # Imported rows have no city; they cannot satisfy the old rule, so they go with the downgrade.
    op.execute("DELETE FROM internships WHERE source = 'greenhouse'")
    op.create_check_constraint(op.f("ck_internships_city_unless_remote"), "internships",
                               "work_mode = 'remote' OR city_id IS NOT NULL")
    op.drop_constraint(op.f("ck_internships_source"), "internships", type_="check")
    for col in ("location_text", "external_url", "external_id", "source"):
        op.drop_column("internships", col)
