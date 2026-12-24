"""Security checks over HTTP against the running QA site (docs/05_testing.md section 5).

Every account is created here; seeded accounts are never changed. The list of operations comes from the running
server's own /openapi.json, so a new endpoint is checked automatically.
"""

from __future__ import annotations

import io
import re
import uuid
from urllib.parse import unquote

import env as qa_env
import httpx
import jwt
import pytest

PREFIX = "/api/v1"
# The only operations that may be used without logging in
PUBLIC = {("GET", "/health"), ("GET", "/meta/options"), ("POST", "/auth/register"), ("POST", "/auth/login"),
          ("POST", "/auth/forgot-password"), ("POST", "/auth/reset-password"),
          ("POST", "/auth/refresh"), ("POST", "/auth/logout")}
ANY_ROLE = {("GET", "/auth/me"), ("GET", "/skills")}
MISSING_ID = "2000000000"  # no row has this id, so a check that wrongly gets through changes nothing
XSS = '<img src="x" onerror="window.hacked=1"><script>window.hacked=1</script>'
LEAKS = re.compile(r"Traceback|sqlalchemy|psycopg|SELECT .* FROM|site-packages|/Volumes/|/Users/|\.py\b", re.I)


# ----------------------------------------------------------------------------- helpers
@pytest.fixture(scope="module")
def operations(site) -> list[tuple[str, str]]:
    """Every (method, path) of the API, without the /api/v1 prefix."""
    paths = httpx.get(site + "/openapi.json").json()["paths"]
    return [(method.upper(), path.removeprefix(PREFIX)) for path, item in paths.items() for method in item
            if method in ("get", "post", "put", "patch", "delete")]


@pytest.fixture(scope="module")
def student(make_student):
    return make_student()


@pytest.fixture(scope="module")
def recruiter(make_recruiter):
    return make_recruiter()


@pytest.fixture(scope="module")
def other_recruiter(make_recruiter):
    return make_recruiter()


@pytest.fixture(scope="module")
def application(api, student, recruiter, make_posting) -> dict:
    """The student's application to the recruiter's posting, with a resume."""
    posting = make_posting(recruiter)
    upload(api, student, pdf())
    r = api.post(f"/internships/{posting['id']}/applications", headers=student.headers, json={"cover_note": "Hello"})
    assert r.status_code == 201, r.text
    return r.json()


def fill(path: str) -> str:
    return re.sub(r"\{\w+\}", MISSING_ID, path)


def role_of(path: str) -> str:
    if path.startswith("/admin/"):
        return "admin"
    return "recruiter" if path.startswith(("/recruiter/", "/recruiters/")) else "student"


def assert_error(r: httpx.Response, status: int, code: str | None = None) -> None:
    assert r.status_code == status, r.text
    assert set(r.json()["error"]) == {"code", "message", "details"}
    assert code is None or r.json()["error"]["code"] == code
    assert not LEAKS.search(r.text), r.text


def pdf(text: str = "Synthetic resume. Skills: Python, SQL.") -> bytes:
    from fpdf import FPDF
    doc, out = FPDF(), io.BytesIO()
    doc.add_page()
    doc.set_font("Helvetica", size=11)
    doc.multi_cell(0, 6, text)
    doc.output(out)
    return out.getvalue()


def upload(api, account, data: bytes, name: str = "resume.pdf", mime: str = "application/pdf") -> httpx.Response:
    return api.post("/students/me/resume", headers=account.headers, files={"file": (name, data, mime)})


def all_keys(value) -> set[str]:
    """Every key at any depth of a JSON value."""
    if isinstance(value, dict):
        return set(value) | set().union(*map(all_keys, value.values()))
    return set().union(*map(all_keys, value)) if isinstance(value, list) else set()


# ----------------------------------------------------------------------------- authentication
@pytest.mark.tc("TC-049")
def test_every_operation_except_the_public_list_needs_a_token(api, operations):
    assert PUBLIC <= set(operations)
    protected = [op for op in operations if op not in PUBLIC]
    assert len(protected) >= 50
    answers = {(m, p): api.request(m, fill(p)) for m, p in protected}
    assert {op: r.status_code for op, r in answers.items() if r.status_code != 401} == {}
    assert {r.json()["error"]["code"] for r in answers.values()} == {"UNAUTHENTICATED"}


@pytest.mark.tc("TC-049")
@pytest.mark.parametrize("kind", ["tampered role", "tampered signature", "wrong key", "alg none", "extended expiry", "junk"])
def test_forged_tokens_are_refused(api, student, kind):
    claims = jwt.decode(student.token, options={"verify_signature": False})
    head, _, signature = student.token.split(".")

    def with_claims(**changes) -> str:  # new claims under the old signature
        return ".".join([head, jwt.encode({**claims, **changes}, "x" * 32).split(".")[1], signature])

    token = {"tampered role": with_claims(role="admin"),
             "tampered signature": student.token[:-10] + student.token[-10:][::-1],
             "wrong key": jwt.encode(claims, "not-the-real-key-" * 3, algorithm="HS256"),
             "alg none": jwt.encode(claims, None, algorithm="none"),
             "extended expiry": with_claims(exp=claims["exp"] + 86400),
             "junk": "not.a.token"}[kind]
    assert api.get("/auth/me", headers=student.headers).status_code == 200  # the real one works
    assert_error(api.get("/auth/me", headers={"Authorization": f"Bearer {token}"}), 401, "UNAUTHENTICATED")


@pytest.mark.tc("TC-049")
def test_token_lives_60_minutes_and_holds_no_personal_data(student):
    claims = jwt.decode(student.token, options={"verify_signature": False})
    assert 3599 < claims["exp"] - claims["iat"] <= 3600  # "iat" has a fraction, "exp" is a whole second
    assert set(claims) == {"sub", "role", "iat", "exp"}


@pytest.mark.tc("TC-053")
def test_login_is_throttled_the_same_way_for_known_and_unknown_emails(api, make_student):
    def attempts(email: str) -> list[tuple]:
        tries = [email, email.upper(), email, email.upper(), email, email]
        answers = [api.post("/auth/login", json={"email": e, "password": "wrong-password"}) for e in tries]
        return [(r.status_code, r.json()) for r in answers]

    victim = make_student(complete=False)
    known, unknown = attempts(victim.email), attempts(f"qa-nobody-{uuid.uuid4().hex}@qa.example")
    assert [status for status, _ in known] == [401] * 5 + [429]
    assert known == unknown
    # Even the right password must wait
    r = api.post("/auth/login", json={"email": victim.email, "password": victim.password})
    assert_error(r, 429, "RATE_LIMITED")


def test_password_reset_does_not_reveal_which_emails_exist(api, make_student):
    known = api.post("/auth/forgot-password", json={"email": make_student(complete=False).email})
    unknown = api.post("/auth/forgot-password", json={"email": f"qa-nobody-{uuid.uuid4().hex}@qa.example"})
    assert (known.status_code, known.json()) == (unknown.status_code, unknown.json())
    assert known.status_code == 202
    r = api.post("/auth/reset-password", json={"token": "guess" * 8, "password": "a-new-password"})
    assert_error(r, 400, "INVALID_RESET_TOKEN")


# ----------------------------------------------------------------------------- authorisation
@pytest.mark.tc("TC-050")
def test_wrong_role_is_refused_everywhere(api, operations, student, recruiter, admin):
    wrong = {}
    for method, path in operations:
        if (method, path) in PUBLIC | ANY_ROLE:
            continue
        for account in (student, recruiter, admin):
            if account.user["role"] != role_of(path):
                status = api.request(method, fill(path), headers=account.headers).status_code
                if status != 403:
                    wrong[account.user["role"], method, path] = status
    assert wrong == {}


@pytest.mark.tc("TC-050")
def test_right_role_can_read(api, operations, student, recruiter, admin):
    accounts = {"student": student, "recruiter": recruiter, "admin": admin}
    refused = [p for m, p in operations if m == "GET" and (m, p) not in PUBLIC
               and api.get(fill(p), headers=accounts[role_of(p)].headers).status_code not in (200, 404)]
    assert refused == []


@pytest.mark.tc("TC-050", "TC-073")
def test_another_recruiters_posting_and_applicants_are_404(api, application, recruiter, other_recruiter):
    posting = f"/recruiter/internships/{application['internship']['id']}"
    applicant = f"/recruiter/applications/{application['id']}"
    for path in (posting, f"{posting}/applicants", applicant, f"{applicant}/resume"):
        assert api.get(path, headers=recruiter.headers).status_code == 200, path
        assert_error(api.get(path, headers=other_recruiter.headers), 404, "NOT_FOUND")
    h = other_recruiter.headers
    assert_error(api.patch(posting, headers=h, json={"title": "Taken over"}), 404, "NOT_FOUND")
    assert_error(api.post(f"{posting}/close", headers=h), 404, "NOT_FOUND")
    assert_error(api.patch(f"{applicant}/status", headers=h, json={"status": "rejected"}), 404, "NOT_FOUND")
    assert api.get(applicant, headers=recruiter.headers).json()["status"] == "applied"  # nothing changed


@pytest.mark.tc("TC-050")
def test_another_students_application_and_resume_are_out_of_reach(api, application, student, make_student):
    other = make_student(complete=False)
    assert_error(api.post(f"/applications/{application['id']}/withdraw", headers=other.headers), 404, "NOT_FOUND")
    assert_error(api.get("/students/me/resume/file", headers=other.headers), 404, "NOT_FOUND")
    assert api.get("/students/me/applications", headers=other.headers).json()["total"] == 0
    mine = api.get("/students/me/applications", headers=student.headers).json()["items"]
    assert [a["status"] for a in mine if a["id"] == application["id"]] == ["applied"]


# ----------------------------------------------------------------------------- mass assignment
def test_registration_ignores_fields_that_give_power(api, login):
    def body(role: str) -> dict:
        return {"role": role, "full_name": "QA Mass", "email": f"qa-mass-{uuid.uuid4().hex[:10]}@qa.example",
                "password": qa_env.password(), "company": {"name": f"QA Mass {uuid.uuid4().hex[:8]}"},
                "approval_status": "approved", "is_active": False, "is_admin": True, "id": 1}

    assert_error(api.post("/auth/register", json=body("admin")), 422, "VALIDATION_ERROR")
    data = body("recruiter")
    assert api.post("/auth/register", json=data).status_code == 201
    account = login(data["email"])
    user = account.user
    assert (user["role"], user["approval_status"], user["is_active"]) == ("recruiter", "pending", True)
    assert user["id"] != 1
    api.put("/recruiters/me", headers=account.headers, json={"approval_status": "approved", "role": "admin"})
    me = api.get("/auth/me", headers=account.headers).json()
    assert (me["role"], me["approval_status"]) == ("recruiter", "pending")


def test_student_cannot_change_role_or_owner_through_the_profile(api, make_student):
    account = make_student(complete=False)
    api.put("/students/me/profile", headers=account.headers,
            json={"institution": "QA College", "role": "admin", "user_id": 1, "is_active": False})
    assert api.get("/auth/me", headers=account.headers).json() == account.user


def test_recruiter_cannot_publish_or_relabel_a_posting(api, recruiter, make_posting):
    forged = {"status": "open", "source": "greenhouse", "posted_by_id": 1, "external_url": "https://evil.example"}
    posting = make_posting(recruiter, approve=False, **forged)
    api.patch(f"/recruiter/internships/{posting['id']}", headers=recruiter.headers, json=forged)
    now = api.get(f"/recruiter/internships/{posting['id']}", headers=recruiter.headers).json()
    assert (now["status"], now["source"], now["external_url"]) == ("pending_approval", "recruiter", None)


def test_student_cannot_set_the_status_of_an_application(api, make_student, recruiter, make_posting):
    r = api.post(f"/internships/{make_posting(recruiter)['id']}/applications", headers=make_student().headers,
                 json={"cover_note": "Hi", "status": "selected", "student_id": 1})
    assert (r.status_code, r.json()["status"]) == (201, "applied")


# ----------------------------------------------------------------------------- browser protection
@pytest.mark.parametrize("path", ["/", "/login", "/student/recommendations", "/admin", "/no-such-page", "/theme-init.js"])
def test_pages_send_security_headers(site, path):
    h = httpx.get(site + path).headers
    csp = dict(part.strip().split(" ", 1) for part in h["content-security-policy"].split(";") if part.strip())
    assert csp["script-src"] == "'self'"  # no inline scripts, no other sites
    assert (csp["object-src"], csp["frame-ancestors"], csp["default-src"]) == ("'none'", "'none'", "'self'")
    assert (h["x-content-type-options"], h["x-frame-options"]) == ("nosniff", "DENY")
    assert h["referrer-policy"] == "same-origin"


@pytest.mark.parametrize("origin", ["https://evil.example", "null", "http://127.0.0.1:8012.evil.example"])
def test_foreign_origin_gets_no_cors_permission(api, student, origin):
    simple = api.get("/auth/me", headers={**student.headers, "Origin": origin})
    preflight = api.options("/auth/me", headers={"Origin": origin, "Access-Control-Request-Method": "GET",
                                                 "Access-Control-Request-Headers": "authorization"})
    assert "access-control-allow-origin" not in simple.headers
    assert "access-control-allow-origin" not in preflight.headers
    assert preflight.status_code == 400


def test_stored_script_text_is_shown_as_text(api, new_page, login, recruiter, make_posting):
    """Script text in a title, description, name, college and cover note is displayed, never run."""
    posting = make_posting(recruiter, title=f"QA {XSS}", description=f"{XSS} {'Synthetic description. ' * 4}")
    data = {"role": "student", "full_name": XSS, "email": f"qa-xss-{uuid.uuid4().hex[:10]}@qa.example",
            "password": qa_env.password()}
    assert api.post("/auth/register", json=data).status_code == 201
    applicant = login(data["email"])
    api.put("/students/me/profile", headers=applicant.headers, json={"institution": XSS})
    r = api.post(f"/internships/{posting['id']}/applications", headers=applicant.headers, json={"cover_note": XSS})
    assert r.status_code == 201, r.text

    def assert_inert(page) -> None:
        assert page.locator('img[src="x"]').count() == 0  # it never became an element
        assert page.evaluate("window.hacked") is None

    page = new_page(applicant)
    page.goto(f"/student/internships/{posting['id']}")
    page.get_by_role("heading", level=1).filter(has_text=XSS).wait_for()
    page.get_by_text(f"{XSS} Synthetic description.").first.wait_for()
    assert_inert(page)

    page = new_page(recruiter)
    page.goto(f"/recruiter/internships/{posting['id']}/applicants")
    page.get_by_role("button", name="View").click()
    dialog = page.get_by_role("dialog")
    dialog.get_by_text("Cover note", exact=True).wait_for()
    assert dialog.inner_text().count(XSS) == 3  # name, college and cover note
    assert_inert(page)


def test_company_website_cannot_be_a_script_link(api, recruiter):
    for url in ("javascript:alert(1)", "data:text/html,<script>alert(1)</script>"):
        r = api.put("/recruiters/me", headers=recruiter.headers, json={"company": {"website": url}})
        assert_error(r, 422, "VALIDATION_ERROR")


# ----------------------------------------------------------------------------- input handling
def test_search_treats_wildcards_and_quotes_as_plain_text(api, student, recruiter, make_posting):
    tag = uuid.uuid4().hex[:10]
    make_posting(recruiter, title=f"O'Brien 100% {tag}")

    def found(q: str) -> int:
        r = api.get("/internships", headers=student.headers, params={"q": q})
        assert r.status_code == 200, r.text
        return r.json()["total"]

    assert found(tag) == found(f"O'Brien 100% {tag}") == 1
    for q in (f"{tag[:4]}%{tag[-3:]}", f"{tag[:-1]}_", f"{tag}' OR '1'='1", f"{tag}'; DROP TABLE users; --", f"{tag}\\"):
        assert found(q) == 0, q


@pytest.mark.parametrize(("path", "params"), [
    ("/internships/99999999999999999999", {}),
    ("/internships", {"skill_id": 10**20}),
    ("/internships", {"min_stipend": 10**12}),
    ("/internships", {"page": 10**19}),
    ("/internships", {"q": "a\x00b"}),
    ("/skills", {"q": "\x00"}),
], ids=["huge-id", "huge-filter", "huge-stipend", "huge-page", "nul-in-search", "nul-in-skill-search"])
def test_strange_input_is_not_a_server_error(student, path, params):
    # its own connection: after an unhandled error the server closes the one it used
    r = httpx.get(qa_env.API_URL + path, params=params, headers=student.headers, timeout=30)
    assert not LEAKS.search(r.text), r.text
    assert r.status_code < 500, r.text


def test_errors_do_not_reveal_internals(api, site, student):
    assert_error(api.get("/internships/abc", headers=student.headers), 422, "VALIDATION_ERROR")
    assert_error(api.get(f"/internships/{MISSING_ID}", headers=student.headers), 404, "NOT_FOUND")
    assert_error(api.get("/no-such-address"), 404, "NOT_FOUND")
    r = api.post("/auth/login", content=b"{broken", headers={"Content-Type": "application/json"})
    assert_error(r, 422, "VALIDATION_ERROR")
    for path in ("/%2e%2e/env.json", "/..%2fenv.json", "/assets/%2e%2e/%2e%2e/env.json"):
        r = httpx.get(site + path)
        assert r.status_code == 404 or 'id="root"' in r.text  # the app's own page, never a file from the server


# ----------------------------------------------------------------------------- resume upload
@pytest.mark.tc("TC-052")
@pytest.mark.parametrize(("data", "name", "mime", "status"), [
    (b"MZ" + b"\0" * 200, "resume.pdf", "application/pdf", 415),
    (b"PK\x03\x04", "resume.docx", "application/vnd.openxmlformats-officedocument.wordprocessingml.document", 415),
    (b"%PDF-1.4", "resume.pdf.exe", "application/pdf", 415),
    (b"%PDF-1.4", "resume.pdf", "text/html", 415),
    (b"%PDF-1.4 cut off", "resume.pdf", "application/pdf", 422),
    (b"%PDF-" + b"0" * (5 * 1024 * 1024), "resume.pdf", "application/pdf", 413),
    (b"%PDF-" + b"0" * (6 * 1024 * 1024), "resume.pdf", "application/pdf", 413),
], ids=["renamed-exe", "docx", "wrong-extension", "wrong-type", "truncated", "just-over-5MB", "6MB"])
def test_bad_resume_is_refused(make_student, data, name, mime, status):
    account = make_student(complete=False)
    with httpx.Client(base_url=qa_env.API_URL, timeout=30) as client:  # a refused body can close the connection
        assert_error(upload(client, account, data, name, mime), status)
    r = httpx.get(qa_env.API_URL + "/students/me/resume", headers=account.headers)
    assert r.status_code == 404  # nothing was stored


@pytest.mark.tc("TC-052")
def test_resume_file_name_cannot_carry_a_path_or_a_header(api, make_student):
    account = make_student(complete=False)
    r = upload(api, account, pdf(), name='../../etc/..\\cv";\r\nSet-Cookie: a=b.pdf')
    assert r.status_code == 201, r.text
    r = api.get("/students/me/resume/file", headers=account.headers)
    header = r.headers["content-disposition"]
    assert re.fullmatch(r"attachment; filename\*=utf-8''[\w.%~-]+", header)
    name = unquote(header.split("''")[1])
    assert "/" not in name and "\\" not in name and name.endswith(".pdf")
    assert "set-cookie" not in r.headers
    assert (r.headers["content-type"], r.headers["x-content-type-options"]) == ("application/pdf", "nosniff")


# ----------------------------------------------------------------------------- private data
def test_no_response_contains_password_or_token_fields(api, operations, application, student, recruiter, admin):
    accounts = {"student": student, "recruiter": recruiter, "admin": admin}
    ids = {"{internship_id}": application["internship"]["id"], "{application_id}": application["id"]}
    for method, path in operations:
        if method != "GET":
            continue
        url = re.sub(r"\{\w+\}", lambda m: str(ids[m.group()]), path)
        r = api.get(url, headers=accounts[role_of(path)].headers)
        assert r.status_code == 200, f"{path}: {r.text}"
        if r.headers["content-type"] == "application/json":
            assert not {k for k in all_keys(r.json()) if "password" in k or "token" in k}, path
            assert "$argon2" not in r.text, path


def test_people_see_only_the_personal_data_they_need(api, application, student, recruiter):
    posting = application["internship"]["id"]
    for path in (f"/internships/{posting}", "/internships", "/students/me/applications"):
        text = api.get(path, headers=student.headers).text
        assert recruiter.email not in text and "posted_by" not in text, path
    shown = api.get(f"/recruiter/applications/{application['id']}", headers=recruiter.headers).json()["student"]
    assert set(shown) == {"id", "full_name", "email", "institution", "degree", "branch", "year_of_study", "cgpa"}
