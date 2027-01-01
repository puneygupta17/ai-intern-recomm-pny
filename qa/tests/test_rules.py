"""Business rules BR-01 to BR-09, decisions OI-1 to OI-4 and data integrity, on the running QA site.

Changes are made through the API only. The database is opened READ ONLY, and only the QA database.
"""

from __future__ import annotations

import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta

import env as qa_env
import httpx
import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

UNKNOWN_ID = 30_000  # fits every id column, but no such row exists
HUGE_ID = 999_999_999  # too big for the smallint ids of degrees, branches and categories


# ----------------------------------------------------------------------------- helpers
@pytest.fixture(scope="module")
def db():
    """Read-only engine: PostgreSQL itself refuses any write."""
    engine = create_engine(qa_env.db_url(), connect_args={"options": "-c default_transaction_read_only=on"})
    with engine.connect() as c:
        assert c.scalar(text("SELECT current_database()")) == qa_env.DB_NAME
    yield engine
    engine.dispose()


@pytest.fixture(scope="module")
def recruiter(make_recruiter):
    return make_recruiter()


@pytest.fixture(scope="module")
def student(make_student):
    """For tests that only need an eligible student; each test uses its own posting."""
    return make_student()


@pytest.fixture(scope="module")
def pdf() -> bytes:
    from fpdf import FPDF
    doc = FPDF()
    doc.add_page()
    doc.set_font("Helvetica", size=12)
    doc.multi_cell(0, 8, "Synthetic resume. Skills: Python, Java, SQL, React.")
    return bytes(doc.output())


def scalar(db, sql: str, **params):
    with db.connect() as c:
        return c.scalar(text(sql), params)


def ok(response, status: int = 200):
    assert response.status_code == status, response.text
    return response.json() if response.content else None


def refused(response, status: int, code: str) -> dict:
    assert response.status_code == status, response.text
    assert response.json()["error"]["code"] == code
    return response.json()["error"]


def apply(api, account, posting, status: int = 201):
    return ok(api.post(f"/internships/{posting['id']}/applications", headers=account.headers), status)


def set_status(api, recruiter, application_id, status):
    return api.patch(f"/recruiter/applications/{application_id}/status", headers=recruiter.headers,
                     json={"status": status})


def search(api, account, posting) -> list[dict]:
    """Search results for a posting's (unique) title."""
    return ok(api.get("/internships", headers=account.headers, params={"q": posting["title"]}))["items"]


def recommend(api, account, n: int = 50) -> dict:
    return ok(api.get("/students/me/recommendations", headers=account.headers, params={"n": n}))


def recommended_ids(api, account) -> set[int]:
    return {i["internship"]["id"] for i in recommend(api, account)["items"]}


# ----------------------------------------------------------------------------- BR-01, OI-4
@pytest.mark.tc("TC-070", "TC-015")
def test_br01_one_application_even_after_withdrawing(api, student, recruiter, make_posting):
    posting = make_posting(recruiter)
    application = apply(api, student, posting)
    url = f"/internships/{posting['id']}/applications"
    refused(api.post(url, headers=student.headers), 409, "ALREADY_APPLIED")
    assert ok(api.post(f"/applications/{application['id']}/withdraw", headers=student.headers))["status"] == "withdrawn"
    refused(api.post(url, headers=student.headers), 409, "ALREADY_APPLIED")


@pytest.mark.tc("TC-070")
def test_br01_simultaneous_requests_make_one_application(student, recruiter, make_posting, db):
    posting = make_posting(recruiter)
    url = f"{qa_env.API_URL}/internships/{posting['id']}/applications"
    with ThreadPoolExecutor(8) as pool:
        codes = list(pool.map(lambda _: httpx.post(url, headers=student.headers, timeout=30).status_code, range(8)))
    assert sorted(codes) == [201] + [409] * 7
    assert scalar(db, "SELECT count(*) FROM applications WHERE internship_id = :i", i=posting["id"]) == 1


@pytest.mark.tc("TC-015")
def test_oi4_withdraw_only_before_shortlisting(api, student, recruiter, make_posting):
    early, late = (apply(api, student, make_posting(recruiter)) for _ in range(2))
    for application in (early, late):
        ok(set_status(api, recruiter, application["id"], "under_review"))
    ok(set_status(api, recruiter, late["id"], "shortlisted"))
    ok(api.post(f"/applications/{early['id']}/withdraw", headers=student.headers))
    refused(api.post(f"/applications/{late['id']}/withdraw", headers=student.headers), 409, "INVALID_TRANSITION")


# ----------------------------------------------------------------------------- BR-02, OI-1
@pytest.mark.tc("TC-071", "TC-011", "TC-035")
def test_br02_oi1_ineligible_is_labelled_never_recommended_and_cannot_be_applied_to(
        api, student, recruiter, make_posting):
    posting = make_posting(recruiter, min_cgpa=10)
    [found] = search(api, student, posting)
    assert found["eligibility"]["eligible"] is False
    assert [r["rule"] for r in found["eligibility"]["reasons"]] == ["CGPA"]
    assert found["eligibility"]["reasons"][0]["message"]
    assert posting["id"] not in recommended_ids(api, student)
    error = refused(api.post(f"/internships/{posting['id']}/applications", headers=student.headers),
                    403, "NOT_ELIGIBLE")
    assert [r["rule"] for r in error["details"]] == ["CGPA"]


@pytest.mark.tc("TC-071")
def test_br02_closed_posting_takes_no_applications(api, student, recruiter, make_posting):
    posting = make_posting(recruiter)
    ok(api.post(f"/recruiter/internships/{posting['id']}/close", headers=recruiter.headers))
    refused(api.post(f"/internships/{posting['id']}/applications", headers=student.headers),
            409, "INTERNSHIP_CLOSED")


@pytest.mark.tc("TC-071", "TC-035")
def test_br02_expired_posting_is_hidden_and_refused(api, student, recruiter, make_posting, db):
    """The API refuses past deadlines, so no expired posting can be made here. Instead: a posting that ends today
    is open today over the API, and the app's own code, given tomorrow's date, hides it and refuses to apply."""
    from app.core.clock import today
    from app.core.errors import Conflict
    from app.models import User
    from app.services import application_service, internship_service
    from app.services.features import load_internship_features
    from sqlalchemy import select

    now, tomorrow = today(), today() + timedelta(days=1)
    posting = make_posting(recruiter, deadline=str(now))
    assert [i["id"] for i in search(api, student, posting)] == [posting["id"]]

    # apply() locks the student's row, which a read-only transaction refuses; nothing is committed here.
    writable = create_engine(qa_env.db_url())
    with Session(writable) as session:
        def found(on: date) -> list[int]:
            query = internship_service.search_query(on, posting["title"], None, None, None, None, None, None, "newest")
            return list(session.scalars(query))

        def candidates(on: date) -> set[int]:  # what the recommender is given
            rows = load_internship_features(session, where=internship_service.visible_condition(on))
            return {i.internship_id for i in rows}

        assert found(now) == [posting["id"]] and posting["id"] in candidates(now)
        assert found(tomorrow) == [] and posting["id"] not in candidates(tomorrow)
        user = session.scalar(select(User).where(User.id == student.user["id"]))
        with pytest.raises(Conflict) as refusal:
            application_service.apply(session, None, user, posting["id"], None, "direct", tomorrow)
        assert refusal.value.code == "INTERNSHIP_CLOSED"
        session.rollback()
    writable.dispose()
    apply(api, student, posting)  # the deadline day itself is allowed


# ----------------------------------------------------------------------------- BR-03, BR-04
@pytest.mark.tc("TC-072", "TC-019")
def test_br03_pending_recruiter_cannot_post(api, make_recruiter):
    pending = make_recruiter(approved=False)
    refused(api.get("/recruiter/internships", headers=pending.headers), 403, "RECRUITER_NOT_APPROVED")
    assert api.post("/recruiter/internships", headers=pending.headers, json={}).status_code == 403


@pytest.mark.tc("TC-072", "TC-034")
def test_br03_students_see_a_posting_only_while_it_is_approved_and_open(
        api, admin, student, recruiter, make_posting):
    def visible(posting) -> tuple[bool, bool]:
        return bool(search(api, student, posting)), posting["id"] in recommended_ids(api, student)

    def moderate(posting, action, **body):
        ok(api.post(f"/admin/internships/{posting['id']}/{action}", headers=admin.headers, json=body))

    pending, rejected = make_posting(recruiter, approve=False), make_posting(recruiter, approve=False)
    moderate(rejected, "reject", reason="QA: rejected on purpose")
    for posting in (pending, rejected):
        assert visible(posting) == (False, False)
        assert api.get(f"/internships/{posting['id']}", headers=student.headers).status_code == 404
        assert api.post(f"/internships/{posting['id']}/applications", headers=student.headers).status_code == 404
    moderate(pending, "approve")
    assert search(api, student, pending)
    moderate(pending, "unpublish", reason="QA: unpublished on purpose")
    assert visible(pending) == (False, False)


@pytest.mark.tc("TC-073", "TC-026")
def test_br04_other_recruiters_applicants_are_404(api, student, recruiter, make_recruiter, make_posting):
    posting = make_posting(recruiter)
    application = apply(api, student, posting)
    other = make_recruiter()
    for path in (f"/recruiter/internships/{posting['id']}/applicants", f"/recruiter/applications/{application['id']}",
                 f"/recruiter/applications/{application['id']}/resume"):
        refused(api.get(path, headers=other.headers), 404, "NOT_FOUND")
    refused(set_status(api, other, application["id"], "rejected"), 404, "NOT_FOUND")
    applicants = ok(api.get(f"/recruiter/internships/{posting['id']}/applicants", headers=recruiter.headers))
    assert [(a["application_id"], a["status"]) for a in applicants["items"]] == [(application["id"], "applied")]


# ----------------------------------------------------------------------------- BR-05, BR-09, OI-3
ALLOWED = {"applied": {"under_review", "rejected"}, "under_review": {"shortlisted", "rejected"},
           "shortlisted": {"selected", "rejected"}, "selected": set(), "rejected": set()}


@pytest.mark.tc("TC-074", "TC-027")
@pytest.mark.parametrize("path", [["under_review", "shortlisted", "selected"], ["rejected"],
                                  ["under_review", "rejected"], ["under_review", "shortlisted", "rejected"]],
                         ids="-".join)
def test_br05_only_the_listed_status_changes_work(api, make_student, recruiter, make_posting, path):
    student = make_student()
    application = apply(api, student, make_posting(recruiter))
    current = "applied"
    for step in [*path, None]:
        for target in {"under_review", "shortlisted", "selected", "rejected"} - ALLOWED[current]:
            error = refused(set_status(api, recruiter, application["id"], target), 409, "INVALID_TRANSITION")
            assert set(error["details"]["allowed"]) == ALLOWED[current]
        if step:
            assert ok(set_status(api, recruiter, application["id"], step))["status"] == step
            current = step
    [mine] = ok(api.get("/students/me/applications", headers=student.headers))["items"]
    assert [h["to_status"] for h in mine["history"]] == ["applied", *path]


@pytest.mark.tc("TC-078", "TC-023")
def test_br09_applications_live_on_after_closing(api, student, recruiter, make_posting):
    posting = make_posting(recruiter)
    application = apply(api, student, posting)
    ok(api.post(f"/recruiter/internships/{posting['id']}/close", headers=recruiter.headers))
    url = f"/recruiter/applications/{application['id']}"
    assert ok(api.get(url, headers=recruiter.headers))["status"] == "applied"
    assert ok(set_status(api, recruiter, application["id"], "under_review"))["status"] == "under_review"


@pytest.mark.tc("TC-022")
def test_oi3_editing_an_open_posting_is_live_at_once(api, student, recruiter, make_posting):
    posting = make_posting(recruiter)
    title = f"QA Edited {uuid.uuid4().hex[:8]}"
    edited = ok(api.patch(f"/recruiter/internships/{posting['id']}", headers=recruiter.headers, json={"title": title}))
    assert edited["status"] == "open"
    assert [i["id"] for i in search(api, student, edited)] == [posting["id"]]


# ----------------------------------------------------------------------------- BR-06, BR-07, BR-08
@pytest.mark.tc("TC-075", "TC-007")
def test_br06_resume_skills_wait_for_confirmation(api, make_student, pdf):
    student = make_student(complete=False)

    def skills() -> list[tuple[int, str]]:
        profile = ok(api.get("/students/me/profile", headers=student.headers))
        return [(s["skill"]["id"], s["source"]) for s in profile["skills"]]

    upload = ok(api.post("/students/me/resume", headers=student.headers,
                         files={"file": ("resume.pdf", pdf, "application/pdf")}), 201)
    extracted = [s["id"] for s in upload["extracted_skills"]]
    assert len(extracted) >= 2
    assert skills() == []
    ok(api.post("/students/me/resume/confirm", headers=student.headers, json={"skill_ids": extracted[:1]}))
    assert skills() == [(extracted[0], "resume")]


@pytest.mark.tc("TC-076", "TC-028")
def test_br07_no_admin_through_the_public_api(api, db):
    email = f"qa-admin-{uuid.uuid4().hex[:10]}@qa.example"
    body = {"role": "admin", "full_name": "QA", "email": email, "password": qa_env.password()}
    refused(api.post("/auth/register", json=body), 422, "VALIDATION_ERROR")
    assert scalar(db, "SELECT count(*) FROM users WHERE email = :e", e=email) == 0


@pytest.mark.tc("TC-077", "TC-003")
def test_br08_cgpa_has_two_decimals_between_0_and_10(api, make_student):
    student = make_student(complete=False)

    def put(cgpa):
        return api.put("/students/me/profile", headers=student.headers, json={"cgpa": cgpa})

    for sent, stored in ((8.125, 8.13), (8.124, 8.12), (7.255, 7.26), (0, 0), (10, 10)):
        assert ok(put(sent))["cgpa"] == stored
    for bad in (10.01, -0.01):
        refused(put(bad), 422, "VALIDATION_ERROR")
    assert ok(api.get("/students/me/profile", headers=student.headers))["cgpa"] == 10


# ----------------------------------------------------------------------------- recommendations
@pytest.fixture(scope="module")
def active_student(api, make_student):
    """A student past the cold start: six saved internships, so behaviour counts in the score too."""
    account = make_student()
    for item in recommend(api, account, 6)["items"]:
        ok(api.put(f"/internships/{item['internship']['id']}/save", headers=account.headers), 204)
    return account


@pytest.mark.tc("TC-008", "TC-035")
def test_recommendations_are_sorted_eligible_and_within_the_limit(api, active_student):
    for n in (1, 5, 20):
        items = recommend(api, active_student, n)["items"]
        assert len(items) == n
        assert [i["rank"] for i in items] == list(range(1, n + 1))
        scores = [i["score"] for i in items]
        assert scores == sorted(scores, reverse=True) and 0 <= scores[-1] <= scores[0] <= 1
    for item in items:
        detail = ok(api.get(f"/internships/{item['internship']['id']}", headers=active_student.headers))
        assert detail["eligibility"] == {"eligible": True, "reasons": []}
    for bad in (0, 51):
        assert api.get("/students/me/recommendations", headers=active_student.headers,
                       params={"n": bad}).status_code == 422


@pytest.mark.tc("TC-038")
def test_scores_equal_the_sum_of_contributions(api, active_student, student):
    for account in (active_student, student):
        for item in recommend(api, account)["items"]:
            why = item["explanation"]
            # every number is rounded to 4 decimals, so allow half a unit for each of them
            assert sum(why["contributions"].values()) == pytest.approx(item["score"], abs=0.0003)
            assert sum(why["weights"].values()) == pytest.approx(1, abs=0.0003)
            for name, value in why["contributions"].items():
                expected = why["weights"][name] * (why["components"][name] or 0)
                assert value == pytest.approx(expected, abs=0.0002), name


def test_recommendations_are_deterministic(api, active_student, db):
    """Same data, same list. Other suites may publish postings meanwhile; then the comparison is repeated."""
    state = "SELECT md5(string_agg(id || status || updated_at, ',' ORDER BY id)) FROM internships"
    for _ in range(10):
        before = scalar(db, state)
        first, second = (recommend(api, active_student) for _ in range(2))
        if scalar(db, state) == before:
            break
    else:
        pytest.fail("the postings changed during all 10 attempts; run this suite on its own")
    assert first["items"] and first["items"] == second["items"]
    assert first["model_version"] == second["model_version"]


# ----------------------------------------------------------------------------- OI-2: account deletion
@pytest.mark.tc("TC-017", "TC-056")
def test_oi2_deleting_the_account_removes_every_row(api, make_student, recruiter, make_posting, pdf, db):
    student = make_student()
    user_id, headers = student.user["id"], student.headers
    applied, other = make_posting(recruiter), make_posting(recruiter)
    application = apply(api, student, applied)
    ok(api.put(f"/internships/{other['id']}/save", headers=headers), 204)
    ok(api.post("/students/me/resume", headers=headers, files={"file": ("r.pdf", pdf, "application/pdf")}), 201)
    recommend(api, student)

    with db.connect() as c:  # every table with a column that holds the student's id
        columns = c.execute(text("SELECT table_name, column_name FROM information_schema.columns WHERE table_schema = "
                                 "'public' AND column_name IN ('student_id', 'user_id', 'changed_by')")).all()
        resume_id = c.scalar(text("SELECT id FROM resumes WHERE student_id = :u"), {"u": user_id})
        log_ids = list(c.scalars(text("SELECT id FROM recommendation_logs WHERE student_id = :u"), {"u": user_id}))

    def rows() -> dict[str, int]:
        found = {t: scalar(db, f"SELECT count(*) FROM {t} WHERE {col} = :u", u=user_id) for t, col in columns}
        found["users"] = scalar(db, "SELECT count(*) FROM users WHERE id = :u", u=user_id)
        found["history"] = scalar(db, "SELECT count(*) FROM application_status_history WHERE application_id = :a",
                                  a=application["id"])
        found["resume_files"] = scalar(db, "SELECT count(*) FROM resume_files WHERE resume_id = :r", r=resume_id)
        found["log_items"] = scalar(db, "SELECT count(*) FROM recommendation_log_items WHERE log_id = ANY(:l)",
                                    l=log_ids)
        return {table: n for table, n in found.items() if n}

    assert {"users", "student_profiles", "student_skills", "applications", "history", "saved_internships",
            "interactions", "resumes", "resume_files", "recommendation_logs", "log_items"} <= set(rows())
    assert api.post("/students/me/delete-account", headers=headers, json={"password": "wrong-pass"}).status_code == 401
    ok(api.post("/students/me/delete-account", headers=headers, json={"password": student.password}), 204)
    assert rows() == {}
    assert api.get("/auth/me", headers=headers).status_code == 401
    login = api.post("/auth/login", json={"email": student.email, "password": student.password})
    assert login.status_code == 401
    applicants = ok(api.get(f"/recruiter/internships/{applied['id']}/applicants", headers=recruiter.headers))
    assert applicants["total"] == 0


# ----------------------------------------------------------------------------- TC-051: never partly saved
@pytest.mark.tc("TC-051")
@pytest.mark.parametrize("path, valid, invalid", [
    ("profile", {"institution": "Changed", "year_of_study": 1, "cgpa": 1.0}, {"branch_id": UNKNOWN_ID}),
    ("skills", {}, {"skills": [{"skill_id": UNKNOWN_ID}]}),
    ("preferences", {"interest_category_ids": [], "work_mode": "remote", "min_stipend": 5},
     {"preferred_city_ids": [UNKNOWN_ID]}),
], ids=["profile", "skills", "preferences"])
def test_invalid_profile_update_changes_nothing(api, student, path, valid, invalid):
    before = ok(api.get("/students/me/profile", headers=student.headers))
    body = {**valid, **invalid}
    if path == "skills":  # one valid change first, then the unknown skill
        body["skills"] = [{"skill_id": before["skills"][0]["skill"]["id"], "proficiency": None}, *body["skills"]]
    refused(api.put(f"/students/me/{path}", headers=student.headers, json=body), 422, "VALIDATION_ERROR")
    assert ok(api.get("/students/me/profile", headers=student.headers)) == before


@pytest.mark.tc("TC-051")
@pytest.mark.parametrize("field", ["required_skill_ids", "eligible_degree_ids", "eligible_branch_ids"])
def test_posting_with_one_invalid_id_is_not_saved(api, make_recruiter, make_posting, options, db, field):
    recruiter = make_recruiter()
    posting = make_posting(recruiter)
    url = f"/recruiter/internships/{posting['id']}"
    before = ok(api.get(url, headers=recruiter.headers))
    change = {"title": "Changed title", "stipend_monthly": 1, "eligible_years": [1],
              "eligible_degree_ids": [options["degrees"][0]["id"]], field: [UNKNOWN_ID]}
    refused(api.patch(url, headers=recruiter.headers, json=change), 422, "VALIDATION_ERROR")
    assert ok(api.get(url, headers=recruiter.headers)) == before

    new = {"title": "QA never saved", "description": before["description"], "category_id": before["category"]["id"],
           "work_mode": "remote", "stipend_monthly": 1, "duration_months": 1, "start_date": before["start_date"],
           "deadline": before["deadline"], "required_skill_ids": [before["required_skills"][0]["id"]],
           field: [UNKNOWN_ID]}
    refused(api.post("/recruiter/internships", headers=recruiter.headers, json=new), 422, "VALIDATION_ERROR")
    assert scalar(db, "SELECT count(*) FROM internships WHERE posted_by_id = :u", u=recruiter.user["id"]) == 1


@pytest.mark.tc("TC-051", "TC-064")
@pytest.mark.parametrize("path, body", [
    ("profile", {"institution": "Changed", "degree_id": HUGE_ID}),
    ("profile", {"institution": "Changed", "branch_id": HUGE_ID}),
    ("preferences", {"min_stipend": 5, "interest_category_ids": [HUGE_ID]}),
], ids=["degree", "branch", "category"])
def test_huge_id_is_a_422_and_changes_nothing(api, student, path, body):
    before = ok(api.get("/students/me/profile", headers=student.headers))
    # its own connection, because the server drops the connection after an unhandled error
    response = httpx.put(f"{qa_env.API_URL}/students/me/{path}", headers=student.headers, json=body, timeout=30)
    assert ok(api.get("/students/me/profile", headers=student.headers)) == before
    refused(response, 422, "VALIDATION_ERROR")


# ----------------------------------------------------------------------------- data integrity (whole QA database)
def test_no_orphan_rows(db):
    """Every foreign key of every table points to an existing row."""
    foreign_keys = text("""
        SELECT k.conrelid::regclass::text, a.attname, k.confrelid::regclass::text, f.attname
        FROM pg_constraint k
        JOIN pg_attribute a ON a.attrelid = k.conrelid AND a.attnum = k.conkey[1]
        JOIN pg_attribute f ON f.attrelid = k.confrelid AND f.attnum = k.confkey[1]
        WHERE k.contype = 'f' AND k.connamespace = 'public'::regnamespace""")
    with db.connect() as c:
        keys = c.execute(foreign_keys).all()
        assert len(keys) > 30
        orphans = {f"{table}.{col}": n for table, col, parent, pcol in keys if (n := c.scalar(text(
            f"SELECT count(*) FROM {table} t WHERE t.{col} IS NOT NULL "
            f"AND NOT EXISTS (SELECT 1 FROM {parent} p WHERE p.{pcol} = t.{col})")))}
    assert orphans == {}


@pytest.mark.parametrize("sql", [
    pytest.param("SELECT a.id FROM applications a JOIN internships i ON i.id = a.internship_id "
                 "WHERE i.approved_at IS NULL OR i.status NOT IN ('open', 'closed')", id="application-on-never-open"),
    pytest.param("SELECT student_id FROM applications GROUP BY student_id, internship_id HAVING count(*) > 1",
                 id="duplicate-application"),
    pytest.param("SELECT a.id FROM applications a WHERE a.status IS DISTINCT FROM (SELECT h.to_status FROM "
                 "application_status_history h WHERE h.application_id = a.id ORDER BY h.id DESC LIMIT 1)",
                 id="status-differs-from-history"),
    pytest.param("SELECT i.id FROM internships i JOIN recruiter_profiles r ON r.user_id = i.posted_by_id "
                 "WHERE i.status = 'open' AND r.approval_status <> 'approved'", id="open-posting-of-unapproved"),
    pytest.param("SELECT u.id FROM users u LEFT JOIN student_profiles s ON s.user_id = u.id "
                 "LEFT JOIN recruiter_profiles r ON r.user_id = u.id WHERE (u.role = 'student') <> "
                 "(s.user_id IS NOT NULL) OR (u.role = 'recruiter') <> (r.user_id IS NOT NULL)",
                 id="profile-does-not-match-role"),
])
def test_no_row_breaks_the_rules(db, sql):
    with db.connect() as c:
        assert list(c.scalars(text(sql))) == []
