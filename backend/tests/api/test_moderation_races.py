"""Parallel requests (break test C4, H8, H9, M9). Each test slows the step between "read" and "write", so that
both requests are inside it at the same moment: without the row locks they would both succeed or fail with 500."""

import time
from concurrent.futures import ThreadPoolExecutor

from sqlalchemy import delete, func, select

from app.db.session import SessionLocal
from app.models import Application, ApplicationStatusHistory, User
from app.services import admin_service, application_service, profile_service, skill_service
from tests.helpers import PASSWORD, error_code, ok, skill_id

PAUSE = 0.4


def slowed(monkeypatch, module, name, before=False):
    real = getattr(module, name)

    def slow(*args, **kwargs):
        if before:
            time.sleep(PAUSE)
        result = real(*args, **kwargs)
        if not before:
            time.sleep(PAUSE)
        return result
    monkeypatch.setattr(module, name, slow)


def together(*calls, gap=0.0):
    with ThreadPoolExecutor(len(calls)) as pool:
        futures = []
        for call in calls:
            futures.append(pool.submit(call))
            time.sleep(gap)
        return [x.result() for x in futures]


def applied(f):
    recruiter, student = f.recruiter(), f.student()
    posting = f.posting(recruiter)
    application = ok(student.post(f"/internships/{posting['id']}/applications"), 201)
    return recruiter, student, application


def history_of(db, application_id):
    return db.scalars(select(ApplicationStatusHistory.from_status)
                      .where(ApplicationStatusHistory.application_id == application_id)).all()


def test_c4_withdraw_and_reject_cannot_both_apply(f, db, monkeypatch):
    recruiter, student, application = applied(f)
    slowed(monkeypatch, application_service, "transition", before=True)
    results = together(
        lambda: student.post(f"/applications/{application['id']}/withdraw"),
        lambda: recruiter.patch(f"/recruiter/applications/{application['id']}/status", json={"status": "rejected"}))
    assert sorted(r.status_code for r in results) == [200, 409]
    assert len(history_of(db, application["id"])) == 2  # applied + one change


def test_c4_two_status_changes_never_start_from_the_same_status(f, db, monkeypatch):
    recruiter, _, application = applied(f)
    path = f"/recruiter/applications/{application['id']}/status"
    ok(recruiter.patch(path, json={"status": "under_review"}))
    slowed(monkeypatch, application_service, "transition", before=True)
    together(lambda: recruiter.patch(path, json={"status": "shortlisted"}),
             lambda: recruiter.patch(path, json={"status": "rejected"}))
    # "rejected" is also allowed after "shortlisted", so it may follow; it can never run beside it
    starts = history_of(db, application["id"])
    assert len(starts) == len(set(starts))
    final = db.scalar(select(Application.status).where(Application.id == application["id"]))
    assert final in ("shortlisted", "rejected")


def test_h8_parallel_recruiter_approve_and_reject(f, monkeypatch):
    admin = f.admin()
    r = f.recruiter(approved=False)
    slowed(monkeypatch, admin_service, "_now")
    results = together(lambda: admin.post(f"/admin/recruiters/{r.id}/approve"),
                       lambda: admin.post(f"/admin/recruiters/{r.id}/reject", json={"reason": "No"}))
    assert sorted(x.status_code for x in results) == [200, 409]


def test_h8_parallel_posting_approve_and_reject(f, monkeypatch):
    admin = f.admin()
    p = f.posting(approve=False)
    slowed(monkeypatch, admin_service, "_posting")
    results = together(lambda: admin.post(f"/admin/internships/{p['id']}/approve"),
                       lambda: admin.post(f"/admin/internships/{p['id']}/reject", json={"reason": "Duplicate"}))
    assert sorted(x.status_code for x in results) == [200, 409]


def test_h9_double_submit_of_skills_and_preferences(f, monkeypatch):
    s = f.student(skills=())
    slowed(monkeypatch, profile_service, "require_skills")
    body = {"skills": [{"skill_id": skill_id("Python")}]}
    results = together(*[lambda: s.put("/students/me/skills", json=body)] * 2)
    assert [x.status_code for x in results] == [200, 200]

    slowed(monkeypatch, profile_service, "require_rows")
    prefs = {"interest_category_ids": [1], "preferred_city_ids": [1]}
    results = together(*[lambda: s.put("/students/me/preferences", json=prefs)] * 2)
    assert [x.status_code for x in results] == [200, 200]


def test_h9_parallel_admin_skill_create(f, monkeypatch):
    admin = f.admin()
    slowed(monkeypatch, skill_service, "_check_alias")  # the first request has inserted but not committed
    body = {"name": "Zig Language", "skill_type": "language", "aliases": ["Ziglang"]}
    results = together(*[lambda: admin.post("/admin/skills", json=body)] * 2, gap=PAUSE / 4)
    assert sorted(x.status_code for x in results) == [201, 409]


def test_h9_parallel_skills_cannot_share_a_spelling(f, monkeypatch):
    """No unique index covers "Zed Lang" against "ZedLang": only the dictionary lock does."""
    admin = f.admin()
    slowed(monkeypatch, skill_service, "_check_alias")
    first = {"name": "Zig Language", "skill_type": "language", "aliases": ["Zed Lang"]}
    second = {"name": "Odin Language", "skill_type": "language", "aliases": ["ZedLang"]}
    results = together(lambda: admin.post("/admin/skills", json=first),
                       lambda: admin.post("/admin/skills", json=second), gap=PAUSE / 4)
    assert [x.status_code for x in results] == [201, 409]


def test_m9_account_deletion_waits_for_an_application_in_progress(f, db, monkeypatch):
    student = f.student()
    posting = f.posting()
    slowed(monkeypatch, application_service, "load_profile")
    apply, delete = together(
        lambda: student.post(f"/internships/{posting['id']}/applications"),
        lambda: student.post("/students/me/delete-account", json={"password": PASSWORD}), gap=PAUSE / 4)
    assert (apply.status_code, delete.status_code) == (201, 204), apply.text
    assert db.scalar(select(func.count()).select_from(Application)) == 0


def test_m9_write_racing_an_account_deletion_is_401_not_500(f):
    student = f.student()
    p = f.posting()
    with SessionLocal() as deletion:
        deletion.execute(delete(User).where(User.id == student.id))  # not committed yet
        with ThreadPoolExecutor(1) as pool:
            save = pool.submit(lambda: student.put(f"/internships/{p['id']}/save"))
            time.sleep(PAUSE)
            deletion.commit()
            response = save.result()
    assert response.status_code == 401 and error_code(response) == "UNAUTHENTICATED", response.text
