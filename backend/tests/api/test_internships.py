"""Student view of internships: FR-S-09, FR-S-11 to FR-S-13, FR-E-08, OI-1, BR-03, design §9.5."""

from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import pytest
from sqlalchemy import select, update

from app.models import Interaction, Internship, SavedInternship
from app.services.features import activity_events
from tests.conftest import TODAY
from tests.helpers import error_code, ok, skill_id


def test_search_shows_only_approved_open_before_deadline(f, db):
    s = f.student()
    r = f.recruiter()
    visible = f.posting(r, title="Visible Intern")
    f.posting(r, approve=False, title="Pending Intern")  # BR-03: not visible until approved
    closed = f.posting(r, title="Closed Intern")
    ok(r.post(f"/recruiter/internships/{closed['id']}/close"))
    # the deadline passes (yesterday): effectively closed, with no scheduler involved (design §9.5)
    expired = f.posting(r, title="Expired Intern")
    db.execute(update(Internship).where(Internship.id == expired["id"]).values(deadline=TODAY - timedelta(days=1)))
    db.commit()
    page = ok(s.get("/internships"))
    assert [i["title"] for i in page["items"]] == ["Visible Intern"] and page["total"] == 1
    assert page["items"][0]["id"] == visible["id"]


def test_search_filters_sort_and_pagination(f):
    s = f.student()
    r = f.recruiter(company="Zeta Analytics")
    f.posting(r, title="Data Analyst Intern", category_id=4, stipend_monthly=15000, required=("SQL",))
    f.posting(r, title="Remote ML Intern", category_id=4, work_mode="remote", city_id=None, stipend_monthly=30000,
              duration_months=6, required=("Machine Learning",))
    f.posting(f.recruiter(), title="Pune Web Intern", category_id=1, city_id=3, stipend_monthly=10000,
              required=("React",))

    def titles(**params):
        return [i["title"] for i in ok(s.get("/internships", params=params))["items"]]

    assert titles(q="ml intern") == ["Remote ML Intern"]
    assert titles(q="zeta", sort="stipend") == ["Remote ML Intern", "Data Analyst Intern"]  # company name matches
    assert titles(category_id=4, sort="stipend") == ["Remote ML Intern", "Data Analyst Intern"]
    assert titles(city_id=3) == ["Pune Web Intern"]
    assert titles(work_mode="remote") == ["Remote ML Intern"]
    assert titles(min_stipend=15000, sort="stipend") == ["Remote ML Intern", "Data Analyst Intern"]
    assert titles(max_duration=3, sort="stipend") == ["Data Analyst Intern", "Pune Web Intern"]
    assert titles(skill_id=skill_id("React")) == ["Pune Web Intern"]
    assert titles(q="100%_literal") == []  # LIKE wildcards in user input are matched literally
    page = ok(s.get("/internships", params={"size": 2, "page": 2, "sort": "stipend"}))
    assert page["total"] == 3 and [i["title"] for i in page["items"]] == ["Pune Web Intern"]
    assert s.get("/internships", params={"size": 101}).status_code == 422


def test_ineligible_internships_are_labelled_in_search_oi1(f):
    s = f.student(degree_id=3, cgpa=6.5)  # BCA, CGPA 6.5
    f.posting(title="Open To All")
    f.posting(title="B.Tech Only", eligible_degree_ids=[1], min_cgpa=7.0)
    items = {i["title"]: i for i in ok(s.get("/internships"))["items"]}
    assert items["Open To All"]["eligibility"] == {"eligible": True, "reasons": []}
    reasons = {x["rule"] for x in items["B.Tech Only"]["eligibility"]["reasons"]}
    assert reasons == {"DEGREE", "CGPA"} and not items["B.Tech Only"]["eligibility"]["eligible"]
    only = ok(s.get("/internships", params={"eligible_only": True}))
    assert [i["title"] for i in only["items"]] == ["Open To All"] and only["total"] == 1


def test_detail_shows_eligibility_explanation_and_records_one_view_per_hour(f, db):
    s = f.student(skills=("Python",))
    p = f.posting(required=("Python",), preferred=("Docker",))
    d = ok(s.get(f"/internships/{p['id']}", params={"source": "search"}))
    assert d["eligibility"]["eligible"] and not d["saved"] and not d["applied"] and d["application_id"] is None
    assert d["description"] and [x["name"] for x in d["preferred_skills"]] == ["Docker"]
    e = d["explanation"]
    assert [x["name"] for x in e["matched_skills"]] == ["Python"] and [x["name"] for x in e["missing_skills"]] == ["Docker"]
    ok(s.get(f"/internships/{p['id']}"))
    views = db.scalars(select(Interaction).where(Interaction.type == "view")).all()
    assert len(views) == 1 and views[0].source == "search"  # FR-E-08: second view within the hour not recorded


def test_pending_or_rejected_postings_are_404_for_students(f):
    s = f.student()
    p = f.posting(approve=False)
    assert s.get(f"/internships/{p['id']}").status_code == 404
    ok(f.admin().post(f"/admin/internships/{p['id']}/reject", json={"reason": "Too vague"}))
    assert s.get(f"/internships/{p['id']}").status_code == 404
    assert s.get("/internships/999999").status_code == 404


def test_closed_posting_detail_stays_reachable_with_closed_reason(f):
    s = f.student()
    r = f.recruiter()
    p = f.posting(r)
    ok(r.post(f"/recruiter/internships/{p['id']}/close"))
    d = ok(s.get(f"/internships/{p['id']}"))
    assert [x["rule"] for x in d["eligibility"]["reasons"]] == ["CLOSED"] and d["explanation"] is None


def test_skill_gap_is_exact_set_difference(f):
    s = f.student(skills=("Python", "Git"))
    p = f.posting(required=("Python", "SQL"), preferred=("Git", "Docker"))
    gap = ok(s.get(f"/internships/{p['id']}/skill-gap"))
    names = {k: [x["name"] for x in v] for k, v in gap.items()}
    assert names == {"matched_required": ["Python"], "missing_required": ["SQL"],
                     "matched_preferred": ["Git"], "missing_preferred": ["Docker"]}


def test_save_is_idempotent_and_recorded_once(f, db):
    s = f.student()
    p = f.posting()
    for _ in range(2):
        assert s.put(f"/internships/{p['id']}/save", params={"source": "recommendation"}).status_code == 204
    assert db.query(SavedInternship).count() == 1
    assert db.query(Interaction).filter_by(type="save").count() == 1
    saved = ok(s.get("/students/me/saved"))
    assert saved["total"] == 1 and saved["items"][0]["saved"] is True
    assert ok(s.get("/internships"))["items"][0]["saved"] is True
    for _ in range(2):
        assert s.delete(f"/internships/{p['id']}/save").status_code == 204
    assert ok(s.get("/students/me/saved"))["total"] == 0


def test_dismiss_hides_from_recommendations_but_not_search(f, db):
    s = f.student(skills=("Python",))
    p = f.posting(required=("Python",))
    assert [x["internship"]["id"] for x in ok(s.get("/students/me/recommendations"))["items"]] == [p["id"]]
    for _ in range(2):
        assert s.post(f"/internships/{p['id']}/dismiss", json={"reason": "not for me"}).status_code == 204
    assert db.query(Interaction).filter_by(type="dismiss").count() == 1
    recs = ok(s.get("/students/me/recommendations"))
    assert recs["items"] == [] and recs["reason"] == "NO_ELIGIBLE_INTERNSHIPS"
    listing = ok(s.get("/internships"))["items"][0]
    assert listing["id"] == p["id"] and listing["eligibility"]["eligible"]  # still findable and applicable


def test_unknown_internship_actions_are_404(f):
    s = f.student()
    for r in (s.put("/internships/424242/save"), s.delete("/internships/424242/save"),
              s.post("/internships/424242/dismiss"), s.get("/internships/424242/skill-gap")):
        assert r.status_code == 404 and error_code(r) == "NOT_FOUND"


def test_undo_dismiss_brings_the_internship_back(f, db):
    s = f.student(skills=("Python",))
    p = f.posting(required=("Python",))
    assert s.post(f"/internships/{p['id']}/dismiss").status_code == 204
    assert ok(s.get(f"/internships/{p['id']}"))["explanation"] is not None  # the detail page still explains it
    for _ in range(2):
        assert s.delete(f"/internships/{p['id']}/dismiss").status_code == 204
    assert db.query(Interaction).filter_by(type="dismiss").count() == 0
    assert [x["internship"]["id"] for x in ok(s.get("/students/me/recommendations"))["items"]] == [p["id"]]
    assert s.delete("/internships/424242/dismiss").status_code == 404


def test_history_ignores_dismissed_and_unsaved_interest(f, db):
    s = f.student()
    kept, unsaved, dismissed = f.posting(), f.posting(), f.posting()
    for p in (kept, unsaved, dismissed):
        assert s.put(f"/internships/{p['id']}/save").status_code == 204
    assert s.delete(f"/internships/{unsaved['id']}/save").status_code == 204
    assert s.post(f"/internships/{dismissed['id']}/dismiss").status_code == 204
    sid = db.scalar(select(SavedInternship.student_id).limit(1))
    events, gone = activity_events(db, sid)
    assert [(iid, kind) for _, iid, kind in events] == [(kept["id"], "save")]
    assert gone == {(sid, dismissed["id"])}


@pytest.mark.parametrize("method, path, kind", [("put", "save", "save"), ("post", "dismiss", "dismiss"),
                                                ("get", "", "view")])
def test_parallel_requests_record_one_interaction(f, db, method, path, kind):
    s = f.student()
    p = f.posting()
    url = f"/internships/{p['id']}" + (f"/{path}" if path else "")
    with ThreadPoolExecutor(max_workers=8) as pool:
        codes = {r.status_code for r in pool.map(lambda _: getattr(s, method)(url), range(8))}
    assert codes <= {200, 204}
    assert db.query(Interaction).filter_by(type=kind).count() == 1
