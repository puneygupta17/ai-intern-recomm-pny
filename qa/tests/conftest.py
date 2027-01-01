"""Shared fixtures of the QA suites. They test the running QA site (python qa/env.py start), never the dev one."""

from __future__ import annotations

import sys
import uuid
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

import httpx
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import env as qa_env  # noqa: E402

SESSION_KEY = "irs.session"  # frontend/src/api/client.js
SESSION_COOKIE, COOKIE_PATH = "irs_session", "/api/v1"  # backend/app/core/cookies.py


@dataclass
class Account:
    email: str
    password: str
    token: str
    user: dict

    @property
    def headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.token}"}


@pytest.fixture(scope="session", autouse=True)
def site() -> str:
    if not qa_env.healthy():
        pytest.exit("the QA site is not running: python qa/env.py start", returncode=3)
    return qa_env.BASE_URL


@pytest.fixture(scope="session")
def api():
    """HTTP client whose base URL is the QA API: api.get('/meta/options')."""
    with httpx.Client(base_url=qa_env.API_URL, timeout=30) as client:
        yield client


@pytest.fixture(scope="session")
def login(api):
    """login(email, password=<the shared QA password>) -> Account"""
    def _login(email: str, password: str | None = None) -> Account:
        password = password or qa_env.password()
        r = api.post("/auth/login", json={"email": email, "password": password})
        assert r.status_code == 200, r.text
        return Account(email, password, r.json()["access_token"], r.json()["user"])
    return _login


@pytest.fixture(scope="session")
def admin(login) -> Account:
    return login(qa_env.ADMIN_EMAIL)


@pytest.fixture(scope="session")
def options(api) -> dict:
    """Reference data (degrees, branches, categories, cities, ...) from GET /meta/options."""
    return api.get("/meta/options").json()


@pytest.fixture(scope="session")
def make_student(api, login):
    """A new student per call. complete=True copies a usable profile from a seeded student."""
    def _make(complete: bool = True) -> Account:
        email = f"qa-student-{uuid.uuid4().hex[:10]}@qa.example"
        r = api.post("/auth/register", json={"role": "student", "full_name": "QA Student", "email": email,
                                             "password": qa_env.password()})
        assert r.status_code == 201, r.text
        account = login(email)
        if complete:
            seed = api.get("/students/me/profile", headers=login("student001@demo.example").headers).json()
            h = account.headers
            r1 = api.put("/students/me/profile", headers=h, json={
                "institution": "QA College", "degree_id": (seed["degree"] or {}).get("id"),
                "branch_id": (seed["branch"] or {}).get("id"), "year_of_study": seed["year_of_study"],
                "graduation_year": seed["graduation_year"], "cgpa": seed["cgpa"]})
            r2 = api.put("/students/me/skills", headers=h, json={"skills": [
                {"skill_id": s["skill"]["id"], "proficiency": s["proficiency"]} for s in seed["skills"]]})
            r3 = api.put("/students/me/preferences", headers=h, json={
                "interest_category_ids": [c["id"] for c in seed["interests"]],
                "preferred_city_ids": [c["id"] for c in seed["preferred_cities"]], "work_mode": "any"})
            for r in (r1, r2, r3):
                assert r.status_code == 200, r.text
        return account
    return _make


@pytest.fixture(scope="session")
def make_recruiter(api, login, admin):
    """A new recruiter with a new company per call; approved by the admin unless approved=False."""
    def _make(approved: bool = True) -> Account:
        tag = uuid.uuid4().hex[:10]
        email = f"qa-recruiter-{tag}@qa.example"
        r = api.post("/auth/register", json={"role": "recruiter", "full_name": "QA Recruiter", "email": email,
                                             "password": qa_env.password(), "job_title": "HR",
                                             "company": {"name": f"QA Company {tag}"}})
        assert r.status_code == 201, r.text
        if approved:
            r2 = api.post(f"/admin/recruiters/{r.json()['id']}/approve", headers=admin.headers)
            assert r2.status_code == 200, r2.text
        return login(email)
    return _make


@pytest.fixture(scope="session")
def make_posting(api, admin, options):
    """make_posting(recruiter, approve=True, **overrides) -> posting dict (open to every student)."""
    def _make(recruiter: Account, approve: bool = True, **overrides) -> dict:
        skills = api.get("/skills", headers=recruiter.headers, params={"size": 5}).json()["items"]
        body = {"title": f"QA Intern {uuid.uuid4().hex[:6]}", "category_id": options["categories"][0]["id"],
                "description": "Synthetic posting created by the automated QA suite to test the site's workflows.",
                "work_mode": "remote", "stipend_monthly": 10000, "duration_months": 3, "openings": 2,
                "start_date": str(date.today() + timedelta(days=60)), "deadline": str(date.today() + timedelta(days=30)),
                "required_skill_ids": [s["id"] for s in skills[:2]], **overrides}
        r = api.post("/recruiter/internships", headers=recruiter.headers, json=body)
        assert r.status_code == 201, r.text
        if approve:
            a = api.post(f"/admin/internships/{r.json()['id']}/approve", headers=admin.headers)
            assert a.status_code == 200, a.text
        return r.json()
    return _make


@pytest.fixture(scope="session")
def browser():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch()
        yield b
        b.close()


@pytest.fixture
def new_page(browser, site, request):
    """new_page(account=None, width=1280, height=800, **context_options) -> logged-in page with base URL set.

    A failed test leaves a screenshot in reports/qa/screenshots/<test name>.png.
    """
    contexts = []

    def _new(account: Account | None = None, width: int = 1280, height: int = 800, **kw):
        context = browser.new_context(base_url=site, viewport={"width": width, "height": height},
                                      reduced_motion="reduce", **kw)
        contexts.append(context)
        context.set_default_timeout(10_000)
        if account:  # set once, so that logging out in the test really logs out
            context.add_cookies([{"name": SESSION_COOKIE, "value": account.token, "domain": "127.0.0.1",
                                  "path": COOKIE_PATH, "httpOnly": True, "sameSite": "Strict"}])
            context.add_init_script(f"if (!sessionStorage.qaSeeded) {{ sessionStorage.qaSeeded = '1'; "
                                    f"localStorage.setItem('{SESSION_KEY}', 'qa') }}")
        return context.new_page()

    yield _new
    failed = getattr(request.node, "qa_failed", False)
    for i, context in enumerate(contexts):
        if failed and context.pages:
            shots = qa_env.OUT / "screenshots"
            shots.mkdir(parents=True, exist_ok=True)
            safe = "".join(c if c.isalnum() or c in "-_" else "_" for c in request.node.name)[:120]
            context.pages[-1].screenshot(path=shots / f"{safe}{'-' + str(i) if i else ''}.png")
        context.close()


@pytest.hookimpl(wrapper=True)
def pytest_runtest_makereport(item, call):
    report = yield
    if report.when == "call" and report.failed:
        item.qa_failed = True
    for mark in item.iter_markers("tc"):  # @pytest.mark.tc("TC-059") → a JUnit property
        for tc in mark.args:
            if ("tc", tc) not in item.user_properties:
                item.user_properties.append(("tc", tc))
    report.user_properties = item.user_properties
    return report


def pytest_configure(config):
    config.addinivalue_line("markers", "tc(*ids): test case ids of docs/05_testing.md that this test covers")
