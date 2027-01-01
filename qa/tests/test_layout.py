"""NFR-15 (TC-059): no page scrolls sideways and no control is cut off at 360, 768 and 1440 px.

Pages are those of docs/05_testing.md section 6, plus the other public pages. test_a11y.py uses the same list.
"""

from __future__ import annotations

import pytest
from playwright.sync_api import Page, expect

WIDTHS = (360, 768, 1440)
TABLE = "main table tbody tr"

# name: (role, path, element that exists only when the real content has loaded)
PAGES = {
    "landing": (None, "/", "main h1"),
    "how-it-works": (None, "/how-it-works", "main h1"),
    "for-students": (None, "/students", "main h1"),
    "for-recruiters": (None, "/recruiters", "main h1"),
    "about": (None, "/about", "main h1"),
    "privacy": (None, "/privacy", "main h1"),
    "login": (None, "/login", "main form"),
    "register-student": (None, "/register?role=student", "main form"),
    "register-recruiter": (None, "/register?role=recruiter", "main form"),
    "forgot-password": (None, "/forgot-password", "main form"),
    "reset-password": (None, "/reset-password?token=qa", "main form"),
    "not-found": (None, "/no-such-page", "main .btn-primary"),
    "student-dashboard": ("student", "/student", "main h2"),
    "recommendations": ("student", "/student/recommendations", "main article"),
    "search": ("student", "/student/internships", "main article"),
    "internship-detail": ("student", "/student/internships/{posting}", "main .action-bar"),
    "saved": ("student", "/student/saved", "main article"),
    "applications": ("student", "/student/applications", TABLE),
    "profile": ("student", "/student/profile", "main form"),
    "recruiter-dashboard": ("recruiter", "/recruiter", TABLE),
    "posting-form": ("recruiter", "/recruiter/internships/new", "main form"),
    "posting-edit": ("recruiter", "/recruiter/internships/{posting}/edit", "main form"),
    "applicants": ("recruiter", "/recruiter/internships/{posting}/applicants", TABLE),
    "company-profile": ("recruiter", "/recruiter/profile", "main form"),
    "admin-recruiters": ("admin", "/admin", "#panel-recruiters li"),
    "admin-postings": ("admin", "/admin", "#panel-postings li"),
    "admin-users": ("admin", "/admin", "#panel-users tbody tr"),
    "admin-skills": ("admin", "/admin", "#panel-skills li"),
    "admin-analytics": ("admin", "/admin", "#panel-analytics .card"),
}

# Visible controls that stick out of the viewport and are not inside a sideways scroller.
CUT_OFF = """() => {
  const width = document.documentElement.clientWidth, found = []
  const scrolls = (el) => { for (let p = el.parentElement; p && p !== document.body; p = p.parentElement)
    if (['auto', 'scroll'].includes(getComputedStyle(p).overflowX) && p.scrollWidth > p.clientWidth) return true
    return false }
  for (const el of document.querySelectorAll('button, a[href], input, select, textarea')) {
    const box = el.getBoundingClientRect()
    if (box.width <= 1 || box.height <= 1 || !el.checkVisibility({opacityProperty: true, visibilityProperty: true})) continue
    if ((box.left < -1 || box.right > width + 1) && !scrolls(el))
      found.push(`${el.tagName.toLowerCase()} "${(el.ariaLabel || el.innerText || el.id).trim().slice(0, 40)}" `
        + `x=${Math.round(box.left)}..${Math.round(box.right)}`)
  }
  return found
}"""

# Elements wider than the page, to name the culprit when it scrolls sideways.
TOO_WIDE = """() => [...document.querySelectorAll('body *')]
  .filter((el) => el.getBoundingClientRect().right > document.documentElement.clientWidth + 1)
  .slice(0, 8).map((el) => `${el.tagName.toLowerCase()}.${String(el.getAttribute('class') || '').slice(0, 60)}`)"""


def build_world(api, admin, make_student, make_recruiter, make_posting) -> dict:
    """One account per role, with a saved posting, an application and a pending posting, so no page is empty."""
    student, recruiter = make_student(), make_recruiter()
    posting = make_posting(recruiter)
    applied = make_posting(recruiter)
    make_posting(recruiter, approve=False)
    make_recruiter(approved=False)
    api.put(f"/internships/{posting['id']}/save", headers=student.headers).raise_for_status()
    api.post(f"/internships/{applied['id']}/applications", headers=student.headers,
             json={"cover_note": "QA"}).raise_for_status()
    return {"student": student, "recruiter": recruiter, "admin": admin, None: None,
            "posting": posting["id"], "applied": applied["id"]}


def open_page(new_page, world: dict, name: str, **context) -> Page:
    """Open a page of PAGES and wait for its content, not the grey loading cards."""
    role, path, ready = PAGES[name]
    page = new_page(world[role], **context)
    page.goto(path.format(posting=world["applied" if name == "applicants" else "posting"]))
    if name.startswith("admin-"):
        page.locator(f"#tab-{name.removeprefix('admin-')}").click()
    expect(page.locator(ready).first).to_be_visible()
    expect(page.locator(".skeleton")).to_have_count(0)
    page.evaluate("document.fonts.ready.then(() => true)")
    return page


@pytest.fixture(scope="module")
def world(api, admin, make_student, make_recruiter, make_posting) -> dict:
    return build_world(api, admin, make_student, make_recruiter, make_posting)


@pytest.mark.tc("TC-059")
@pytest.mark.parametrize("width", WIDTHS)
@pytest.mark.parametrize("name", PAGES)
def test_page_fits(new_page, world, name, width):
    page = open_page(new_page, world, name, width=width)
    scroll_width = page.evaluate("document.documentElement.scrollWidth")
    assert scroll_width <= width, f"{name} scrolls sideways ({scroll_width} > {width}): {page.evaluate(TOO_WIDE)}"
    cut_off = page.evaluate(CUT_OFF)
    assert not cut_off, f"{name} at {width} px has controls outside the screen: {cut_off}"


# On a phone: fields iOS would zoom into (text under 16 px), targets too small for a finger (44 px, except links
# inside text), and tables whose columns are off-screen.
PHONE_PROBLEMS = """() => {
  const found = [], name = (el) => `${el.tagName.toLowerCase()} "${(el.ariaLabel || el.innerText || el.id).trim().slice(0, 40)}"`
  const shown = (el) => { const b = el.getBoundingClientRect()
    return b.width > 1 && b.height > 1 && el.checkVisibility({opacityProperty: true, visibilityProperty: true}) }
  const fields = 'input:not([type=checkbox], [type=radio], [type=file]), select, textarea'
  for (const el of document.querySelectorAll(fields))
    if (shown(el) && parseFloat(getComputedStyle(el).fontSize) < 16) found.push(`${name(el)}: text under 16 px`)
  for (const el of document.querySelectorAll(`.btn-primary, .btn-secondary, .btn-danger, ${fields}`))
    if (shown(el) && el.offsetHeight < 44) found.push(`${name(el)}: ${el.offsetHeight} px tall`)
  for (const el of document.querySelectorAll('main table'))
    if (el.parentElement.scrollWidth > el.parentElement.clientWidth + 1) found.push(`${name(el)}: scrolls sideways`)
  return found
}"""


@pytest.mark.tc("TC-059")
@pytest.mark.parametrize("name", PAGES)
def test_page_suits_a_phone(new_page, world, name):
    page = open_page(new_page, world, name, width=360, is_mobile=True, has_touch=True)
    problems = page.evaluate(PHONE_PROBLEMS)
    assert not problems, f"{name} on a phone: {problems}"


@pytest.mark.tc("TC-059")
def test_phone_menu_reaches_log_out_and_locks_the_page(new_page, world):
    """In landscape the menu is taller than the screen: it must scroll, and the page behind it must not."""
    page = open_page(new_page, world, "student-dashboard", width=740, height=360, is_mobile=True, has_touch=True)
    menu_button = page.get_by_role("button", name="Menu", exact=True)
    menu_button.click()
    assert page.evaluate("getComputedStyle(document.documentElement).overflowY") == "hidden"
    log_out = page.locator("#mobile-menu").get_by_role("button", name="Log out")
    log_out.scroll_into_view_if_needed()
    expect(log_out).to_be_in_viewport(ratio=1)
    page.keyboard.press("Escape")
    expect(page.locator("#mobile-menu")).to_have_count(0)
    expect(menu_button).to_be_focused()
    assert page.evaluate("getComputedStyle(document.documentElement).overflowY") != "hidden"
