"""The QA environment itself works: site, API, accounts and browser."""


def test_health(api):
    assert api.get("/health").json()["status"] == "ok"


def test_student_sees_recommendations(new_page, make_student):
    page = new_page(make_student())
    page.goto("/student/recommendations")
    page.get_by_role("heading", level=1).wait_for()
    assert page.url.endswith("/student/recommendations")


def test_recruiter_posting_reaches_students(api, make_recruiter, make_student, make_posting):
    posting = make_posting(make_recruiter())
    r = api.get(f"/internships/{posting['id']}", headers=make_student().headers)
    assert r.status_code == 200, r.text
