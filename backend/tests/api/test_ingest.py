"""Importing Greenhouse postings: storage, idempotence, closing, and how imports look to students."""

from sqlalchemy import select

from app.models import Company, Internship, User
from app.services.features import skill_entries
from app.services.ingest_service import import_board
from scripts.backfill_imports import backfill
from recsys.skills import SkillMatcher
from tests.conftest import TODAY
from tests.helpers import error_code, ok


def gh(job_id, title="Data Analyst Intern", content="Work with SQL and Python on dashboards.", location="Remote - India",
       **over):
    return {"id": job_id, "title": title, "absolute_url": f"https://boards.example/jobs/{job_id}",
            "location": {"name": location}, "departments": [], "metadata": None, "application_deadline": None,
            "content": content} | over


def run(db, jobs, token="acme", name="Acme Corp", ttl=30):
    report = import_board(db, token, name, jobs, SkillMatcher(skill_entries(db)), TODAY, ttl)
    db.commit()
    return report


def test_import_creates_open_imported_postings_with_a_link_and_skills(db):
    r = run(db, [gh(1), gh(2, title="Account Executive")])  # the second is not an internship
    assert (r.seen, r.created, r.updated, r.closed) == (1, 1, 0, 0)
    i = db.scalar(select(Internship))
    assert (i.source, i.external_id, i.status, i.is_imported) == ("greenhouse", "1", "open", True)
    assert i.external_url == "https://boards.example/jobs/1" and i.work_mode == "remote" and i.city_id is None
    assert str(i.deadline) == "2027-02-09"  # today + 30 days
    assert {s.skill.name for s in i.skills} >= {"SQL", "Python"}
    owner = db.get(User, i.posted_by_id)
    assert owner.is_active is False and owner.recruiter_profile.company.name == "Acme Corp"


def test_rerun_updates_instead_of_duplicating_and_closes_removed_postings(db):
    run(db, [gh(1), gh(2, title="Backend Intern")])
    r = run(db, [gh(1, content="Now with SQL and Tableau.")])
    assert (r.created, r.updated, r.closed) == (0, 1, 1)
    rows = {i.external_id: i for i in db.scalars(select(Internship))}
    assert len(rows) == 2 and rows["1"].status == "open" and rows["2"].status == "closed"
    assert "Tableau" in rows["1"].description
    r = run(db, [gh(1), gh(2, title="Backend Intern")])  # 2 comes back
    assert db.scalar(select(Internship.status).where(Internship.external_id == "2")) == "open"


def test_postings_that_cannot_be_matched_are_skipped_with_a_reason(db):
    r = run(db, [gh(1, content="We value curiosity and kindness."),  # no recognised skill
                 gh(2, title="Trainer Intern", content="SQL"),  # no category
                 gh(3, content=""),
                 gh(4, application_deadline="2020-01-01T00:00:00Z")])
    assert r.created == 0
    assert dict(r.skipped) == {"no recognised skills": 1, "no matching category": 1, "no description": 1,
                               "deadline passed": 1}


def test_students_see_imports_without_placeholder_terms_and_cannot_apply_here(f, db):
    run(db, [gh(1)])
    s = f.student(skills=("SQL",))
    item = ok(s.get("/internships"))["items"][0]
    assert item["source"] == "greenhouse" and item["external_url"] == "https://boards.example/jobs/1"
    assert (item["stipend_monthly"], item["duration_months"], item["deadline"]) == (None, None, None)
    detail = ok(s.get(f"/internships/{item['id']}"))
    assert detail["start_date"] is None
    r = s.post(f"/internships/{item['id']}/applications", json={}, params={"source": "search"})
    assert r.status_code == 409 and error_code(r) == "EXTERNAL_POSTING"


def test_duration_and_stipend_filters_keep_imports_with_unknown_values(f, db):
    run(db, [gh(1)])
    s = f.student()
    assert ok(s.get("/internships", params={"max_duration": 1}))["total"] == 1
    assert ok(s.get("/internships", params={"min_stipend": 100000}))["total"] == 1
    assert ok(s.get("/internships"))["total"] == 1


def test_high_school_internships_are_skipped_and_an_already_imported_one_is_closed(db):
    r = run(db, [gh(1, title="Backend Intern"), gh(2, title="High School Internship, Backend")])
    assert (r.created, r.skipped["high school"]) == (1, 1)
    assert [i.external_id for i in db.scalars(select(Internship))] == ["1"]
    # a posting imported before the filter existed is closed when the board shows it as a high-school one
    run(db, [gh(3, title="Backend Intern")])
    r = run(db, [gh(3, title="High School Internship, Backend")])
    assert r.closed == 1
    assert db.scalar(select(Internship.status).where(Internship.external_id == "3")) == "closed"


def test_grad_only_posting_is_restricted_and_soft_skills_are_preferred(db):
    run(db, [gh(1, title="PhD Data Analyst Intern", content="SQL and communication. Fun networking events.",
                location="IN - Bangalore, India")])
    i = db.scalar(select(Internship))
    assert [d.name for d in i.eligible_degrees] == ["PhD"] and i.city.name == "Bengaluru"
    assert {s.skill.name: s.importance for s in i.skills} == {"SQL": "required", "Communication": "preferred"}


def test_backfill_applies_the_rules_to_stored_rows_and_is_idempotent(db):
    run(db, [gh(1, title="Data Analyst Intern", location="Bangalore (Hybrid)")])
    i = db.scalar(select(Internship))
    i.title, i.city_id, i.work_mode = "MBA Data Analyst Intern", None, "onsite"
    db.commit()
    matcher = SkillMatcher(skill_entries(db))
    first = backfill(db, matcher)
    db.commit()
    assert (first["degrees"], first["city"], first["work mode"]) == (1, 1, 1)
    assert dict(backfill(db, matcher)) == {"checked": 1}


def test_only_postings_available_in_india_are_imported(db):
    r = run(db, [gh(1, location="Bengaluru, India; London"), gh(2, location="Remote"), gh(3, location="Remote - US"),
                 gh(4, location="Indianapolis, IN"), gh(5, location="Hyderabad, Pakistan; Mumbai"),
                 gh(6, location="Remote", offices=[{"name": "India", "location": None}])])
    assert (r.seen, r.created) == (6, 3) and dict(r.skipped) == {"not in India": 3}
    rows = {i.external_id: i for i in db.scalars(select(Internship))}
    assert set(rows) == {"1", "5", "6"}
    assert rows["1"].city.name == "Bengaluru" and rows["5"].city.name == "Mumbai"  # not Hyderabad
    assert rows["6"].location_text == "Remote; India"


def test_an_imported_posting_that_leaves_india_is_closed(db):
    run(db, [gh(1, location="Pune, India")])
    r = run(db, [gh(1, location="London")])
    assert (r.updated, r.closed, r.skipped["not in India"]) == (0, 1, 1)
    assert db.scalar(select(Internship.status)) == "closed"


def test_a_board_without_accepted_postings_leaves_no_company_or_account(db):
    r = run(db, [gh(1, location="London"), gh(2, title="Trainer Intern")])
    assert r.created == 0 and r.company == "Acme Corp"
    assert db.scalars(select(Company)).all() == [] and db.scalars(select(User)).all() == []


def test_backfill_closes_stored_postings_outside_india(db):
    run(db, [gh(1)])
    db.scalar(select(Internship)).location_text = "Berlin, Germany"
    db.commit()
    matcher = SkillMatcher(skill_entries(db))
    assert dict(backfill(db, matcher)) == {"checked": 1, "closed (not in India)": 1}
    assert dict(backfill(db, matcher)) == {"checked": 1}
