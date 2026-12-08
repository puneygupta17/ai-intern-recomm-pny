"""Authentication: FR-S-01, FR-S-02, FR-R-01, FR-R-02, FR-A-01/BR-07, FR-A-04, NFR-09."""

from tests.helpers import API, PASSWORD, error_code, ok


def register(client, **overrides):
    payload = {"role": "student", "full_name": "Asha Verma", "email": "Asha@Example.com", "password": PASSWORD}
    payload.update(overrides)
    return client.post(f"{API}/auth/register", json=payload)


def test_register_student_and_login(client):
    user = ok(register(client), 201)
    assert user["email"] == "asha@example.com" and user["role"] == "student" and user["is_active"]
    assert "password" not in str(user) and user["approval_status"] is None
    body = ok(client.post(f"{API}/auth/login", json={"email": "ASHA@example.com", "password": PASSWORD}))
    assert body["token_type"] == "bearer" and body["expires_in"] == 3600
    me = ok(client.get(f"{API}/auth/me", headers={"Authorization": f"Bearer {body['access_token']}"}))
    assert me["id"] == user["id"]


def test_duplicate_email_is_rejected(client):
    ok(register(client), 201)
    r = register(client, email="asha@example.COM")
    assert r.status_code == 409 and error_code(r) == "EMAIL_EXISTS"


def test_short_password_and_admin_role_are_rejected(client):
    r = register(client, password="short")
    assert r.status_code == 422 and error_code(r) == "VALIDATION_ERROR"
    assert any(d["field"] == "password" for d in r.json()["error"]["details"])
    r = register(client, role="admin")  # BR-07: no public admin registration
    assert r.status_code == 422


def test_recruiter_needs_company_and_starts_pending(client):
    assert register(client, role="recruiter").status_code == 422
    user = ok(register(client, role="recruiter", company={"name": "Acme Labs", "website": "https://acme.example"}),
              201)
    assert user["approval_status"] == "pending"


def test_wrong_password_and_unknown_email_get_the_same_generic_error(client):
    ok(register(client), 201)
    wrong = client.post(f"{API}/auth/login", json={"email": "asha@example.com", "password": "wrong-password"})
    unknown = client.post(f"{API}/auth/login", json={"email": "nobody@example.com", "password": "wrong-password"})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()
    assert error_code(wrong) == "INVALID_CREDENTIALS"


def test_login_is_throttled_after_five_failures(client):
    ok(register(client), 201)
    for _ in range(5):
        assert client.post(f"{API}/auth/login", json={"email": "asha@example.com", "password": "nope"}).status_code == 401
    r = client.post(f"{API}/auth/login", json={"email": "asha@example.com", "password": PASSWORD})
    assert r.status_code == 429 and error_code(r) == "RATE_LIMITED"


def test_missing_bad_and_tampered_tokens(client, f):
    assert error_code(client.get(f"{API}/auth/me")) == "UNAUTHENTICATED"
    assert client.get(f"{API}/auth/me", headers={"Authorization": "Bearer nonsense"}).status_code == 401
    s = f.student()
    head, payload, sig = s.token.split(".")
    tampered = f"{head}.{payload}.{sig[:-2]}AA"
    assert client.get(f"{API}/auth/me", headers={"Authorization": f"Bearer {tampered}"}).status_code == 401


def test_deactivated_user_is_rejected_on_next_request_and_at_login(client, f):
    s = f.student()
    ok(s.get("/auth/me"))
    ok(f.admin().patch(f"/admin/users/{s.id}", json={"is_active": False}))
    r = s.get("/auth/me")
    assert r.status_code == 403 and error_code(r) == "ACCOUNT_DEACTIVATED"
    r = client.post(f"{API}/auth/login", json={"email": s.user["email"], "password": PASSWORD})
    assert r.status_code == 403 and error_code(r) == "ACCOUNT_DEACTIVATED"


def test_wrong_role_gets_403(f):
    s = f.student()
    r = s.get("/admin/users")
    assert r.status_code == 403 and error_code(r) == "FORBIDDEN"
    assert s.get("/recruiter/internships").status_code == 403
