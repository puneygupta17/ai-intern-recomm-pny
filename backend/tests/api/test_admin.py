"""Admin: FR-A-02 to FR-A-07, design §7.7 skill invariant."""

from sqlalchemy import func, select

from app.models import InternshipSkill, SkillAlias, StudentSkill
from tests.helpers import error_code, ok, skill_id


# ----------------------------------------------------------------------------- recruiters (FR-A-02)
def test_review_pending_recruiters(f):
    admin = f.admin()
    r1, r2 = f.recruiter(approved=False), f.recruiter(approved=False)
    pending = ok(admin.get("/admin/recruiters"))
    assert [x["user"]["id"] for x in pending["items"]] == [r1.id, r2.id]
    out = ok(admin.post(f"/admin/recruiters/{r1.id}/approve"))
    assert out["approval_status"] == "approved" and out["user"]["approval_status"] == "approved"
    assert error_code(admin.post(f"/admin/recruiters/{r1.id}/approve")) == "INVALID_TRANSITION"
    ok(admin.post(f"/admin/recruiters/{r2.id}/reject", json={"reason": "Unknown company"}))
    assert ok(admin.get("/admin/recruiters"))["total"] == 0
    assert ok(admin.get("/admin/recruiters", params={"status": "approved"}))["items"][0]["user"]["id"] == r1.id
    assert admin.post("/admin/recruiters/999/approve").status_code == 404


# ----------------------------------------------------------------------------- postings (FR-A-03, FR-A-07)
def test_approve_and_reject_postings(f):
    admin, r, s = f.admin(), f.recruiter(), f.student()
    p1, p2 = f.posting(r, approve=False, title="Good"), f.posting(r, approve=False, title="Vague")
    queue = ok(admin.get("/admin/internships"))
    assert [x["title"] for x in queue["items"]] == ["Good", "Vague"]
    assert queue["items"][0]["posted_by"]["id"] == r.id and queue["items"][0]["status"] == "pending_approval"
    assert ok(admin.post(f"/admin/internships/{p1['id']}/approve")) == {"status": "open"}
    assert [x["title"] for x in ok(s.get("/internships"))["items"]] == ["Good"]
    assert admin.post(f"/admin/internships/{p2['id']}/reject", json={}).status_code == 422  # reason required
    assert ok(admin.post(f"/admin/internships/{p2['id']}/reject", json={"reason": "Too vague"})) == {"status": "rejected"}
    assert error_code(admin.post(f"/admin/internships/{p2['id']}/approve")) == "INVALID_TRANSITION"


def test_unpublish_removes_posting_immediately(f):
    admin, s = f.admin(), f.student()
    r = f.recruiter()
    p = f.posting(r)
    assert ok(s.get("/internships"))["total"] == 1
    assert ok(admin.post(f"/admin/internships/{p['id']}/unpublish", json={"reason": "Spam"})) == {"status": "closed"}
    assert ok(s.get("/internships"))["total"] == 0
    assert ok(s.get("/students/me/recommendations"))["items"] == []
    assert ok(r.get(f"/recruiter/internships/{p['id']}"))["rejection_reason"] == "Spam"
    assert admin.post(f"/admin/internships/{p['id']}/unpublish").status_code == 409


# ----------------------------------------------------------------------------- users (FR-A-04)
def test_list_search_and_deactivate_users(f):
    admin = f.admin()
    s = f.student(name="Meera Iyer", email="meera@test.example")
    f.recruiter(approved=False)
    students = ok(admin.get("/admin/users", params={"role": "student"}))
    assert [u["id"] for u in students["items"]] == [s.id]
    assert [u["email"] for u in ok(admin.get("/admin/users", params={"q": "IYER"}))["items"]] == ["meera@test.example"]
    out = ok(admin.patch(f"/admin/users/{s.id}", json={"is_active": False}))
    assert out["is_active"] is False
    assert ok(admin.get("/admin/users", params={"is_active": False}))["total"] == 1
    ok(admin.patch(f"/admin/users/{s.id}", json={"is_active": True}))
    assert s.get("/auth/me").status_code == 401  # reactivating does not bring the old token back
    ok(f.login("meera@test.example").get("/auth/me"))
    assert admin.patch(f"/admin/users/{admin.id}", json={"is_active": False}).status_code == 409
    assert admin.patch("/admin/users/9999", json={"is_active": False}).status_code == 404


# ----------------------------------------------------------------------------- skills (FR-A-05)
def test_create_skill_with_aliases_and_conflicts(f):
    admin, s = f.admin(), f.student()
    out = ok(admin.post("/admin/skills", json={"name": "Svelte", "skill_type": "framework",
                                               "aliases": ["SvelteJS", "Svelte Kit"]}), 201)
    assert [a["alias"] for a in out["aliases"]] == ["Svelte Kit", "SvelteJS"]
    assert out["usage"] == {"students": 0, "internships": 0}
    assert [x["name"] for x in ok(s.get("/skills", params={"q": "sveltejs"}))["items"]] == ["Svelte"]
    for body in ({"name": "svelte", "skill_type": "framework"},          # same name, other case
                 {"name": "React JS", "skill_type": "framework"},        # normalises to an alias of React
                 {"name": "Vue", "skill_type": "framework", "aliases": ["ReactJS"]}):
        r = admin.post("/admin/skills", json=body)
        assert r.status_code == 409 and error_code(r) == "SKILL_CONFLICT", body


def test_aliases_add_and_delete(f):
    admin = f.admin()
    py = skill_id("Python")
    alias = ok(admin.post(f"/admin/skills/{py}/aliases", json={"alias": "Py3"}), 201)
    assert error_code(admin.post(f"/admin/skills/{py}/aliases", json={"alias": "py3"})) == "SKILL_CONFLICT"
    assert error_code(admin.post(f"/admin/skills/{py}/aliases", json={"alias": "JS"})) == "SKILL_CONFLICT"
    assert admin.delete(f"/admin/skills/{skill_id('Java')}/aliases/{alias['id']}").status_code == 404
    assert admin.delete(f"/admin/skills/{py}/aliases/{alias['id']}").status_code == 204


def test_rename_reaches_explanations_after_commit(f):
    admin = f.admin()
    s = f.student(skills=("Python",))
    f.posting(required=("Python",))
    ok(admin.patch(f"/admin/skills/{skill_id('Python')}", json={"name": "Python 3"}))
    recs = ok(s.get("/students/me/recommendations"))
    skill_reason = [r["text"] for r in recs["items"][0]["explanation"]["reasons"] if r["component"] == "skill"]
    assert skill_reason and "Python 3" in skill_reason[0]
    assert recs["items"][0]["explanation"]["matched_skills"][0]["name"] == "Python 3"


def test_deactivated_skill_is_hidden_from_autocomplete(f):
    admin, s = f.admin(), f.student()
    ok(admin.patch(f"/admin/skills/{skill_id('Docker')}", json={"is_active": False}))
    assert ok(s.get("/skills", params={"q": "docker"}))["items"] == []
    listed = ok(admin.get("/admin/skills", params={"q": "docker", "is_active": False}))["items"]
    assert [x["name"] for x in listed] == ["Docker"]


def test_merge_moves_every_reference_without_duplicates(f, db):
    admin = f.admin()
    src = ok(admin.post("/admin/skills", json={"name": "PySpark Lite", "skill_type": "library",
                                               "aliases": ["PSL"]}), 201)
    py = skill_id("Python")
    both = f.student(skills=("Python",))
    ok(both.put("/students/me/skills", json={"skills": [{"skill_id": py}, {"skill_id": src["id"]}]}))
    only_src = f.student(skills=("SQL",))
    ok(only_src.put("/students/me/skills", json={"skills": [{"skill_id": src["id"]}]}))
    r = f.recruiter()
    p_both = f.posting(r, required_skill_ids=[src["id"]], preferred_skill_ids=[py])
    p_src = f.posting(r, required_skill_ids=[skill_id("SQL")], preferred_skill_ids=[src["id"]])

    assert error_code(admin.post(f"/admin/skills/{py}/merge", json={"into_skill_id": py})) == "SKILL_CONFLICT"
    assert admin.post(f"/admin/skills/{src['id']}/merge", json={"into_skill_id": 99999}).status_code == 404
    out = ok(admin.post(f"/admin/skills/{src['id']}/merge", json={"into_skill_id": py}))
    assert out["name"] == "Python" and {"PSL", "PySpark Lite"} <= {a["alias"] for a in out["aliases"]}
    assert out["usage"] == {"students": 2, "internships": 2}

    assert db.scalar(select(func.count()).select_from(StudentSkill).where(StudentSkill.skill_id == src["id"])) == 0
    assert db.scalar(select(func.count()).select_from(InternshipSkill).where(InternshipSkill.skill_id == src["id"])) == 0
    importance = dict(db.execute(select(InternshipSkill.internship_id, InternshipSkill.importance)
                                 .where(InternshipSkill.skill_id == py)).all())
    assert importance == {p_both["id"]: "required", p_src["id"]: "preferred"}  # "required" wins on a clash
    assert [x["skill"]["name"] for x in ok(both.get("/students/me/profile"))["skills"]] == ["Python"]
    assert db.scalar(select(SkillAlias.skill_id).where(SkillAlias.alias == "PySpark Lite")) == py
    assert [x["name"] for x in ok(both.get("/skills", params={"q": "pyspark lite"}))["items"]] == ["Python"]


# ----------------------------------------------------------------------------- analytics (FR-A-06)
def test_analytics_match_direct_counts(f):
    admin = f.admin()
    r = f.recruiter()
    f.recruiter(approved=False)
    s1, s2 = f.student(skills=("Python",)), f.student(skills=("Python",))
    p1 = f.posting(r, required=("Python", "SQL"))
    f.posting(r, required=("Python",))
    f.posting(r, approve=False, required=("Docker",))
    ok(s1.get("/students/me/recommendations"))  # one list of 2 items
    ok(s1.post(f"/internships/{p1['id']}/applications", json={}, params={"source": "recommendation"}), 201)
    ok(s2.post(f"/internships/{p1['id']}/applications", json={}, params={"source": "search"}), 201)
    # claims to come from a recommendation, but was never in a list served to s2: not a conversion
    p3 = f.posting(r, required=("Git",))
    ok(s2.post(f"/internships/{p3['id']}/applications", json={}, params={"source": "recommendation"}), 201)
    ok(admin.patch(f"/admin/users/{s2.id}", json={"is_active": False}))

    a = ok(admin.get("/admin/analytics"))
    assert a["users"]["by_role"] == {"admin": 1, "recruiter": 2, "student": 2}
    assert a["users"]["by_status"] == {"active": 4, "inactive": 1}
    assert a["internships"]["by_status"] == {"open": 3, "pending_approval": 1}
    assert a["applications"]["by_status"] == {"applied": 3}
    top = [(x["skill"]["name"], x["internships"]) for x in a["top_demanded_skills"]]
    assert top == [("Python", 2), ("Git", 1), ("SQL", 1)]  # only open postings count (Docker's is pending)
    assert a["recommendations"] == {"lists_served": 1, "items_shown": 2, "distinct_recommended_pairs": 2,
                                    "applications_from_recommendations": 1, "conversion_rate": 0.5}
