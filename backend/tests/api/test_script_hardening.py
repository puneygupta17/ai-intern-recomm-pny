"""The import and account scripts after the break test of 1 Jan 2027."""

import sys

import pytest
from sqlalchemy import func, select

from app.core.config import get_settings
from app.models import Internship, User
from app.services.admin_service import unpublish_posting
from app.services.features import skill_entries
from app.services.ingest_service import guarded, import_postings
from recsys.skills import SkillMatcher
from scripts import create_admin, ingest_greenhouse, ingest_himalayas, remove_non_india, seed
from scripts.backfill_imports import backfill
from tests.api.test_import_sources import post, run, statuses
from tests.api.test_ingest import gh
from tests.conftest import TODAY


def argv(monkeypatch, script, *args):
    monkeypatch.setattr(sys, "argv", [f"{script.__name__}.py", *args])
    return script.main()


def count(db, model):
    db.expire_all()
    return db.scalar(select(func.count()).select_from(model))


# --- storing ---

def test_an_unpublished_posting_is_never_reopened(db):
    run(db, "lever", [post("1"), post("2", title="BI Intern")])
    row = db.scalar(select(Internship).where(Internship.external_id == "1"))
    unpublish_posting(db, row.id, "Asks students for money")
    db.commit()
    r = run(db, "lever", [post("1", description="SQL, updated."), post("2", title="BI Intern")])
    assert r.skipped["unpublished by an admin"] == 1
    db.expire_all()
    assert (row.status, row.rejection_reason) == ("closed", "Asks students for money")
    assert "updated" not in row.description


def test_unusable_links_and_ids_are_skipped_and_bad_characters_removed(db):
    r = run(db, "lever", [post("1", url="javascript:alert(1)"), post("2", url="intent://x#Intent;end"),
                          post("3", url="https://jobs.example/" + "a" * 500), post("x" * 101),
                          post("4", description="SQL\x00 and Python \ud800")])
    assert dict(r.skipped) == {"unsafe apply link": 2, "apply link too long": 1, "unusable id": 1}
    assert db.scalars(select(Internship.description)).all() == ["SQL and Python "]


def test_a_far_deadline_is_brought_back(db):
    run(db, "lever", [post("1", deadline=TODAY.replace(year=9999))])
    assert (db.scalar(select(Internship.deadline)) - TODAY).days == 365


def test_guarded_refuses_to_close_most_postings_without_force(db):
    titles = [post(str(n), title=f"Data Analyst Intern {n}") for n in range(6)]
    run(db, "lever", titles)
    matcher = SkillMatcher(skill_entries(db))

    def close_all():
        return import_postings(db, "lever", "acme", "Acme Corp", [], matcher, TODAY, 30)

    _, refused = guarded(db, "lever", TODAY, False, close_all, token="acme")
    db.commit()
    assert "would close 6 of 6" in refused and set(statuses(db).values()) == {"open"}
    _, refused = guarded(db, "lever", TODAY, True, close_all, token="acme")
    db.commit()
    assert refused is None and set(statuses(db).values()) == {"closed"}


def test_backfill_keeps_the_work_mode_a_board_stated(db):
    run(db, "lever", [post("1", location="Pune; Remote", work_mode="onsite")])
    assert backfill(db, SkillMatcher(skill_entries(db)))["work mode"] == 0


# --- the import scripts ---

@pytest.fixture
def boards(monkeypatch):
    """Greenhouse answers per board token; a value may be an exception to raise."""
    answers: dict = {}

    def fake_fetch(token, client):
        if isinstance(answers[token], Exception):
            raise answers[token]
        return token.title(), answers[token]

    monkeypatch.setattr(ingest_greenhouse, "fetch_board", fake_fetch)
    return answers


def test_a_broken_board_or_job_does_not_stop_the_others(db, boards, monkeypatch, capsys):
    boards["bad"] = ValueError("not JSON")
    boards["odd"] = [gh(1, title=123), "text", gh(2, title="Backend Intern")]
    boards["good"] = [gh(3)]
    assert argv(monkeypatch, ingest_greenhouse, "--board", "bad", "--board", "odd", "--board", "good") == 1
    assert count(db, Internship) == 2
    assert "2 jobs could not be read" in capsys.readouterr().err


def test_a_database_error_on_one_board_keeps_the_others(db, boards, monkeypatch):
    boards["good"] = [gh(1)]
    boards["bad"] = [gh(2, title="BI Intern")]
    real = ingest_greenhouse.import_postings

    def failing(db, source, token, *args, **kwargs):
        report = real(db, source, token, *args, **kwargs)
        if token == "bad":
            raise RuntimeError("boom")
        return report

    monkeypatch.setattr(ingest_greenhouse, "import_postings", failing)
    assert argv(monkeypatch, ingest_greenhouse, "--board", "good", "--board", "bad") == 1
    assert db.scalars(select(Internship.external_id)).all() == ["1"]


def test_the_script_refuses_mass_closing_until_forced(db, boards, monkeypatch, capsys):
    boards["acme"] = [gh(n, title=f"Data Analyst Intern {n}") for n in range(8)]
    assert argv(monkeypatch, ingest_greenhouse, "--board", "acme") == 0
    boards["acme"] = []
    assert argv(monkeypatch, ingest_greenhouse, "--board", "acme") == 1
    assert "would close 8 of 8" in capsys.readouterr().err
    db.expire_all()
    assert set(db.scalars(select(Internship.status))) == {"open"}
    assert argv(monkeypatch, ingest_greenhouse, "--board", "acme", "--force") == 0
    db.expire_all()
    assert set(db.scalars(select(Internship.status))) == {"closed"}


def test_himalayas_does_not_empty_the_site_when_the_feed_changes(db, monkeypatch, capsys):
    def job(n, **over):
        return {"guid": f"https://himalayas.app/companies/c{n}/jobs/x", "title": "Data Analyst Intern",
                "companySlug": f"c{n}", "companyName": f"Comp {n}", "locationRestrictions": ["India"],
                "description": "<p>SQL and Python.</p>", "applicationLink": f"https://himalayas.app/apply/{n}"} | over

    feed = [job(n) for n in range(8)]
    monkeypatch.setattr(ingest_himalayas, "fetch_all", lambda client: feed)
    assert argv(monkeypatch, ingest_himalayas) == 0
    feed = [{k: v for k, v in job(n).items() if k != "applicationLink"} for n in range(8)]
    assert argv(monkeypatch, ingest_himalayas) == 1
    assert "would close 8 of 8" in capsys.readouterr().err
    db.expire_all()
    assert set(db.scalars(select(Internship.status))) == {"open"}
    feed = [job(0), job(1, title=["x"])]  # an unreadable job: nothing is closed
    assert argv(monkeypatch, ingest_himalayas) == 1
    db.expire_all()
    assert set(db.scalars(select(Internship.status))) == {"open"}


# --- create_admin ---

def test_create_admin_if_missing_without_a_password_skips(db, monkeypatch, capsys):
    monkeypatch.delenv("ADMIN_PASSWORD", raising=False)
    assert argv(monkeypatch, create_admin, "--email", "boss@example.com", "--if-missing") == 0
    assert "no admin account was created" in capsys.readouterr().out and count(db, User) == 0


@pytest.mark.parametrize("email, password", [
    ("not-an-email", "long-enough-1"), ("", "long-enough-1"), ("boss@example.com", "x" * 200),
    ("boss@example.com", " " * 10), ("boss@example.com", "short")])
def test_create_admin_refuses_what_could_not_log_in(db, monkeypatch, email, password):
    monkeypatch.setenv("ADMIN_PASSWORD", password)
    assert argv(monkeypatch, create_admin, "--email", email) == 1
    assert count(db, User) == 0


def test_create_admin_does_not_call_a_student_account_an_admin(f, monkeypatch, capsys):
    student = f.student()
    email = student.user["email"]
    assert argv(monkeypatch, create_admin, "--email", email, "--if-missing") == 1
    assert "not an active admin" in capsys.readouterr().err
    f.admin()  # with another admin the site is usable, so a container still starts
    assert argv(monkeypatch, create_admin, "--email", email, "--if-missing") == 0


# --- remove_non_india, seed ---

def test_remove_non_india_asks_before_deleting(db, monkeypatch, capsys):
    run(db, "lever", [post("1")])
    db.scalar(select(Internship)).location_text = "London"
    db.commit()
    for answer in (lambda prompt: "no", lambda prompt: (_ for _ in ()).throw(EOFError())):
        monkeypatch.setattr("builtins.input", answer)
        assert argv(monkeypatch, remove_non_india) == 1
        assert count(db, Internship) == 1
    assert "database: " in capsys.readouterr().out
    monkeypatch.setattr("builtins.input", lambda prompt: "yes")
    assert argv(monkeypatch, remove_non_india) == 0
    assert count(db, Internship) == 0


def test_remove_non_india_keeps_an_unpublished_posting(db):
    run(db, "lever", [post("1")])
    row = db.scalar(select(Internship))
    row.location_text, row.rejection_reason = "London", "Scam"
    db.commit()
    report = remove_non_india.remove_non_india(db)
    assert (report.deleted, report.taken_down) == (0, 1)


def test_seed_refuses_negative_counts_and_a_database_with_users(f, db, monkeypatch, capsys):
    with pytest.raises(SystemExit):
        argv(monkeypatch, seed, "--internships", "-990")
    f.student()
    monkeypatch.setenv("DEMO_PASSWORD", "demo-password-1")
    monkeypatch.setattr(get_settings(), "database_url", "postgresql+psycopg://localhost/intern_rec_demo")
    assert argv(monkeypatch, seed, "--if-empty") == 0
    assert argv(monkeypatch, seed) == 1
    assert count(db, User) == 1


@pytest.mark.parametrize("query", ["dbname=intern_rec", "service=prod"])
def test_seed_guard_cannot_be_bypassed_through_the_query(query):
    assert seed.refusal(f"postgresql+psycopg://localhost:5432/safe?{query}") is not None
