"""Small builders so tests read as scenarios: f.student(...), f.recruiter(), f.posting(recruiter, ...)."""

from __future__ import annotations

import io
import itertools
from datetime import date, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models import Skill, User

API = "/api/v1"
PASSWORD = "correct-horse-42"
_seq = itertools.count(1)


def skill_id(name: str) -> int:
    with SessionLocal() as db:
        return db.scalar(select(Skill.id).where(Skill.name == name))


class Actor:
    """A logged-in user: actor.get("/auth/me") sends the bearer token and the /api/v1 prefix."""

    def __init__(self, client: TestClient, token: str, user: dict):
        self.client, self.token, self.user = client, token, user
        self.id = user["id"]

    @property
    def headers(self) -> dict:
        return {"Authorization": f"Bearer {self.token}"}

    def request(self, method: str, path: str, **kw):
        return self.client.request(method, API + path, headers={**self.headers, **kw.pop("headers", {})}, **kw)

    def get(self, path, **kw):
        return self.request("GET", path, **kw)

    def post(self, path, **kw):
        return self.request("POST", path, **kw)

    def put(self, path, **kw):
        return self.request("PUT", path, **kw)

    def patch(self, path, **kw):
        return self.request("PATCH", path, **kw)

    def delete(self, path, **kw):
        return self.request("DELETE", path, **kw)


def ok(response, status: int = 200):
    assert response.status_code == status, f"{response.status_code}: {response.text}"
    return response.json() if response.content else None


def error_code(response) -> str:
    return response.json()["error"]["code"]


class Factory:
    def __init__(self, client: TestClient, today: date):
        self.client, self.today = client, today
        self._admin: Actor | None = None

    # ------------------------------------------------------------------ users
    def login(self, email: str, password: str = PASSWORD) -> Actor:
        body = ok(self.client.post(f"{API}/auth/login", json={"email": email, "password": password}))
        return Actor(self.client, body["access_token"], body["user"])

    def register(self, role: str, email: str | None = None, name: str | None = None, **extra) -> Actor:
        n = next(_seq)
        email = email or f"{role}{n}@test.example"
        payload = {"role": role, "full_name": name or f"Test {role.title()} {n}", "email": email,
                   "password": PASSWORD, **extra}
        ok(self.client.post(f"{API}/auth/register", json=payload), 201)
        return self.login(email)

    def admin(self) -> Actor:
        if self._admin is None:
            with SessionLocal() as db:
                db.add(User(email="admin@test.example", password_hash=hash_password(PASSWORD),
                            full_name="Test Admin", role="admin"))
                db.commit()
            self._admin = self.login("admin@test.example")
        return self._admin

    def student(self, skills: tuple[str, ...] = ("Python", "SQL"), interests: tuple[int, ...] = (2,),
                degree_id: int | None = 1, branch_id: int | None = 1, year: int | None = 3, cgpa: float | None = 8.0,
                preferences: dict | None = None, **register) -> Actor:
        s = self.register("student", **register)
        ok(s.put("/students/me/profile", json={"institution": "Test University", "degree_id": degree_id,
                                               "branch_id": branch_id, "year_of_study": year, "cgpa": cgpa}))
        ok(s.put("/students/me/skills", json={"skills": [{"skill_id": skill_id(x)} for x in skills]}))
        prefs = {"interest_category_ids": list(interests), **(preferences or {})}
        ok(s.put("/students/me/preferences", json=prefs))
        return s

    def recruiter(self, approved: bool = True, company: str | None = None) -> Actor:
        r = self.register("recruiter", company={"name": company or f"Company {next(_seq)}"}, job_title="HR")
        if approved:
            ok(self.admin().post(f"/admin/recruiters/{r.id}/approve"))
        return r

    # ------------------------------------------------------------------ postings
    def posting_payload(self, **overrides) -> dict:
        required = overrides.pop("required", ("Python",))
        preferred = overrides.pop("preferred", ())
        payload = {
            "title": "Backend Developer Intern",
            "description": "Build and test REST APIs in Python with a small, friendly backend team. " * 2,
            "category_id": 2, "work_mode": "onsite", "city_id": 1, "stipend_monthly": 20000,
            "duration_months": 3, "openings": 2,
            "start_date": str(self.today + timedelta(days=40)), "deadline": str(self.today + timedelta(days=20)),
            "required_skill_ids": [skill_id(x) for x in required],
            "preferred_skill_ids": [skill_id(x) for x in preferred],
        }
        payload.update(overrides)
        return payload

    def posting(self, recruiter: Actor | None = None, approve: bool = True, **overrides) -> dict:
        recruiter = recruiter or self.recruiter()
        posting = ok(recruiter.post("/recruiter/internships", json=self.posting_payload(**overrides)), 201)
        if approve:
            ok(self.admin().post(f"/admin/internships/{posting['id']}/approve"))
        return posting


def make_pdf(text: str) -> bytes:
    """A real one-page PDF with a text layer (fpdf2, a dev-only dependency)."""
    from fpdf import FPDF
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", size=11)
    pdf.multi_cell(0, 6, text)
    buf = io.BytesIO()
    pdf.output(buf)
    return buf.getvalue()
