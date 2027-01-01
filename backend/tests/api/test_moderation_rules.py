"""Moderation and visibility rules from the break test of 1 Jan 2027 (H7, H10, H11, M6, M20, L1, L3, L7, L10)."""

from datetime import timedelta

from sqlalchemy import select, update

from app.core.config import get_settings
from app.core.deps import get_today
from app.models import Internship, PasswordResetToken, RefreshToken
from app.services import password_reset_service
from tests.conftest import TODAY
from tests.helpers import API, PASSWORD, error_code, ok


def company(actor):
    return ok(actor.get("/recruiters/me"))["company"]


def test_h7_unapproved_recruiter_cannot_change_company_details(f):
    owner = f.recruiter(company="Acme Robotics")
    ok(owner.put("/recruiters/me", json={"company": {"website": "https://acme.example", "description": "Real."}}))
    for status in ("pending", "rejected"):
        intruder = f.recruiter(approved=False, company="acme robotics")
        if status == "rejected":
            ok(f.admin().post(f"/admin/recruiters/{intruder.id}/reject"))
        r = intruder.put("/recruiters/me", json={"company": {"website": "https://evil.example"}})
        assert r.status_code == 403 and error_code(r) == "RECRUITER_NOT_APPROVED"
        # The web form sends the stored values back with a new job title: that still works
        stored = company(intruder)
        ok(intruder.put("/recruiters/me", json={"job_title": "Lead", "company": {
            "website": stored["website"], "description": stored["description"]}}))
    assert company(owner)["website"].startswith("https://acme.example")


def test_l7_rejecting_the_first_registrant_clears_the_company_details(f):
    squatter = f.register("recruiter", company={"name": "Nova Ltd", "website": "https://evil.example",
                                                "description": "Fake."})
    genuine = f.recruiter(approved=False, company="Nova Ltd")
    ok(f.admin().post(f"/admin/recruiters/{squatter.id}/reject"))
    assert company(genuine)["website"] is None and company(genuine)["description"] is None


def test_l7_rejecting_a_later_registrant_keeps_the_details(f):
    first = f.register("recruiter", company={"name": "Nova Ltd", "website": "https://nova.example"})
    second = f.recruiter(approved=False, company="Nova Ltd")
    ok(f.admin().post(f"/admin/recruiters/{second.id}/reject"))
    assert company(first)["website"].startswith("https://nova.example")


def test_h10_postings_of_a_deactivated_recruiter_are_off_the_site(f):
    admin, recruiter, student = f.admin(), f.recruiter(), f.student()
    p = f.posting(recruiter)
    ok(student.put(f"/internships/{p['id']}/save"), 204)
    assert ok(student.get("/students/me/recommendations"))["items"]
    ok(admin.patch(f"/admin/users/{recruiter.id}", json={"is_active": False}))

    assert ok(student.get("/internships"))["total"] == 0
    assert ok(student.get("/students/me/recommendations"))["items"] == []
    assert "CLOSED" in str(ok(student.get(f"/internships/{p['id']}"))["eligibility"])
    assert "CLOSED" in str(ok(student.get("/students/me/saved"))["items"][0]["eligibility"])
    r = student.post(f"/internships/{p['id']}/applications")
    assert r.status_code == 409 and error_code(r) == "INTERNSHIP_CLOSED"

    ok(admin.patch(f"/admin/users/{recruiter.id}", json={"is_active": True}))
    ok(student.post(f"/internships/{p['id']}/applications"), 201)


def test_h10_imported_postings_stay_visible(f, db):
    """Import accounts are inactive by design."""
    recruiter, student = f.recruiter(), f.student()
    p = f.posting(recruiter)
    db.execute(update(Internship).where(Internship.id == p["id"]).values(
        source="greenhouse", external_id="1", external_url="https://example.com/1"))
    db.commit()
    ok(f.admin().patch(f"/admin/users/{recruiter.id}", json={"is_active": False}))
    assert ok(student.get("/internships"))["total"] == 1


def test_h11_unpublish_always_stores_a_reason(f, db):
    p = f.posting()
    ok(f.admin().post(f"/admin/internships/{p['id']}/unpublish"))
    assert db.scalar(select(Internship.rejection_reason).where(Internship.id == p["id"])) \
        == "Removed by an administrator."


def test_l3_unpublished_posting_is_readable_only_by_applicants(f):
    recruiter, applicant, other = f.recruiter(), f.student(), f.student()
    p = f.posting(recruiter)
    ok(applicant.post(f"/internships/{p['id']}/applications"), 201)
    ok(other.put(f"/internships/{p['id']}/save"), 204)
    ok(f.admin().post(f"/admin/internships/{p['id']}/unpublish", json={"reason": "Fee scam"}))

    for path in (f"/internships/{p['id']}", f"/internships/{p['id']}/skill-gap"):
        assert other.get(path).status_code == 404
        ok(applicant.get(path))
    assert other.put(f"/internships/{p['id']}/save").status_code == 404
    assert other.post(f"/internships/{p['id']}/applications").status_code == 404
    assert ok(other.get("/students/me/saved"))["total"] == 0
    ok(other.delete(f"/internships/{p['id']}/save"), 204)


def test_l3_posting_closed_by_its_recruiter_stays_readable(f):
    recruiter, student = f.recruiter(), f.student()
    p = f.posting(recruiter)
    ok(recruiter.post(f"/recruiter/internships/{p['id']}/close"))
    ok(student.get(f"/internships/{p['id']}"))


def test_l1_past_deadline_posting_cannot_be_approved(f, app):
    p = f.posting(approve=False)
    admin = f.admin()
    app.dependency_overrides[get_today] = lambda: TODAY + timedelta(days=60)
    r = admin.post(f"/admin/internships/{p['id']}/approve")
    assert r.status_code == 409 and error_code(r) == "DEADLINE_PASSED"
    ok(admin.post(f"/admin/internships/{p['id']}/reject", json={"reason": "Expired"}))


def test_m6_reactivation_does_not_revive_sessions_or_reset_links(f, db, client):
    student, admin = f.student(), f.admin()
    body = ok(client.post(f"{API}/auth/login", json={"email": student.user["email"], "password": PASSWORD,
                                                      "remember": True}))
    password_reset_service.request_reset(db, get_settings(), student.user["email"])
    db.commit()
    for active in (False, True):
        ok(admin.patch(f"/admin/users/{student.id}", json={"is_active": active}))

    assert student.get("/auth/me").status_code == 401
    assert client.post(f"{API}/auth/refresh", json={"refresh_token": body["refresh_token"]}).status_code == 401
    assert db.scalars(select(RefreshToken)).all() == []
    assert all(t.used_at is not None for t in db.scalars(select(PasswordResetToken)))


def test_m20_admin_skill_can_be_case_sensitive(f):
    admin = f.admin()
    made = ok(admin.post("/admin/skills", json={"name": "Dash", "skill_type": "library", "case_sensitive": True}), 201)
    assert made["case_sensitive"] is True
    assert ok(admin.patch(f"/admin/skills/{made['id']}", json={"case_sensitive": False}))["case_sensitive"] is False


def test_l10_skill_names_need_a_letter_or_digit(f):
    admin = f.admin()
    for name in ("!!!", "###", "+"):
        r = admin.post("/admin/skills", json={"name": name, "skill_type": "tool"})
        assert r.status_code == 409 and error_code(r) == "SKILL_CONFLICT"
    made = ok(admin.post("/admin/skills", json={"name": "Vala", "skill_type": "language"}), 201)
    assert admin.post(f"/admin/skills/{made['id']}/aliases", json={"alias": "???"}).status_code == 409


def test_m7_skill_names_and_aliases_are_cleaned(f):
    admin = f.admin()
    assert admin.post("/admin/skills", json={"name": " \u200b ", "skill_type": "tool"}).status_code == 422
    made = ok(admin.post("/admin/skills", json={"name": " Nim\u202e\tLang ", "skill_type": "language",
                                                "aliases": [" Nimrod\u200b "]}), 201)
    assert made["name"] == "Nim Lang" and [a["alias"] for a in made["aliases"]] == ["Nimrod"]
    assert admin.post(f"/admin/skills/{made['id']}/aliases", json={"alias": "\u200b"}).status_code == 422
