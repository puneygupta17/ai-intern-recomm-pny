"""scripts/remove_non_india.py: what it deletes, and above all what it must never delete."""

import sys

from sqlalchemy import select

from app.models import (Application, Company, Internship, InternshipSkill, RecruiterProfile, SavedInternship, User)
from scripts import remove_non_india as script
from scripts.remove_non_india import remove_non_india
from tests.api.test_ingest import gh, run


def names(db):
    db.expire_all()
    return set(db.scalars(select(Company.name)))


def stored(db, *locations, token="acme", name="Acme Corp"):
    """Postings imported before the India rule: accepted as Indian, then given another location."""
    base = sum(map(ord, token)) * 100
    run(db, [gh(base + n) for n in range(len(locations))], token=token, name=name)
    rows = db.scalars(select(Internship).where(Internship.external_id.like(f"{base // 100}%"))
                      .order_by(Internship.id)).all()
    for row, location in zip(rows, locations, strict=True):
        row.location_text = location
    db.commit()
    return [r.id for r in rows]


def test_deletes_foreign_postings_and_empty_import_accounts_and_companies(db):
    keep, *_ = stored(db, "Bangalore", "Indianapolis, IN", None)
    stored(db, "London", token="other", name="Other Ltd")
    r = remove_non_india(db)
    db.commit()
    assert (r.checked, r.kept, r.deleted, r.accounts, r.companies) == (4, 1, 3, 1, 1)
    assert db.scalars(select(Internship.id)).all() == [keep]
    assert set(db.scalars(select(InternshipSkill.internship_id))) == {keep}
    assert names(db) == {"Acme Corp"}
    assert db.scalars(select(User.email)).all() == ["greenhouse-acme@import.invalid"]
    again = remove_non_india(db)
    assert (again.checked, again.kept, again.deleted, again.accounts, again.companies) == (1, 1, 0, 0, 0)


def test_real_accounts_companies_and_recruiter_postings_stay(f, db):
    stored(db, "London")
    recruiter = f.recruiter(company="Acme Corp")  # a real recruiter of a company that was also imported
    own = f.posting(recruiter)
    row = db.get(Internship, own["id"])
    row.location_text = "London"  # even so: the script only judges imported postings
    idle = f.recruiter(company="Idle Ltd")
    idle_user = db.get(User, idle.id)
    idle_user.is_active = False  # deactivated by an admin, owns nothing
    db.commit()
    r = remove_non_india(db)
    db.commit()
    assert (r.deleted, r.accounts, r.companies) == (1, 1, 0)
    assert db.scalars(select(Internship.id)).all() == [own["id"]]
    assert names(db) == {"Acme Corp", "Idle Ltd"}
    assert set(db.scalars(select(RecruiterProfile.user_id))) == {recruiter.id, idle.id}


def test_a_posting_with_applications_is_closed_and_reported_not_deleted(f, db):
    applied, saved = stored(db, "London", "Paris")
    student = f.student()
    db.add(Application(student_id=student.id, internship_id=applied))
    db.add(SavedInternship(student_id=student.id, internship_id=saved))
    db.commit()
    r = remove_non_india(db)
    db.commit()
    assert (r.deleted, r.saved_entries, r.with_applications) == (1, 1, [applied])
    assert (r.accounts, r.companies) == (0, 0)  # the account still owns the closed posting
    assert db.scalars(select(Application.internship_id)).all() == [applied]
    assert db.get(Internship, applied).status == "closed" and db.get(User, student.id) is not None
    assert any(f"internship {applied}" in line for line in r.lines())


def test_dry_run_changes_nothing_and_the_real_run_commits(db, monkeypatch, capsys):
    stored(db, "London")
    monkeypatch.setattr(sys, "argv", ["remove_non_india.py", "--dry-run"])
    assert script.main() == 0
    out = capsys.readouterr().out
    assert "not in India, deleted: 1" in out and "nothing deleted" in out
    assert len(db.scalars(select(Internship)).all()) == 1 and names(db) == {"Acme Corp"}
    db.commit()
    monkeypatch.setattr(sys, "argv", ["remove_non_india.py", "--yes"])
    assert script.main() == 0
    assert db.scalars(select(Internship.id)).all() == [] and names(db) == set()
