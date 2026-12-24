"""Migration 0008: the categories and skills for internships in India."""

import importlib.util
from pathlib import Path

import pytest
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import text

from app.ingest.greenhouse import CATEGORY_RULES, TITLE_RULES
from recsys.skills import SkillEntry, SkillMatcher
from tests.helpers import skill_id

PATH = Path(__file__).resolve().parents[2] / "alembic" / "versions" / "0008_india_categories_skills.py"
spec = importlib.util.spec_from_file_location("migration_0008", PATH)
migration = importlib.util.module_from_spec(spec)
spec.loader.exec_module(migration)

TABLES = ("categories", "skills", "skill_aliases")


@pytest.fixture
def bind(db):
    """The session's connection with alembic's `op` pointed at it. Rolled back, so other tests see no change."""
    connection = db.connection()
    with Operations.context(MigrationContext.configure(connection)):
        yield connection
    db.rollback()


def counts(bind) -> dict[str, int]:
    return {t: bind.scalar(text(f"SELECT count(*) FROM {t}")) for t in TABLES}


def names(bind, table: str) -> set[str]:
    return set(bind.scalars(text(f"SELECT name FROM {table}")))


def matcher(bind) -> SkillMatcher:
    """Raises ValueError if two skills share a spelling."""
    rows = bind.execute(text("SELECT s.id, s.name, s.case_sensitive, array_remove(array_agg(a.alias), NULL) FROM skills s "
                             "LEFT JOIN skill_aliases a ON a.skill_id = s.id GROUP BY s.id"))
    return SkillMatcher(SkillEntry(i, n, tuple(aliases), case_sensitive=c) for i, n, c, aliases in rows)


def test_every_rule_names_a_stored_category(bind):
    assert {name for name, *_ in [*CATEGORY_RULES, *TITLE_RULES]} <= names(bind, "categories")


def test_new_skills_are_found_without_matching_ordinary_words(bind):
    m = matcher(bind)

    def found(s: str) -> set[str]:
        return {m.entries[i].name for i in m.extract(s)}

    assert found("Talent acquisition, lead gen and HubSpot") == {"Recruitment", "Lead Generation", "CRM"}
    assert found("Knowledge of the Companies Act and legal research") == {"Company Law", "Legal Research"}
    assert found("Our sales grew after onboarding; we operate in compliance with the law in every word") == set()


def test_upgrade_twice_changes_nothing(bind):
    before = counts(bind)
    migration.upgrade()
    assert counts(bind) == before


def test_downgrade_and_upgrade_restore_the_rows(bind):
    before = counts(bind)
    migration.downgrade()
    assert not names(bind, "categories") & set(migration.CATEGORIES)
    assert not names(bind, "skills") & {name for name, _, _ in migration.SKILLS}
    migration.upgrade()
    assert counts(bind) == before


def test_downgrade_keeps_a_skill_that_a_student_has(f, db, bind):
    student = f.student()
    bind.execute(text("INSERT INTO student_skills (student_id, skill_id, source) VALUES (:u, :s, 'manual')"),
                 {"u": student.id, "s": skill_id("Negotiation")})
    migration.downgrade()
    assert "Negotiation" in names(bind, "skills") and "Lead Generation" not in names(bind, "skills")


def test_upgrade_leaves_an_admins_own_spelling_alone(bind):
    migration.downgrade()
    bind.execute(text("INSERT INTO skills (name, name_normalised, skill_type) VALUES ('Hubspot', 'hubspot', 'tool')"))
    migration.upgrade()
    m = matcher(bind)  # no collision
    assert m.entries[m.resolve("HubSpot")].name == "Hubspot"
