"""The website's HttpOnly login cookie, and the request limits per address and per user (design §9.1, §10.2)."""

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.core import cookies
from app.core.config import Settings, get_settings
from app.core.limits import RateLimitMiddleware
from app.core.security import RESUMES_PER_USER
from app.main import create_app
from tests.helpers import API, PASSWORD, error_code, ok

WEB = {"X-Client": "web"}


def web_login(client, user, **extra):
    return client.post(f"{API}/auth/login", headers=WEB, json={"email": user["email"], "password": PASSWORD, **extra})


def test_the_website_gets_the_token_only_in_a_protected_cookie(client, f):
    r = web_login(client, f.student().user, remember=True)
    body = ok(r)
    assert body["access_token"] is None and body["refresh_token"] is None
    cookie = r.headers["set-cookie"]
    for part in ("irs_session=", "HttpOnly", "SameSite=strict", "Path=/api/v1", f"Max-Age={body['expires_in']}"):
        assert part in cookie
    assert "Secure" not in cookie  # local development has no https


def test_the_cookie_is_https_only_on_an_https_site(client, f, monkeypatch):
    user = f.student().user
    https = get_settings().model_copy(update={"frontend_base_url": "https://site.example"})
    monkeypatch.setattr(cookies, "get_settings", lambda: https)
    assert "; Secure" in web_login(client, user).headers["set-cookie"]


def test_the_cookie_logs_in_and_logout_removes_it(client, f):
    s = f.student()
    web_login(client, s.user)
    assert ok(client.get(f"{API}/auth/me", headers=WEB))["id"] == s.id
    r = client.post(f"{API}/auth/logout", headers=WEB)
    assert r.status_code == 204 and "Max-Age=0" in r.headers["set-cookie"]
    assert client.get(f"{API}/auth/me", headers=WEB).status_code == 401


def test_the_cookie_alone_is_not_a_login(client, f):
    """What another website can make a browser send: the cookie, without our header (CSRF)."""
    web_login(client, f.student().user)
    assert client.get(f"{API}/auth/me").status_code == 401
    assert client.post(f"{API}/students/me/delete-account", json={"password": PASSWORD}).status_code == 401


def test_only_our_own_origins_may_send_the_header_and_cookie(client):
    ask = {"Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "x-client"}
    ours = client.options(f"{API}/auth/me", headers={"Origin": get_settings().cors_origins[0], **ask})
    assert ours.status_code == 200 and ours.headers["access-control-allow-credentials"] == "true"
    foreign = client.options(f"{API}/auth/me", headers={"Origin": "https://evil.example", **ask})
    assert foreign.status_code == 400 and "access-control-allow-origin" not in foreign.headers


def test_every_origin_is_not_an_accepted_setting():
    with pytest.raises(ValidationError):
        Settings(cors_origins=["*"])


def test_the_mobile_app_still_gets_tokens_and_no_cookie(client, f):
    r = client.post(f"{API}/auth/login", json={"email": f.student().user["email"], "password": PASSWORD, "remember": True})
    assert ok(r)["access_token"] and r.json()["refresh_token"] and "set-cookie" not in r.headers


def test_api_answers_are_not_cached(client, f):
    assert f.student().get("/auth/me").headers["cache-control"] == "no-store"


def test_an_address_over_the_limit_gets_429_until_the_next_minute(monkeypatch):
    monkeypatch.setattr("app.core.deps.CLIENT_IP_HEADER", "x-test-ip")
    now = [120.0]
    app = create_app(get_settings().model_copy(update={"rate_limit_per_minute": 3}))
    next(m for m in app.user_middleware if m.cls is RateLimitMiddleware).kwargs["clock"] = lambda: now[0]
    with TestClient(app) as c:
        def ask(ip: str):
            return c.get(f"{API}/meta/options", headers={"x-test-ip": ip, "Origin": get_settings().cors_origins[0]})

        assert [ask("203.0.113.7").status_code for _ in range(3)] == [200] * 3
        now[0] = 150.0
        r = ask("203.0.113.7")
        assert r.status_code == 429 and error_code(r) == "RATE_LIMITED" and r.headers["Retry-After"] == "30"
        assert "access-control-allow-origin" in r.headers  # so the website can read the message
        assert ask("203.0.113.8").status_code == 200
        now[0] = 180.0
        assert ask("203.0.113.7").status_code == 200


def test_resume_uploads_are_limited_per_student(client, f):
    first, second = f.student(), f.student()

    def upload(student):
        return student.post("/students/me/resume", files={"file": ("cv.txt", b"x", "text/plain")}).status_code

    assert [upload(first) for _ in range(RESUMES_PER_USER + 1)] == [415] * RESUMES_PER_USER + [429]
    assert upload(second) == 415
