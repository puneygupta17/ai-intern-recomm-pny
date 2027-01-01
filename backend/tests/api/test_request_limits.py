"""Limits that keep the server up and its answers sane (design §10.2): request body size, requests in
flight, validation error size, conflicting writes, security headers, API docs and the access log."""

import asyncio
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.core.deps import DB
from app.core.limits import MAX_JSON_BODY, InFlightLimitMiddleware
from app.db.session import MAX_DB_REQUESTS, engine
from app.main import create_app
from app.models import User
from tests.helpers import API, PASSWORD, error_code, ok


def chunks(size: int, step: int = 64 * 1024):
    """A body sent without a Content-Length header."""
    for _ in range(size // step + 1):
        yield b"a" * step


def test_a_chunked_body_over_the_limit_is_refused(client):
    r = client.post(f"{API}/auth/login", content=chunks(MAX_JSON_BODY), headers={"Content-Type": "application/json"})
    assert r.status_code == 413 and error_code(r) == "FILE_TOO_LARGE"
    assert r.headers["X-Request-ID"]


def test_a_chunked_upload_over_the_limit_is_refused_without_a_login(client):
    size = get_settings().max_upload_mb * 1024 * 1024 + 200 * 1024
    r = client.post(f"{API}/students/me/resume", content=chunks(size),
                    headers={"Content-Type": "multipart/form-data; boundary=X"})
    assert r.status_code == 413 and error_code(r) == "FILE_TOO_LARGE"


def test_a_chunked_body_within_the_limit_still_arrives_whole(client, f):
    s = f.student()
    body = f'{{"email": "{s.user["email"]}", "password": "{PASSWORD}"}}'.encode()
    r = client.post(f"{API}/auth/login", content=iter([body[:10], body[10:]]),
                    headers={"Content-Type": "application/json"})
    assert ok(r)["user"]["id"] == s.id


def test_a_burst_of_requests_is_queued_not_deadlocked(app, client):
    """Before the limit, 80 requests at once left every thread waiting for a database connection (30 s, then 500)."""
    async def burst():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as c:
            return await asyncio.wait_for(asyncio.gather(*(c.get(f"{API}/meta/options") for _ in range(80))), 20)

    assert {r.status_code for r in asyncio.run(burst())} == {200}


def test_the_limit_fits_the_connection_pool():
    assert MAX_DB_REQUESTS < engine.pool.size() + engine.pool._max_overflow


def test_no_more_than_the_limit_run_at_once_and_places_are_freed():
    running, peak = 0, 0

    async def slow_app(scope, receive, send):
        nonlocal running, peak
        running += 1
        peak = max(peak, running)
        await asyncio.sleep(0.01)
        running -= 1
        if scope["path"] == "/api/boom":
            raise RuntimeError("boom")
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": b""})

    async def nothing(*_):
        return None

    async def run():
        gate = InFlightLimitMiddleware(slow_app, limit=2, prefix="/api/")
        paths = ["/api/boom", "/api/boom"] + ["/api/x"] * 6
        return await asyncio.wait_for(asyncio.gather(
            *(gate({"type": "http", "path": p}, nothing, nothing) for p in paths), return_exceptions=True), 5)

    assert len(asyncio.run(run())) == 8 and peak == 2


def test_only_the_first_twenty_errors_are_returned(f):
    s = f.student()
    r = s.put("/students/me/skills", json={"skills": [1] * 90})
    assert r.status_code == 422 and len(r.json()["error"]["details"]) == 20


@pytest.mark.parametrize("field, values", [("eligible_degree_ids", [1] * 51), ("eligible_branch_ids", [1] * 70_000),
                                           ("eligible_years", [1] * 6)])
def test_eligibility_lists_have_a_maximum_length(f, field, values):
    r = f.recruiter()
    response = r.post("/recruiter/internships", json=f.posting_payload(**{field: values}))
    assert response.status_code == 422 and error_code(response) == "VALIDATION_ERROR", response.text


def test_a_constraint_violation_is_409_not_500(app, f):
    """What a double submit runs into. The second row is refused when the request's transaction commits."""
    taken = f.student().user["email"]

    @app.post("/twice")
    def twice(db: DB):
        db.add(User(email=taken, password_hash="x", full_name="Again", role="student"))

    with TestClient(app, raise_server_exceptions=False) as c:
        r = c.post("/twice")
    assert r.status_code == 409 and error_code(r) == "CONFLICT" and taken not in r.text


@pytest.fixture
def hosted(tmp_path):
    """The one-container set-up (Render): the API process also serves the website."""
    (tmp_path / "index.html").write_text("<title>home</title>")
    with TestClient(create_app(get_settings().model_copy(update={"frontend_dist": tmp_path}))) as c:
        yield c


def test_api_responses_of_the_hosted_site_have_the_security_headers(hosted):
    for r in (hosted.get(f"{API}/meta/options"), hosted.get(f"{API}/nope"), hosted.get(f"{API}/auth/me"),
              hosted.post(f"{API}/auth/login", content=b"a" * (MAX_JSON_BODY + 1))):
        assert r.headers["x-frame-options"] == "DENY" and r.headers["x-content-type-options"] == "nosniff"
        assert "script-src 'self'" in r.headers["content-security-policy"]


def test_the_hosted_site_has_no_api_docs_page(hosted):
    assert "swagger" not in hosted.get("/docs").text.lower() and "redoc" not in hosted.get("/redoc").text.lower()


def test_api_docs_are_on_in_development_and_can_be_switched(client):
    assert "swagger" in client.get("/docs").text.lower()
    assert create_app(get_settings().model_copy(update={"api_docs": False})).docs_url is None


def test_the_container_writes_no_access_log():
    """uvicorn's access log would record the password-reset token in the query string."""
    script = (Path(__file__).parents[2] / "docker" / "start.sh").read_text()
    assert "--no-access-log" in next(line for line in script.splitlines() if line.startswith("exec uvicorn"))
