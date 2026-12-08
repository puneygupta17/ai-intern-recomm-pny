"""Recruiter postings: FR-R-02 to FR-R-07, OI-3, BR-03, NFR-06."""

from datetime import timedelta

from tests.conftest import TODAY
from tests.helpers import error_code, ok, skill_id


def test_pending_recruiter_sees_status_but_cannot_post_fr_r02(f):
    r = f.recruiter(approved=False)
    me = ok(r.get("/recruiters/me"))
    assert me["approval_status"] == "pending" and me["company"]["name"].startswith("Company")
    for resp in (r.get("/recruiter/internships"), r.post("/recruiter/internships", json=f.posting_payload())):
        assert resp.status_code == 403 and error_code(resp) == "RECRUITER_NOT_APPROVED"


def test_rejected_recruiter_sees_reason(f):
    r = f.recruiter(approved=False)
    ok(f.admin().post(f"/admin/recruiters/{r.id}/reject", json={"reason": "Could not verify company"}))
    me = ok(r.get("/recruiters/me"))
    assert me["approval_status"] == "rejected" and me["rejection_reason"] == "Could not verify company"
    assert error_code(r.get("/recruiter/internships")) == "RECRUITER_NOT_APPROVED"


def test_update_company_profile_but_not_its_name_fr_r03(f):
    r = f.recruiter(company="Orbit Labs")
    me = ok(r.put("/recruiters/me", json={"job_title": "Lead", "company": {"website": "https://orbit.example",
                                                                         "description": "We build satellites."}}))
    assert me["job_title"] == "Lead" and me["company"]["website"].startswith("https://orbit.example")
    assert me["company"]["name"] == "Orbit Labs"


def test_create_posting_is_pending_with_all_fields_fr_r04(f):
    r = f.recruiter()
    p = ok(r.post("/recruiter/internships", json=f.posting_payload(
        required=("Python", "SQL"), preferred=("Docker",), eligible_degree_ids=[1, 2], eligible_branch_ids=[1],
        eligible_years=[4, 3], min_cgpa=7.255)), 201)
    assert p["status"] == "pending_approval" and not p["expired"]
    assert [x["name"] for x in p["required_skills"]] == ["Python", "SQL"]
    assert [d["name"] for d in p["eligible_degrees"]] == ["B.Tech", "B.E."] and p["eligible_years"] == [3, 4]
    assert p["min_cgpa"] == 7.26 and p["city"]["name"] == "Bengaluru"


def test_posting_validation(f):
    r = f.recruiter()

    def post(**overrides):
        return r.post("/recruiter/internships", json=f.posting_payload(**overrides))

    assert post(city_id=None).status_code == 422  # city required unless remote
    ok(post(work_mode="remote", city_id=None), 201)
    assert post(deadline=str(TODAY + timedelta(days=50))).status_code == 422  # deadline after start
    assert post(deadline=str(TODAY - timedelta(days=1)), start_date=str(TODAY)).status_code == 422  # in the past
    assert post(required=()).status_code == 422
    assert post(required=("Python",), preferred=("Python",)).status_code == 422
    assert post(required_skill_ids=[99999]).status_code == 422
    assert post(category_id=999).status_code == 422
    assert post(eligible_years=[6]).status_code == 422
    assert post(description="too short").status_code == 422


def test_other_recruiters_posting_is_404_nfr06(f):
    p = f.posting(f.recruiter())
    other = f.recruiter()
    for resp in (other.get(f"/recruiter/internships/{p['id']}"),
                 other.patch(f"/recruiter/internships/{p['id']}", json={"title": "Hijacked"}),
                 other.post(f"/recruiter/internships/{p['id']}/close")):
        assert resp.status_code == 404


def test_editing_open_posting_stays_open_and_is_live_oi3(f):
    r = f.recruiter()
    p = f.posting(r)
    s = f.student()
    out = ok(r.patch(f"/recruiter/internships/{p['id']}", json={"title": "Senior Backend Intern",
                                                                "required_skill_ids": [skill_id("SQL")]}))
    assert out["status"] == "open" and [x["name"] for x in out["required_skills"]] == ["SQL"]
    assert ok(s.get("/internships"))["items"][0]["title"] == "Senior Backend Intern"


def test_editing_rejected_posting_resubmits_it(f):
    r = f.recruiter()
    p = f.posting(r, approve=False)
    ok(f.admin().post(f"/admin/internships/{p['id']}/reject", json={"reason": "Add the stipend details"}))
    assert ok(r.get(f"/recruiter/internships/{p['id']}"))["rejection_reason"] == "Add the stipend details"
    out = ok(r.patch(f"/recruiter/internships/{p['id']}", json={"stipend_monthly": 25000}))
    assert out["status"] == "pending_approval" and out["rejection_reason"] is None


def test_patch_validates_the_merged_posting(f):
    r = f.recruiter()
    p = f.posting(r)
    assert r.patch(f"/recruiter/internships/{p['id']}", json={"work_mode": "onsite", "city_id": None}).status_code == 422
    assert r.patch(f"/recruiter/internships/{p['id']}", json={"title": None}).status_code == 422
    out = ok(r.patch(f"/recruiter/internships/{p['id']}", json={"work_mode": "remote", "city_id": None}))
    assert out["work_mode"] == "remote" and out["city"] is None


def test_close_posting_and_closed_cannot_be_edited_fr_r06(f):
    r = f.recruiter()
    p = f.posting(r)
    assert ok(r.post(f"/recruiter/internships/{p['id']}/close")) == {"status": "closed"}
    assert error_code(r.post(f"/recruiter/internships/{p['id']}/close")) == "INVALID_TRANSITION"
    assert r.patch(f"/recruiter/internships/{p['id']}", json={"title": "Again"}).status_code == 409


def test_list_own_postings_with_applicant_counts_fr_r07(f):
    r = f.recruiter()
    p1 = f.posting(r, title="One")
    f.posting(r, title="Two", approve=False)
    f.posting(f.recruiter(), title="Someone else's")
    for _ in range(2):
        ok(f.student().post(f"/internships/{p1['id']}/applications", json={}), 201)
    page = ok(r.get("/recruiter/internships"))
    assert [x["title"] for x in page["items"]] == ["Two", "One"] and page["total"] == 2
    one = page["items"][1]
    assert one["applicant_counts"] == {"total": 2, "by_status": {"applied": 2}} and one["status"] == "open"
    pending = ok(r.get("/recruiter/internships", params={"status": "pending_approval"}))
    assert [x["title"] for x in pending["items"]] == ["Two"]
