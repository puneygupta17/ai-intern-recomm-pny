"""NFR-05 / NFR-06 (TC-049, TC-050): every endpoint × every caller.

The route list comes from the app itself, so a new endpoint that is not classified here fails the test
instead of silently going unchecked. For each protected endpoint:
  * no token          → 401 UNAUTHENTICATED
  * each wrong role   → 403 FORBIDDEN
  * the right role    → neither 401 nor 403 (the request may still be 404/422: ids and bodies are dummies)
"""

import re

import pytest

from tests.helpers import error_code

PREFIX = "/api/v1"
PUBLIC = {("POST", "/auth/register"), ("POST", "/auth/login"), ("POST", "/auth/forgot-password"),
          ("POST", "/auth/reset-password"), ("POST", "/auth/refresh"), ("POST", "/auth/logout"),
          ("GET", "/health"), ("GET", "/meta/options")}
ANY_ROLE = {("GET", "/auth/me"), ("GET", "/skills")}
ROLES = ("student", "recruiter", "admin")


def owner_role(path: str) -> str:
    """The one role allowed on a role-specific endpoint (design §6.3)."""
    if path.startswith(("/students/", "/internships", "/applications/")):
        return "student"
    if path.startswith(("/recruiters/", "/recruiter/")):
        return "recruiter"
    if path.startswith("/admin/"):
        return "admin"
    raise AssertionError(f"endpoint {path} is not classified in the access matrix")


def all_routes(app) -> list[tuple[str, str]]:
    routes = []
    for path, operations in app.openapi()["paths"].items():
        for method in operations:
            routes.append((method.upper(), path.removeprefix(PREFIX)))
    return sorted(routes)


@pytest.fixture
def actors(f):
    return {"student": f.student(), "recruiter": f.recruiter(approved=True), "admin": f.admin()}


def call(client, method, path, headers=None):
    url = PREFIX + re.sub(r"\{[^}]+\}", "999999", path)
    body = {"json": {}} if method in ("POST", "PUT", "PATCH") else {}
    return client.request(method, url, headers=headers or {}, **body)


def test_every_endpoint_is_in_the_matrix(app):
    routes = all_routes(app)
    assert len(routes) == 60  # design §6 + §10.2; update both if an endpoint is added
    for method, path in routes:
        if (method, path) not in PUBLIC | ANY_ROLE:
            owner_role(path)  # raises for an unclassified endpoint


def test_protected_endpoints_need_a_token(app, client):
    checked = 0
    for method, path in all_routes(app):
        if (method, path) in PUBLIC:
            continue
        r = call(client, method, path)
        assert r.status_code == 401 and error_code(r) == "UNAUTHENTICATED", (method, path, r.status_code)
        checked += 1
    assert checked == 52


def test_each_role_reaches_only_its_own_endpoints(app, client, actors):
    checked = 0
    for method, path in all_routes(app):
        if (method, path) in PUBLIC:
            continue
        allowed = set(ROLES) if (method, path) in ANY_ROLE else {owner_role(path)}
        for role in ROLES:
            r = call(client, method, path, actors[role].headers)
            if role in allowed:
                assert r.status_code not in (401, 403), (role, method, path, r.status_code, r.text[:200])
            else:
                assert r.status_code == 403 and error_code(r) == "FORBIDDEN", (role, method, path, r.status_code)
            checked += 1
    assert checked == 52 * 3
