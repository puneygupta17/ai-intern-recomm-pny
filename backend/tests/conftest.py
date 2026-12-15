"""Test set-up: a real PostgreSQL test database (intern_rec_test), a fresh app per test, a fixed "today".

Environment is set BEFORE any app module is imported, because settings and the DB engine are created at import.
"""

from __future__ import annotations

import os
import tempfile
from datetime import date

from app.core.config import Settings, get_settings

_base = Settings()
TEST_DB_URL = os.environ.get("TEST_DATABASE_URL") or _base.database_url.rsplit("/", 1)[0] + "/intern_rec_test"
assert TEST_DB_URL.rstrip("/").endswith("_test"), "tests truncate tables: they must never use the dev database"
os.environ.update(DATABASE_URL=TEST_DB_URL, EMBEDDER="tfidf",
                  UPLOAD_DIR=tempfile.mkdtemp(prefix="irs-test-uploads-"))
get_settings.cache_clear()

import pytest  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app.core.deps import get_today  # noqa: E402
from app.db.base import Base  # noqa: E402
from app.db.session import SessionLocal, engine  # noqa: E402
import app.models as _all_models  # noqa: E402,F401  (registers every table for drop_all)
from app.main import create_app  # noqa: E402

from tests.helpers import Factory  # noqa: E402

TODAY = date(2027, 1, 10)  # all postings in tests have deadlines relative to this date

DYNAMIC_TABLES = (
    "users", "password_reset_tokens", "companies", "recruiter_profiles", "student_profiles", "student_skills", "student_interests",
    "student_preferred_cities", "resumes", "internships", "internship_skills", "internship_eligible_degrees",
    "internship_eligible_branches", "internship_eligible_years", "internship_embeddings", "applications",
    "application_status_history", "saved_internships", "interactions", "recommendation_logs",
    "recommendation_log_items", "skill_aliases", "skills",
)


@pytest.fixture(scope="session", autouse=True)
def schema():
    """Rebuild the schema from the migrations once per run, and keep a copy of the seeded skill dictionary."""
    cfg = Config(str(os.path.join(os.path.dirname(__file__), "..", "alembic.ini")))
    cfg.attributes["url"] = TEST_DB_URL
    with engine.begin() as conn:  # start from nothing, whatever an earlier run left behind
        conn.execute(text("DROP TABLE IF EXISTS _seed_skills, _seed_skill_aliases, alembic_version"))
    Base.metadata.drop_all(engine)
    command.upgrade(cfg, "head")
    with engine.begin() as conn:
        conn.execute(text("CREATE TABLE _seed_skills AS SELECT * FROM skills"))
        conn.execute(text("CREATE TABLE _seed_skill_aliases AS SELECT * FROM skill_aliases"))
    yield


@pytest.fixture(autouse=True)
def clean_db(schema):
    """Every test starts from the migrated state: no users or postings, the seeded skill dictionary."""
    with engine.begin() as conn:
        conn.execute(text(f"TRUNCATE {', '.join(DYNAMIC_TABLES)} RESTART IDENTITY CASCADE"))
        conn.execute(text("INSERT INTO skills SELECT * FROM _seed_skills"))
        conn.execute(text("INSERT INTO skill_aliases SELECT * FROM _seed_skill_aliases"))
        for table in ("skills", "skill_aliases"):
            conn.execute(text(f"SELECT setval(pg_get_serial_sequence('{table}', 'id'), "
                              f"(SELECT MAX(id) FROM {table}) + 1, false)"))
    yield


@pytest.fixture
def app():
    application = create_app()
    application.dependency_overrides[get_today] = lambda: TODAY
    return application


@pytest.fixture
def client(app):
    with TestClient(app) as c:  # the context manager runs start-up (engine.start)
        yield c


@pytest.fixture
def db():
    with SessionLocal() as session:
        yield session


@pytest.fixture
def f(client) -> Factory:
    """Builds users, profiles and postings through the API (and the DB only where the API cannot, e.g. admins)."""
    return Factory(client, TODAY)
