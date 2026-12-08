"""Applications: FR-S-14, FR-S-15, FR-R-08 to FR-R-10, BR-01, BR-02, BR-04, BR-05, BR-09, OI-4, NFR-11."""

from datetime import timedelta

from sqlalchemy import select, update

from app.models import ApplicationStatusHistory, Interaction, Internship
from tests.conftest import TODAY
from tests.helpers import error_code, make_pdf, ok


def apply(student, posting_id, **body):
    return student.post(f"/internships/{posting_id}/applications", json=body, params={"source": "recommendation"})


def test_apply_creates_application_history_and_interaction(f, db):
    s = f.student()
    p = f.posting()
    a = ok(apply(s, p["id"], cover_note="  I like APIs.  "), 201)
    assert a["status"] == "applied" and a["cover_note"] == "I like APIs." and a["internship"]["id"] == p["id"]
    assert [(h["from_status"], h["to_status"]) for h in a["history"]] == [(None, "applied")]
    events = db.scalars(select(Interaction).where(Interaction.type == "apply")).all()
    assert len(events) == 1 and events[0].source == "recommendation"
    d = ok(s.get(f"/internships/{p['id']}"))
    assert d["applied"] and d["application_id"] == a["id"]
    assert [r["rule"] for r in d["eligibility"]["reasons"]] == ["APPLIED"]


def test_apply_twice_is_409_already_applied_br01(f):
    s = f.student()
    p = f.posting()
    ok(apply(s, p["id"]), 201)
    r = apply(s, p["id"])
    assert r.status_code == 409 and error_code(r) == "ALREADY_APPLIED"
    a = ok(s.get("/students/me/applications"))["items"][0]
    ok(s.post(f"/applications/{a['id']}/withdraw"))
    assert error_code(apply(s, p["id"])) == "ALREADY_APPLIED"  # a withdrawn application can't be resubmitted


def test_apply_when_ineligible_is_403_with_reasons_br02(f):
    s = f.student(branch_id=4, year=1)
    p = f.posting(eligible_branch_ids=[1, 2], eligible_years=[3, 4])
    r = apply(s, p["id"])
    assert r.status_code == 403 and error_code(r) == "NOT_ELIGIBLE"
    assert {d["rule"] for d in r.json()["error"]["details"]} == {"BRANCH", "YEAR"}


def test_missing_profile_field_fails_a_restricting_rule_d16(f):
    s = f.student(cgpa=None)
    p = f.posting(min_cgpa=6.0)
    assert {d["rule"] for d in apply(s, p["id"]).json()["error"]["details"]} == {"CGPA"}


def test_apply_to_closed_or_expired_posting_is_409(f, db):
    s = f.student()
    r = f.recruiter()
    closed = f.posting(r)
    ok(r.post(f"/recruiter/internships/{closed['id']}/close"))
    assert error_code(apply(s, closed["id"])) == "INTERNSHIP_CLOSED"
    expired = f.posting(r)
    db.execute(update(Internship).where(Internship.id == expired["id"]).values(deadline=TODAY - timedelta(days=1)))
    db.commit()
    assert error_code(apply(s, expired["id"])) == "INTERNSHIP_CLOSED"
    assert apply(s, f.posting(r, approve=False)["id"]).status_code == 404


def test_deadline_day_itself_is_still_open(f, db):
    s = f.student()
    p = f.posting()
    db.execute(update(Internship).where(Internship.id == p["id"]).values(deadline=TODAY))
    db.commit()
    ok(apply(s, p["id"]), 201)


def test_my_applications_list_and_filter(f):
    s = f.student()
    a1 = ok(apply(s, f.posting(title="First")["id"]), 201)
    ok(apply(s, f.posting(title="Second")["id"]), 201)
    ok(s.post(f"/applications/{a1['id']}/withdraw"))
    page = ok(s.get("/students/me/applications"))
    assert page["total"] == 2 and [a["internship"]["title"] for a in page["items"]] == ["Second", "First"]
    withdrawn = ok(s.get("/students/me/applications", params={"status": "withdrawn"}))
    assert [a["id"] for a in withdrawn["items"]] == [a1["id"]]


def test_withdraw_only_before_shortlisting_oi4(f):
    s = f.student()
    r = f.recruiter()
    a = ok(apply(s, f.posting(r)["id"]), 201)
    ok(r.patch(f"/recruiter/applications/{a['id']}/status", json={"status": "under_review"}))
    ok(r.patch(f"/recruiter/applications/{a['id']}/status", json={"status": "shortlisted"}))
    resp = s.post(f"/applications/{a['id']}/withdraw")
    assert resp.status_code == 409 and error_code(resp) == "INVALID_TRANSITION"
    assert resp.json()["error"]["details"] == {"allowed": []}


def test_withdraw_someone_elses_application_is_404(f):
    a = ok(apply(f.student(), f.posting()["id"]), 201)
    assert f.student().post(f"/applications/{a['id']}/withdraw").status_code == 404


def test_recruiter_status_flow_and_history(f, db):
    s = f.student()
    r = f.recruiter()
    a = ok(apply(s, f.posting(r)["id"]), 201)
    for status in ("under_review", "shortlisted", "selected"):
        out = ok(r.patch(f"/recruiter/applications/{a['id']}/status", json={"status": status, "note": f"to {status}"}))
        assert out["status"] == status
    mine = ok(s.get("/students/me/applications"))["items"][0]
    assert [h["to_status"] for h in mine["history"]] == ["applied", "under_review", "shortlisted", "selected"]
    assert mine["history"][-1]["note"] == "to selected"
    assert db.query(ApplicationStatusHistory).filter_by(changed_by=r.id).count() == 3


def test_invalid_transition_lists_allowed_targets_br05(f):
    r = f.recruiter()
    a = ok(apply(f.student(), f.posting(r)["id"]), 201)
    resp = r.patch(f"/recruiter/applications/{a['id']}/status", json={"status": "selected"})
    assert resp.status_code == 409 and error_code(resp) == "INVALID_TRANSITION"
    assert resp.json()["error"]["details"]["allowed"] == ["rejected", "under_review"]
    assert r.patch(f"/recruiter/applications/{a['id']}/status", json={"status": "withdrawn"}).status_code == 422


def test_closed_posting_applications_can_still_be_updated_br09(f):
    r = f.recruiter()
    p = f.posting(r)
    a = ok(apply(f.student(), p["id"]), 201)
    ok(r.post(f"/recruiter/internships/{p['id']}/close"))
    assert ok(r.patch(f"/recruiter/applications/{a['id']}/status", json={"status": "rejected"}))["status"] == "rejected"


def test_recruiter_sees_only_own_applicants_br04(f):
    owner, other = f.recruiter(), f.recruiter()
    p = f.posting(owner)
    a = ok(apply(f.student(), p["id"]), 201)
    assert other.get(f"/recruiter/internships/{p['id']}/applicants").status_code == 404
    assert other.get(f"/recruiter/applications/{a['id']}").status_code == 404
    assert other.get(f"/recruiter/applications/{a['id']}/resume").status_code == 404
    assert other.patch(f"/recruiter/applications/{a['id']}/status", json={"status": "rejected"}).status_code == 404


def test_applicants_ranked_by_match_with_skills_fr_r08(f):
    r = f.recruiter()
    p = f.posting(r, required=("Python", "SQL"), preferred=("Docker",))
    weak = f.student(skills=("Java",), interests=(1,))
    strong = f.student(skills=("Python", "SQL", "Docker"))
    ok(apply(weak, p["id"]), 201)
    ok(apply(strong, p["id"]), 201)
    page = ok(r.get(f"/recruiter/internships/{p['id']}/applicants"))
    assert [x["student"]["id"] for x in page["items"]] == [strong.id, weak.id]
    best = page["items"][0]["match"]
    assert best["components"]["collaborative"] is None  # behaviour data never ranks people (D15)
    assert abs(sum(best["contributions"].values()) - best["score"]) < 0.001
    assert {x["name"] for x in best["matched_skills"]} == {"Python", "SQL", "Docker"}
    assert [x["name"] for x in page["items"][1]["match"]["missing_skills"]] == ["Docker", "Python", "SQL"]
    by_date = ok(r.get(f"/recruiter/internships/{p['id']}/applicants", params={"sort": "applied_at"}))
    assert [x["student"]["id"] for x in by_date["items"]] == [weak.id, strong.id]
    only = ok(r.get(f"/recruiter/internships/{p['id']}/applicants", params={"status": "rejected"}))
    assert only["total"] == 0


def test_name_and_email_do_not_change_the_match_score_nfr11(f):
    r = f.recruiter()
    p = f.posting(r, required=("Python", "SQL"))
    a = f.student(name="Aarav Sharma", email="aarav@test.example")
    b = f.student(name="Fatima Shaikh", email="fatima@test.example")  # identical profile, different identity
    ok(apply(a, p["id"]), 201)
    ok(apply(b, p["id"]), 201)
    items = ok(r.get(f"/recruiter/internships/{p['id']}/applicants"))["items"]
    assert items[0]["match"] == items[1]["match"]


def test_applicant_detail_and_resume_download(f):
    r = f.recruiter()
    p = f.posting(r)
    s = f.student(skills=("Python", "Git"))
    a = ok(apply(s, p["id"], cover_note="Hello"), 201)
    assert r.get(f"/recruiter/applications/{a['id']}/resume").status_code == 404  # no resume yet
    data = make_pdf("Python developer with Git experience and SQL skills.")
    ok(s.post("/students/me/resume", files={"file": ("cv.pdf", data, "application/pdf")}), 201)
    d = ok(r.get(f"/recruiter/applications/{a['id']}"))
    assert d["cover_note"] == "Hello" and [x["name"] for x in d["skills"]] == ["Git", "Python"]
    assert d["student"]["email"] == s.user["email"] and d["history"][0]["to_status"] == "applied"
    file = r.get(f"/recruiter/applications/{a['id']}/resume")
    assert file.status_code == 200 and file.content == data
    assert file.headers["content-disposition"].startswith("attachment")
