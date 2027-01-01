"""Health, reference data, error format (NFR-20), request IDs and logging (design §9.2, §9.3)."""

import logging

from fastapi.testclient import TestClient

from app.core.config import get_settings
from tests.helpers import API, PASSWORD, ok


def test_health_reports_db_and_fallback_model(client):
    assert ok(client.get(f"{API}/health")) == {"status": "ok", "db": "ok", "model": "tfidf-fallback", "version": None}


def test_meta_options_are_public(client):
    body = ok(client.get(f"{API}/meta/options"))
    assert body["degrees"][0] == {"id": 1, "name": "B.Tech"} and body["work_modes"] == ["onsite", "remote", "hybrid"]
    assert {"id", "name", "state"} == set(body["cities"][0])


def test_skills_endpoint_requires_login(client):
    assert client.get(f"{API}/skills").status_code == 401


def test_error_bodies_share_one_shape(client):
    for r, status, code in ((client.get(f"{API}/no-such-route"), 404, "NOT_FOUND"),
                            (client.delete(f"{API}/auth/login"), 405, "METHOD_NOT_ALLOWED"),
                            (client.post(f"{API}/auth/login", json={"email": "not-an-email"}), 422,
                             "VALIDATION_ERROR")):
        assert r.status_code == status
        assert set(r.json()) == {"error"} and set(r.json()["error"]) == {"code", "message", "details"}
        assert r.json()["error"]["code"] == code
    fields = {d["field"] for d in client.post(f"{API}/auth/login", json={}).json()["error"]["details"]}
    assert fields == {"email", "password"}


def test_request_id_is_returned_and_echoed(client):
    assert len(client.get(f"{API}/health").headers["X-Request-ID"]) == 12
    assert client.get(f"{API}/health", headers={"X-Request-ID": "trace-123"}).headers["X-Request-ID"] == "trace-123"
    assert client.get(f"{API}/health", headers={"X-Request-ID": "bad id!"}).headers["X-Request-ID"] != "bad id!"


def test_unhandled_error_is_500_without_stack_trace(app):
    @app.get("/boom")
    def boom():
        raise RuntimeError("secret internals")

    with TestClient(app, raise_server_exceptions=False) as c:
        r = c.get("/boom")
    assert r.status_code == 500 and r.json()["error"]["code"] == "INTERNAL_ERROR"
    assert "secret internals" not in r.text and "Traceback" not in r.text
    assert r.json()["error"]["details"]["request_id"] == r.headers["X-Request-ID"]


def test_oversized_body_is_refused_from_content_length(f):
    s = f.student()
    too_big = get_settings().max_upload_mb * 1024 * 1024 + 200 * 1024
    r = s.post("/students/me/resume", content=b"x", headers={"Content-Length": str(too_big),
                                                              "Content-Type": "application/pdf"})
    assert r.status_code == 413 and r.json()["error"]["code"] == "FILE_TOO_LARGE"


def test_passwords_and_tokens_never_reach_the_logs(client, f, caplog):
    caplog.set_level(logging.DEBUG)
    s = f.student()
    client.post(f"{API}/auth/login", json={"email": s.user["email"], "password": PASSWORD})
    s.get("/auth/me")
    text = "\n".join(r.getMessage() for r in caplog.records)
    assert PASSWORD not in text and s.token not in text


def test_values_the_database_cannot_hold_are_422(f):
    """Too large for the column, or a NUL character: refused like any other invalid value, and nothing is saved."""
    s = f.student()
    huge, nul = 10**20, "a\x00b"
    responses = [f.client.get(f"{API}/internships/{huge}", headers=s.headers),
                 f.client.get(f"{API}/internships", params={"page": 10**19}, headers=s.headers),
                 f.client.get(f"{API}/skills", params={"q": nul}, headers=s.headers),
                 f.client.put(f"{API}/students/me/profile", json={"degree_id": 32768}, headers=s.headers),
                 f.client.post(f"{API}/auth/register", json={"role": "student", "full_name": nul,
                                                             "email": "nul@example.com", "password": "password-1"})]
    for r in responses:
        assert r.status_code == 422 and r.json()["error"]["code"] == "VALIDATION_ERROR", r.text
