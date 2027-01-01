"""Public pages, sign-up, login, logout, route protection and password reset, in a real browser."""

from __future__ import annotations

import re
import time
import uuid

import env as qa_env
import pytest
from playwright.sync_api import Page, expect

PUBLIC_PAGES = {
    "/": "Find internships in India, and see why they fit you.",
    "/how-it-works": "A ranking you can read",
    "/students": "Know where you stand before you apply",
    "/recruiters": "See the best-fit applicants first",
    "/about": "About and frequently asked questions",
    "/privacy": "What we use, and what we never do",
    "/login": "Welcome back",
    "/register": "Create your account",
    "/forgot-password": "Forgot your password?",
    "/reset-password": "Reset link missing",
}
BAD_LOGIN = "Incorrect email or password."


def new_email() -> str:
    return f"qa-public-{uuid.uuid4().hex[:10]}@qa.example"


def session_cookie(page: Page) -> dict | None:
    """The login cookie. Scripts must not be able to read it, or find the token anywhere else."""
    cookie = next((c for c in page.context.cookies(qa_env.API_URL + "/") if c["name"] == "irs_session"), None)
    if cookie:
        assert cookie["httpOnly"] and cookie["sameSite"] == "Strict"
        assert "irs_session" not in page.evaluate("document.cookie")
        assert cookie["value"] not in page.evaluate("JSON.stringify({...localStorage, ...sessionStorage})")
    return cookie


def expect_title(page: Page, title: str | re.Pattern) -> None:
    expect(page.get_by_role("heading", level=1, name=title)).to_be_visible()


def fill_login(page: Page, email: str, password: str) -> None:
    page.get_by_label("Email", exact=True).fill(email)
    page.get_by_label("Password", exact=True).fill(password)
    page.get_by_role("button", name="Log in", exact=True).click()


def fill_sign_up(page: Page, email: str, password: str) -> None:
    page.get_by_label("Full name").fill("Asha QA")
    page.get_by_label("Email", exact=True).fill(email)
    page.get_by_label("Password", exact=True).fill(password)


def log_out(page: Page) -> None:
    page.get_by_role("button", name="Log out").click()
    page.get_by_role("dialog").get_by_role("button", name="Log out").click()
    expect_title(page, "Welcome back")


def reset_link(email: str) -> str:
    """The link in the reset mail of this account. The mail is written just after the response, so poll for it."""
    pattern = f"*{re.sub(r'[^A-Za-z0-9]+', '_', email)}.txt"
    end = time.monotonic() + 5
    while time.monotonic() < end:
        for mail in qa_env.OUTBOX.glob(pattern):
            if link := re.search(r"http\S+/reset-password\?token=\S+", mail.read_text(encoding="utf-8")):
                return link.group()
        time.sleep(0.05)
    raise AssertionError(f"no reset mail for {email}")


@pytest.mark.parametrize(("path", "title"), PUBLIC_PAGES.items())
def test_public_page_loads_without_errors(new_page, path, title):
    page, problems = new_page(), []
    page.on("console", lambda m: problems.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: problems.append(str(e)))
    page.on("requestfailed", lambda r: problems.append(f"failed: {r.url} {r.failure}"))
    page.on("response", lambda r: problems.append(f"{r.status}: {r.url}") if r.status >= 400 else None)
    page.goto(path, wait_until="networkidle")
    expect_title(page, title)
    assert problems == []


def test_header_and_footer_links(new_page):
    page = new_page()
    page.goto("/")
    main = page.get_by_role("navigation", name="Main")
    for text, path in [("How it works", "/how-it-works"), ("For students", "/students"),
                       ("For recruiters", "/recruiters"), ("About & FAQ", "/about")]:
        main.get_by_role("link", name=text).click()
        expect(page).to_have_url(qa_env.BASE_URL + path)
        expect_title(page, PUBLIC_PAGES[path])

    footer = page.get_by_role("contentinfo")
    for text, path in [("How it works", "/how-it-works"), ("Privacy & fairness", "/privacy"),
                       ("Student sign-up", "/register?role=student"),
                       ("Recruiter sign-up", "/register?role=recruiter"), ("Log in", "/login")]:
        footer.get_by_role("link", name=text).click()
        expect(page).to_have_url(qa_env.BASE_URL + path)
        expect_title(page, PUBLIC_PAGES[path.split("?")[0]])


def test_unknown_address_shows_the_404_page(new_page):
    page = new_page()
    page.goto("/no-such-page")
    expect(page.get_by_role("heading", name="Page not found", level=1)).to_be_visible()
    page.get_by_role("link", name="Go home").click()
    expect_title(page, PUBLIC_PAGES["/"])


def test_dark_mode_is_kept_after_reload(new_page):
    page = new_page(color_scheme="light")
    page.goto("/")
    html = page.locator("html")
    page.get_by_role("button", name="Switch to dark mode").click()
    expect(html).to_have_attribute("data-theme", "dark")
    page.reload()
    expect(html).to_have_attribute("data-theme", "dark")
    page.get_by_role("button", name="Switch to light mode").click()
    expect(html).not_to_have_attribute("data-theme", "dark")


@pytest.mark.tc("TC-001")
def test_student_sign_up(new_page, api):
    email, password = new_email(), qa_env.password()
    page = new_page()
    page.goto("/register")
    fill_sign_up(page, email, "1234567")
    submit = page.get_by_role("button", name="Create account")
    expect(submit).to_be_disabled()  # 7 characters
    short = {"role": "student", "full_name": "Asha QA", "email": email, "password": "1234567"}
    assert api.post("/auth/register", json=short).status_code == 422

    page.get_by_label("Password", exact=True).fill(password)
    submit.click()
    expect(page).to_have_url(qa_env.BASE_URL + "/student")
    expect_title(page, "Welcome, Asha")
    assert session_cookie(page)

    again = new_page()
    again.goto("/register")
    fill_sign_up(again, email, password)
    with again.expect_response("**/auth/register") as response:
        again.get_by_role("button", name="Create account").click()
    assert response.value.status == 409
    expect(again.get_by_role("alert")).to_contain_text("An account with this email already exists.")


@pytest.mark.tc("TC-018")
def test_recruiter_sign_up_waits_for_approval(new_page, api):
    email, password = new_email(), qa_env.password()
    page = new_page()
    page.goto("/register?role=recruiter")
    expect(page.get_by_role("radio", name="Recruiter")).to_be_checked()
    fill_sign_up(page, email, password)
    submit = page.get_by_role("button", name="Create account")
    expect(submit).to_be_disabled()  # no company yet
    no_company = {"role": "recruiter", "full_name": "Asha QA", "email": email, "password": password}
    assert api.post("/auth/register", json=no_company).status_code == 422

    page.get_by_label("Company name").fill(f"QA Public {uuid.uuid4().hex[:8]}")
    submit.click()
    expect(page).to_have_url(qa_env.BASE_URL + "/recruiter")
    expect_title(page, "Your account is awaiting admin approval")


@pytest.mark.tc("TC-028", "TC-076")
def test_nobody_can_sign_up_as_admin(new_page, api):
    page = new_page()
    page.goto("/register")
    radios = page.get_by_role("group", name="I am a").get_by_role("radio")
    expect(radios).to_have_count(2)
    assert [r.get_attribute("value") for r in radios.all()] == ["student", "recruiter"]
    body = {"role": "admin", "full_name": "Asha QA", "email": new_email(), "password": qa_env.password()}
    assert api.post("/auth/register", json=body).status_code == 422


@pytest.mark.tc("TC-002")
def test_login_errors_login_and_logout(new_page, make_student):
    student = make_student(complete=False)
    page = new_page()
    page.goto("/login")
    for email, password in [(student.email, "wrong-password"), (new_email(), student.password)]:
        with page.expect_response("**/auth/login") as response:
            fill_login(page, email, password)
        assert response.value.status == 401
        expect(page.get_by_role("alert")).to_have_text(BAD_LOGIN)  # the same text for both failures
    assert session_cookie(page) is None

    fill_login(page, student.email, student.password)
    expect(page).to_have_url(qa_env.BASE_URL + "/student")
    assert session_cookie(page)

    with page.expect_response("**/auth/logout"):
        log_out(page)
    assert session_cookie(page) is None
    page.goto("/student/profile")
    expect(page).to_have_url(qa_env.BASE_URL + "/login")


def test_protected_page_returns_after_login(new_page, make_student):
    student = make_student(complete=False)
    page = new_page()
    page.goto("/student/saved")
    expect(page).to_have_url(qa_env.BASE_URL + "/login")
    fill_login(page, student.email, student.password)
    expect_title(page, "Saved internships")
    expect(page).to_have_url(qa_env.BASE_URL + "/student/saved")


def test_wrong_role_is_sent_to_own_home(new_page, make_student, make_recruiter):
    cases = [(make_student(complete=False), "/student", ["/admin", "/recruiter"]),
             (make_recruiter(), "/recruiter", ["/admin", "/student/profile"])]
    for account, home, blocked in cases:
        page = new_page(account)
        for path in blocked:
            page.goto(path)
            expect(page).to_have_url(qa_env.BASE_URL + home)
            expect_title(page, re.compile("Welcome|My postings"))


def test_forgot_password_end_to_end(new_page, api, make_student):
    student, new_password = make_student(complete=False), f"New-{uuid.uuid4().hex}"
    page = new_page()
    page.goto("/login")
    page.get_by_role("link", name="Forgot password?").click()
    expect_title(page, "Forgot your password?")
    page.get_by_label("Email", exact=True).fill(student.email)
    page.get_by_role("button", name="Send reset link").click()
    expect(page.get_by_role("status")).to_contain_text("If an account exists for that email")

    link = reset_link(student.email)
    assert link.startswith(qa_env.BASE_URL)

    def choose(password: str) -> None:
        page.goto(link)
        page.get_by_label("New password", exact=True).fill(password)
        page.get_by_label("Confirm new password").fill(password)
        page.get_by_role("button", name="Change password").click()

    choose(new_password)
    expect(page.get_by_role("status")).to_contain_text("Your password has been changed.")
    assert api.get("/auth/me", headers=student.headers).status_code == 401  # earlier sessions end

    choose("Another-password-1")  # the link works only once
    expect(page.get_by_role("alert")).to_contain_text("This reset link is invalid or has expired.")

    page.goto("/login")
    fill_login(page, student.email, student.password)
    expect(page.get_by_role("alert")).to_have_text(BAD_LOGIN)
    fill_login(page, student.email, new_password)
    expect(page).to_have_url(qa_env.BASE_URL + "/student")
