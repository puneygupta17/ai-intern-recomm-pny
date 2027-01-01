"""seed reference data: degrees, branches, categories, cities, skills and aliases

Reads data/reference/reference.yaml and skills.yaml (the same files the ML package uses), so the
database ids equal the 1-based YAML positions that `datagen` and the evaluation use.
Later changes to lookups go in new migrations (SRS assumption A5); skills are then managed by admins.

Revision ID: 0002
Revises: 0001
"""
from __future__ import annotations

from pathlib import Path

import sqlalchemy as sa
import yaml
from alembic import op

from recsys.skills import normalise

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

REFERENCE_DIR = Path(__file__).resolve().parents[3] / "data" / "reference"
SEQUENCES = {"degrees": "id", "branches": "id", "categories": "id", "cities": "id", "skills": "id",
             "skill_aliases": "id"}


def _load():
    ref = yaml.safe_load((REFERENCE_DIR / "reference.yaml").read_text(encoding="utf-8"))
    skills = yaml.safe_load((REFERENCE_DIR / "skills.yaml").read_text(encoding="utf-8"))["skills"]
    return ref, skills


def upgrade() -> None:
    ref, skills = _load()
    named = lambda name: sa.table(name, sa.column("id"), sa.column("name"))  # noqa: E731
    op.bulk_insert(named("degrees"), [{"id": n, "name": d} for n, d in enumerate(ref["degrees"], 1)])
    op.bulk_insert(named("branches"), [{"id": n, "name": b} for n, b in enumerate(ref["branches"], 1)])
    op.bulk_insert(named("categories"), [{"id": n, "name": c["name"]} for n, c in enumerate(ref["categories"], 1)])
    cities = sa.table("cities", sa.column("id"), sa.column("name"), sa.column("state"))
    op.bulk_insert(cities, [{"id": n, "name": c["name"], "state": c["state"]} for n, c in enumerate(ref["cities"], 1)])

    skill_t = sa.table("skills", sa.column("id"), sa.column("name"), sa.column("name_normalised"),
                       sa.column("skill_type"), sa.column("case_sensitive"))
    alias_t = sa.table("skill_aliases", sa.column("skill_id"), sa.column("alias"), sa.column("alias_normalised"))
    skill_rows, alias_rows = [], []
    for n, s in enumerate(skills, 1):
        skill_rows.append({"id": n, "name": s["name"], "name_normalised": normalise(s["name"]),
                           "skill_type": s["type"], "case_sensitive": bool(s.get("case_sensitive", False))})
        seen = set()
        for a in map(str, s.get("aliases", [])):  # str(): YAML reads "8051" as an int
            if a.lower() in seen:  # case-only duplicates ("OOPs"/"OOPS") add nothing
                continue
            seen.add(a.lower())
            alias_rows.append({"skill_id": n, "alias": a, "alias_normalised": normalise(a)})
    op.bulk_insert(skill_t, skill_rows)
    op.bulk_insert(alias_t, alias_rows)

    # explicit ids were inserted, so move each sequence past them
    for table, col in SEQUENCES.items():
        op.execute(f"SELECT setval(pg_get_serial_sequence('{table}', '{col}'), "
                   f"COALESCE((SELECT MAX({col}) FROM {table}), 0) + 1, false)")


def downgrade() -> None:
    """Empty the reference tables. Profiles and postings point at these rows, so CASCADE empties every table that
    refers to them too: going below 0002 deletes student and posting data. Back up first if it is wanted."""
    op.execute("TRUNCATE skill_aliases, skills, cities, categories, branches, degrees CASCADE")
