"""Demo data must not reach students: SYNTHETIC postings are hidden unless SHOW_SYNTHETIC_POSTINGS is on,
and scripts/seed.py refuses the real development database and databases on other machines."""

import importlib.util
import sys

import pytest
from sqlalchemy import func, select

from app.core.config import REPO_ROOT, get_settings
from app.db.session import SessionLocal
from app.models import Internship, User
from tests.helpers import error_code, ok


@pytest.fixture
def show_synthetic(monkeypatch):
    """Turns the setting on or off for one test, whatever the developer's .env says."""
    def set_to(value: bool) -> None:
        monkeypatch.setattr(get_settings(), "show_synthetic_postings", value)
    set_to(False)
    return set_to


@pytest.fixture
def postings(f) -> tuple[int, int]:
    """(real, synthetic): two open postings that differ only in their source."""
    recruiter = f.recruiter()
    real, demo = f.posting(recruiter)["id"], f.posting(recruiter)["id"]
    with SessionLocal() as db:
        db.get(Internship, demo).source = "synthetic"
        db.commit()
    return real, demo


def _search_ids(student, query: str = "") -> set[int]:
    return {i["id"] for i in ok(student.get(f"/internships{query}"))["items"]}


def _recommended_ids(student) -> set[int]:
    return {i["internship"]["id"] for i in ok(student.get("/students/me/recommendations"))["items"]}


def test_synthetic_postings_are_off_by_default():
    assert type(get_settings()).model_fields["show_synthetic_postings"].default is False


def test_synthetic_postings_are_hidden_from_search_and_recommendations(f, show_synthetic, postings):
    real, _ = postings
    s = f.student()
    assert _search_ids(s) == {real}
    assert _search_ids(s, "?eligible_only=true") == {real}
    assert ok(s.get("/internships"))["total"] == 1
    assert _recommended_ids(s) == {real}


def test_synthetic_posting_is_missing_for_every_student_action(f, show_synthetic, postings):
    _, demo = postings
    s = f.student()
    for r in (s.get(f"/internships/{demo}"), s.get(f"/internships/{demo}/skill-gap"),
              s.put(f"/internships/{demo}/save"), s.post(f"/internships/{demo}/dismiss"),
              s.post(f"/internships/{demo}/applications")):
        assert r.status_code == 404 and error_code(r) == "NOT_FOUND"


def test_setting_shows_synthetic_postings_and_turning_it_off_hides_saved_ones(f, show_synthetic, postings):
    real, demo = postings
    s = f.student()
    show_synthetic(True)
    assert _search_ids(s) == {real, demo} and _recommended_ids(s) == {real, demo}
    assert ok(s.get(f"/internships/{demo}"))["source"] == "synthetic"
    ok(s.put(f"/internships/{demo}/save"), 204)
    assert ok(s.get("/students/me/saved"))["total"] == 1

    show_synthetic(False)
    assert ok(s.get("/students/me/saved")) == {"items": [], "total": 0, "page": 1, "size": 20}


# ----------------------------------------------------------------------------- scripts/seed.py
@pytest.fixture
def seed():
    spec = importlib.util.spec_from_file_location("seed_script", REPO_ROOT / "backend" / "scripts" / "seed.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize("url, refused", [
    ("postgresql+psycopg://u:p@localhost:5432/intern_rec", True),
    ("postgresql+psycopg://u:p@localhost:5432/intern_rec_backup_20261224", True),
    ("postgresql+psycopg://u:p@db.example.com:5432/intern_rec_demo", True),
    ("postgresql+psycopg://u:p@localhost/intern_rec_demo?host=db.example.com", True),
    ("postgresql+psycopg:///intern_rec_demo", True),  # no host named, so PGHOST could point anywhere
    ("postgresql+psycopg://u:p@localhost:5432/intern_rec_perf", False),
    ("postgresql+psycopg://u:p@127.0.0.1:5432/intern_rec_demo", False),
])
def test_seed_accepts_only_local_databases_without_real_data(seed, url, refused):
    assert (seed.refusal(url) is not None) == refused


def test_seed_refusal_changes_nothing_and_hides_the_password(seed, clean_db, monkeypatch, capsys):
    monkeypatch.setenv("DEMO_PASSWORD", "demo-password-1")
    monkeypatch.setattr(get_settings(), "database_url", "postgresql+psycopg://u:s3cret@db.example.com/intern_rec")
    for argv, code in ((["seed.py"], 1), (["seed.py", "--if-empty"], 0)):  # 0 lets a container go on starting
        monkeypatch.setattr(sys, "argv", argv)
        assert seed.main() == code
        err = capsys.readouterr().err
        assert "synthetic data was not loaded" in err and "s3cret" not in err
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(User)) == 0


# ----------------------------------------------------------------------------- India only
def test_api_description_and_posting_fields_say_india_only(client):
    spec = client.get("/openapi.json").json()
    assert "India only" in spec["info"]["description"]
    for schema in ("InternshipCreate", "InternshipPatch"):
        for field in ("city_id", "work_mode"):
            assert spec["components"]["schemas"][schema]["properties"][field]["description"].startswith("India only")


def test_recruiter_posting_needs_a_city_from_the_list(f):
    r = f.recruiter()
    missing = r.post("/recruiter/internships", json=f.posting_payload(city_id=None))
    assert missing.status_code == 422 and "choose a city in India" in missing.text
    assert r.post("/recruiter/internships", json=f.posting_payload(city_id=99999)).status_code == 422
    own = f.posting(r)
    assert r.patch(f"/recruiter/internships/{own['id']}", json={"city_id": 99999}).status_code == 422
    # A place typed as text is not a posting field: it is ignored, never stored or shown
    remote = ok(r.post("/recruiter/internships", json=f.posting_payload(
        work_mode="remote", city_id=None, location_text="Remote - US")), 201)
    assert remote["city"] is None and remote["location_text"] is None
