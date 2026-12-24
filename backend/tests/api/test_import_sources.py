"""Importing from several sources: each keeps to its own postings and accounts, and duplicates are skipped."""

import os

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError

from app.db.session import engine
from app.ingest.greenhouse import Posting
from app.ingest.sources import IMPORT_COMPANY_DESCRIPTIONS, IMPORT_SOURCES
from app.models import Company, Internship, User
from app.services.features import load_internship_features, skill_entries
from app.services.ingest_service import close_absent_accounts, import_postings
from recsys.skills import SkillMatcher
from scripts.backfill_imports import backfill
from scripts.remove_non_india import remove_non_india
from tests.conftest import TEST_DB_URL, TODAY
from tests.helpers import error_code, ok


def post(external_id, title="Data Analyst Intern", location="Pune, India", **over):
    fields = {"external_id": external_id, "title": title, "description": "Work with SQL and Python.",
              "url": f"https://jobs.example/{external_id}", "location_text": location, "work_mode": "onsite",
              "category_name": "Data Analytics", "deadline": None}
    return Posting(**fields | over)


def run(db, source, postings, token="acme", name="Acme Corp"):
    report = import_postings(db, source, token, name, postings, SkillMatcher(skill_entries(db)), TODAY, 30)
    db.commit()
    return report


def statuses(db):
    db.expire_all()
    return {(i.source, i.external_id): i.status for i in db.scalars(select(Internship))}


def test_every_source_has_a_company_description_and_fits_the_column():
    assert set(IMPORT_COMPANY_DESCRIPTIONS) == set(IMPORT_SOURCES)
    assert all(len(s) <= 10 for s in IMPORT_SOURCES)


@pytest.mark.parametrize("source", IMPORT_SOURCES)
def test_import_update_close_and_reopen(db, source):
    r = run(db, source, [post("a"), post("b", title="BI Intern"), post("c", location="Berlin")], token="Acme")
    assert (r.seen, r.created, dict(r.skipped)) == (3, 2, {"not in India": 1})
    assert db.scalars(select(User.email)).all() == [f"{source}-acme@import.invalid"]
    assert db.scalar(select(Company.description)) == IMPORT_COMPANY_DESCRIPTIONS[source]
    r = run(db, source, [post("a", description="Now with Tableau.")])
    assert (r.created, r.updated, r.closed) == (0, 1, 1)
    assert statuses(db) == {(source, "a"): "open", (source, "b"): "closed"}
    run(db, source, [post("a"), post("b", title="BI Intern")])
    assert set(statuses(db).values()) == {"open"}


def test_unknown_source_is_refused(db):
    with pytest.raises(ValueError):
        run(db, "elsewhere", [post("a")])


def test_sources_share_the_company_but_not_accounts_or_postings(db):
    run(db, "greenhouse", [post("1")])
    run(db, "lever", [post("1", title="BI Intern")], name="ACME corp")  # same token and id, another source
    assert len(db.scalars(select(Company)).all()) == 1 and len(db.scalars(select(User)).all()) == 2
    r = run(db, "lever", [])
    assert r.closed == 1
    assert statuses(db) == {("greenhouse", "1"): "open", ("lever", "1"): "closed"}


def test_a_posting_open_on_another_source_is_a_duplicate(db):
    run(db, "greenhouse", [post("1", title="Data Analyst Intern")])
    r = run(db, "lever", [post("x", title="data-analyst  intern"), post("y", title="BI Intern")], name="acme corp")
    assert (r.created, dict(r.skipped)) == (1, {"duplicate": 1})
    r = run(db, "himalayas", [post("z")], token="beta", name="Beta Ltd")  # same title at another company
    assert r.created == 1
    r = run(db, "greenhouse", [post("1"), post("2")])  # within one source, same titles are different openings
    assert (r.created, r.updated, dict(r.skipped)) == (1, 1, {})


def test_a_duplicate_is_imported_once_the_other_source_closed_it_or_let_it_expire(db):
    run(db, "greenhouse", [post("1")])
    run(db, "greenhouse", [])
    assert run(db, "lever", [post("x")]).created == 1
    # now Lever holds the open one, so Greenhouse does not reopen its copy
    assert run(db, "greenhouse", [post("1")]).skipped["duplicate"] == 1
    db.scalar(select(Internship).where(Internship.source == "lever")).deadline = TODAY.replace(day=1)
    db.commit()
    assert run(db, "greenhouse", [post("1")]).updated == 1


def test_a_posting_that_moves_to_another_account_of_its_source_is_taken_over(db):
    run(db, "himalayas", [post("1")], token="old-slug")
    r = run(db, "himalayas", [post("1")], token="new-slug")
    assert (r.created, r.updated) == (0, 1)
    row = db.scalar(select(Internship))
    assert db.get(User, row.posted_by_id).email == "himalayas-new-slug@import.invalid"
    assert run(db, "himalayas", [], token="old-slug").closed == 0


def test_close_absent_accounts_closes_only_unseen_accounts_of_that_source(db):
    run(db, "himalayas", [post("1")], token="Seen", name="Seen Ltd")
    run(db, "himalayas", [post("2"), post("3", title="BI Intern")], token="gone", name="Gone Ltd")
    run(db, "lever", [post("4")], token="other", name="Other Ltd")
    assert close_absent_accounts(db, "himalayas", {"Seen"}) == 2
    db.commit()
    assert statuses(db) == {("himalayas", "1"): "open", ("himalayas", "2"): "closed",
                            ("himalayas", "3"): "closed", ("lever", "4"): "open"}
    assert close_absent_accounts(db, "himalayas", {"Seen"}) == 0


@pytest.mark.parametrize("source", ["lever", "himalayas"])
def test_placeholder_terms_are_hidden_and_applying_happens_on_the_source_site(f, db, source):
    run(db, source, [post("a", location="India", work_mode="onsite")])  # no city: allowed for imports
    s = f.student(skills=("SQL",))
    item = ok(s.get("/internships", params={"max_duration": 1, "min_stipend": 100000}))["items"][0]
    assert item["source"] == source and item["external_url"] == "https://jobs.example/a"
    assert (item["stipend_monthly"], item["duration_months"], item["deadline"]) == (None, None, None)
    assert ok(s.get(f"/internships/{item['id']}"))["start_date"] is None
    r = s.post(f"/internships/{item['id']}/applications", json={}, params={"source": "search"})
    assert r.status_code == 409 and error_code(r) == "EXTERNAL_POSTING"
    features = load_internship_features(db, ids=[item["id"]])[0]
    assert (features.stipend_known, features.duration_known) == (False, False)


def test_backfill_and_removal_cover_every_source(db):
    for n, source in enumerate(IMPORT_SOURCES):
        run(db, source, [post(str(n))], token=source, name=f"{source} client")
    for i in db.scalars(select(Internship)):
        i.location_text = "Berlin, Germany"
    db.commit()
    count = len(IMPORT_SOURCES)
    assert backfill(db, SkillMatcher(skill_entries(db)))["closed (not in India)"] == count
    r = remove_non_india(db)
    assert (r.checked, r.deleted, r.accounts, r.companies) == (count, count, count, count)


def test_migration_0007_down_and_up_again(db):
    run(db, "greenhouse", [post("1")])
    run(db, "lever", [post("2", title="BI Intern")])
    db.close()
    cfg = Config(os.path.join(os.path.dirname(__file__), "..", "..", "alembic.ini"))
    cfg.attributes["url"] = TEST_DB_URL
    change = text("UPDATE internships SET source = 'lever'")
    try:
        command.downgrade(cfg, "0006")
        with engine.connect() as conn:
            assert conn.execute(text("SELECT source FROM internships")).scalars().all() == ["greenhouse"]
            with pytest.raises(IntegrityError):
                conn.execute(change)
    finally:
        command.upgrade(cfg, "head")
    with engine.begin() as conn:
        assert conn.execute(change).rowcount == 1
        with pytest.raises(IntegrityError):  # an import must link to its source
            conn.execute(text("UPDATE internships SET external_url = NULL"))
        conn.rollback()


def test_the_migrated_database_allows_every_source_the_code_knows():
    with engine.connect() as conn:
        rule = conn.execute(text("SELECT pg_get_constraintdef(oid) FROM pg_constraint "
                                 "WHERE conname = 'ck_internships_source'")).scalar_one()
    assert all(f"'{s}'" in rule for s in ("recruiter", "synthetic", *IMPORT_SOURCES))
