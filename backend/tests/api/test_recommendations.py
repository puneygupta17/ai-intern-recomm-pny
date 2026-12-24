"""Recommendations through the API: FR-S-08, FR-S-10, FR-E-01, FR-E-03 to FR-E-05, FR-E-07, FR-E-10."""

from sqlalchemy import select

from app.models import RecommendationLog, RecommendationLogItem
from tests.helpers import ok


def test_incomplete_profile_returns_reason_not_error_fr_e10(f):
    s = f.register("student")
    f.posting()
    body = ok(s.get("/students/me/recommendations"))
    assert body["items"] == [] and body["reason"] == "PROFILE_INCOMPLETE"


def test_no_eligible_internships_returns_reason(f):
    s = f.student(degree_id=3)
    f.posting(eligible_degree_ids=[1])
    body = ok(s.get("/students/me/recommendations"))
    assert body["items"] == [] and body["reason"] == "NO_ELIGIBLE_INTERNSHIPS"


def test_list_has_scores_explanations_and_is_logged_fr_e04_e07(f, db):
    s = f.student(skills=("Python", "SQL"), preferences={"preferred_city_ids": [1], "work_mode": "onsite"})
    good = f.posting(title="Python SQL Intern", required=("Python", "SQL"))
    weak = f.posting(title="Java Intern", required=("Java",), category_id=1,
                     description="Build Android apps in Java with Kotlin and Gradle for a mobile team. " * 2)
    f.posting(title="Not eligible", required=("Python",), eligible_years=[1])
    body = ok(s.get("/students/me/recommendations"))
    assert body["reason"] is None and body["cold_start"] is True
    assert body["model_version"].startswith("hybrid-1.0/tfidf/w:")
    ids = [x["internship"]["id"] for x in body["items"]]
    assert ids == [good["id"], weak["id"]]  # the ineligible one never appears (FR-E-01)
    for x in body["items"]:
        e = x["explanation"]
        assert abs(sum(e["contributions"].values()) - x["score"]) < 0.001
        assert e["weights"]["collaborative"] == 0  # cold start (FR-E-03)
        assert abs(sum(e["weights"].values()) - 1) < 5e-4  # each weight is rounded to 4 decimals
        assert x["score_percent"] == round(x["score"] * 100)
    top = body["items"][0]["explanation"]
    assert [m["name"] for m in top["matched_skills"]] == ["Python", "SQL"] and top["missing_skills"] == []

    log = db.scalar(select(RecommendationLog))
    assert log.student_id == s.id and log.candidate_count == 2 and log.model_version == body["model_version"]
    items = db.scalars(select(RecommendationLogItem).order_by(RecommendationLogItem.rank)).all()
    assert [(i.rank, i.internship_id) for i in items] == [(1, good["id"]), (2, weak["id"])]
    assert items[0].collaborative is None


def test_n_parameter_and_bounds(f):
    s = f.student()
    r = f.recruiter()
    for k in range(3):
        f.posting(r if k < 2 else None, title=f"Intern {k}")
    assert len(ok(s.get("/students/me/recommendations", params={"n": 2}))["items"]) == 2
    assert s.get("/students/me/recommendations", params={"n": 0}).status_code == 422
    assert s.get("/students/me/recommendations", params={"n": 51}).status_code == 422


def test_at_most_two_per_company_when_others_exist_fr_e05(f):
    s = f.student(skills=("Python", "SQL"))
    big = f.recruiter(company="BigCo")
    for k in range(4):
        f.posting(big, title=f"BigCo Python {k}", required=("Python", "SQL"))
    others = [f.posting(title=f"Other {k}", required=("Java",)) for k in range(2)]
    items = ok(s.get("/students/me/recommendations", params={"n": 4}))["items"]
    companies = [x["internship"]["company"]["name"] for x in items]
    assert companies.count("BigCo") == 2
    assert {x["internship"]["id"] for x in items} >= {o["id"] for o in others}


def test_cold_start_ends_after_five_distinct_internships(f):
    s = f.student()
    postings = [f.posting(title=f"Intern {k}") for k in range(6)]
    for p in postings[:4]:
        ok(s.get(f"/internships/{p['id']}"))
        ok(s.get(f"/internships/{p['id']}"))  # repeated views of one posting don't count twice (D9)
    assert ok(s.get("/students/me/recommendations"))["cold_start"] is True
    ok(s.get(f"/internships/{postings[4]['id']}"))
    body = ok(s.get("/students/me/recommendations"))
    assert body["cold_start"] is False
    # one student's own views are not "similar students": no signal, so the component is left out
    assert all(x["explanation"]["components"]["collaborative"] is None for x in body["items"])


def test_aggregate_skill_gap_fr_s10(f):
    s = f.student(skills=("Python",))
    f.posting(required=("Python", "SQL"))
    f.posting(required=("Python", "SQL"), preferred=("Docker",))
    f.posting(required=("Python",), preferred=("SQL", "Git"))
    gap = ok(s.get("/students/me/skill-gap"))
    assert gap["based_on"] == 3
    assert [(x["skill"]["name"], x["needed_by"], x["required_in"]) for x in gap["skills"]] == [
        ("SQL", 3, 2), ("Docker", 1, 0), ("Git", 1, 0)]
    assert ok(s.get("/students/me/skill-gap", params={"n": 1}))["based_on"] == 1
