"""NFR-16 (TC-060): automated WCAG checks with axe-core, and keyboard-only walk-throughs.

axe-core 4.14.1 is the substitute for the Lighthouse step of docs/05_testing.md section 6. Lighthouse itself is
not run, so these tests give no Lighthouse score.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from playwright.sync_api import Locator, Page, expect
from test_layout import PAGES, build_world, open_page

AXE = (Path(__file__).resolve().parents[1] / "vendor" / "axe.min.js").read_text()
WCAG = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"]
AXE_PAGES = [name for name in PAGES if name not in ("reset-password", "not-found", "posting-edit")]

# The focused element, or null when focus is on the page itself. `shown` = on screen with an outline.
FOCUSED = """() => {
  const el = document.activeElement
  if (!el || el === document.body) return null
  const css = getComputedStyle(el), box = el.getBoundingClientRect()
  return {name: `${el.tagName.toLowerCase()} "${(el.ariaLabel || el.innerText || el.id).trim().slice(0, 50)}"`,
          shown: css.outlineStyle !== 'none' && parseFloat(css.outlineWidth) > 0 && box.width > 1 && box.height > 1
                 && box.bottom > 0 && box.top < innerHeight && box.right > 0 && box.left < innerWidth}
}"""


@pytest.fixture(scope="module")
def world(api, admin, make_student, make_recruiter, make_posting) -> dict:
    return build_world(api, admin, make_student, make_recruiter, make_posting)


@pytest.mark.tc("TC-060")
@pytest.mark.parametrize("scheme", ["light", "dark"])
@pytest.mark.parametrize("name", AXE_PAGES)
def test_axe(new_page, world, name, scheme):
    page = open_page(new_page, world, name, color_scheme=scheme)
    expect(page.locator("html")).to_have_attribute("data-theme", scheme)
    page.evaluate(AXE)  # evaluate, because the site's Content-Security-Policy blocks added script tags
    result = page.evaluate("tags => axe.run(document, {runOnly: {type: 'tag', values: tags}})", WCAG)
    lines = {True: [], False: []}  # serious or critical?
    for v in result["violations"]:
        for node in v["nodes"]:
            text = f"[{v['impact']}] {v['id']}: {v['help']} | {node['target']}"
            lines[v["impact"] in ("serious", "critical")].append(text)
    assert not lines[True], "\n".join([f"{name}, {scheme}:", *lines[True], "Less severe:", *lines[False]])


def tab_to(page: Page, target: Locator, key: str = "Tab", limit: int = 120) -> None:
    """Press Tab until `target` has focus; every stop on the way must be visibly focused."""
    expect(target).to_be_visible()
    for _ in range(limit):
        page.keyboard.press(key)
        focused = page.evaluate(FOCUSED)
        assert focused is None or focused["shown"], f"focus is not visible on {focused['name']}"
        if target.evaluate("el => el === document.activeElement"):
            return
    pytest.fail(f"{limit} x {key} did not reach {target}; focus is on {page.evaluate(FOCUSED)}")


def log_in(page: Page, account) -> None:
    page.goto("/login")
    tab_to(page, page.get_by_label("Email"))
    page.keyboard.type(account.email)
    tab_to(page, page.get_by_label("Password", exact=True))
    page.keyboard.type(account.password)
    page.keyboard.press("Enter")
    expect(page).to_have_url(re.compile(r"/(student|recruiter|admin)$"))


@pytest.mark.tc("TC-060")
def test_keyboard_student(new_page, make_student):
    """Log in, open a recommendation, save it, apply with a note, log out."""
    page = new_page()
    log_in(page, make_student())
    tab_to(page, page.get_by_role("link", name="Recommendations", exact=True))
    page.keyboard.press("Enter")
    tab_to(page, page.get_by_role("link", name="View and apply").first)
    page.keyboard.press("Enter")
    expect(page.get_by_role("button", name="Apply", exact=True)).to_be_visible()

    save = page.get_by_role("button", name=re.compile("Save"))
    tab_to(page, save)
    page.keyboard.press("Space")
    expect(save).to_have_attribute("aria-pressed", "true")
    expect(save).to_be_focused()

    tab_to(page, page.get_by_role("button", name="Apply", exact=True), limit=2)
    page.keyboard.press("Enter")
    expect(page.get_by_label("Cover note (optional)")).to_be_focused()
    page.keyboard.type("I would like to learn from your team.")
    tab_to(page, page.get_by_role("button", name="Send application"), limit=2)
    page.keyboard.press("Enter")
    expect(page.get_by_text("Application sent.")).to_be_visible()
    expect(page.get_by_role("link", name="Track your application")).to_be_focused()  # it replaced the Apply button
    tab_to(page, save, key="Shift+Tab", limit=2)

    logout = page.get_by_role("button", name="Log out", exact=True)
    tab_to(page, logout, key="Shift+Tab")
    page.keyboard.press("Enter")
    dialog = page.get_by_role("dialog", name="Log out?")
    expect(dialog.get_by_role("button", name="Stay logged in")).to_be_focused()
    page.keyboard.press("Escape")
    expect(dialog).to_have_count(0)
    expect(logout).to_be_focused()
    page.keyboard.press("Enter")
    tab_to(page, dialog.get_by_role("button", name="Log out"), limit=2)
    page.keyboard.press("Enter")
    expect(page).to_have_url(re.compile("/login$"))


@pytest.mark.tc("TC-060")
def test_keyboard_recruiter(new_page, api, make_student, make_recruiter, make_posting):
    """Open the applicants of a posting, view one, move them to under review."""
    recruiter, student = make_recruiter(), make_student()
    posting = make_posting(recruiter)
    api.post(f"/internships/{posting['id']}/applications", headers=student.headers, json={}).raise_for_status()
    page = new_page()
    log_in(page, recruiter)
    tab_to(page, page.locator(f"a[href='/recruiter/internships/{posting['id']}/applicants']").first)
    page.keyboard.press("Enter")

    view = page.get_by_role("button", name="View QA Student")
    tab_to(page, view)
    page.keyboard.press("Enter")
    dialog = page.get_by_role("dialog", name="QA Student")
    expect(dialog).to_be_visible()
    for _ in range(6):  # Tab stays inside the open dialog
        page.keyboard.press("Tab")
        assert dialog.evaluate("el => el.contains(document.activeElement)"), "focus left the open dialog"
    with page.expect_response("**/applicants?*"):  # closing reloads the list; see the slow-refresh test below
        page.keyboard.press("Escape")
    expect(dialog).to_have_count(0)
    expect(view).to_be_focused()

    tab_to(page, page.get_by_label("Change status of QA Student"))
    page.keyboard.press("u")  # type-ahead picks "Under review"
    expect(page.locator("tbody span", has_text="Under review")).to_be_visible()
    applicants = api.get(f"/recruiter/internships/{posting['id']}/applicants", headers=recruiter.headers).json()
    assert [a["status"] for a in applicants["items"]] == ["under_review"]


def test_status_change_survives_a_slow_refresh(new_page, api, make_student, make_recruiter, make_posting):
    """Found by the recruiter walk-through: closing the applicant dialog reloads the list, and a reload that was
    answered before a status change but arrives after it must not put the old status back on the screen."""
    recruiter, student = make_recruiter(), make_student()
    posting = make_posting(recruiter)
    api.post(f"/internships/{posting['id']}/applications", headers=student.headers, json={}).raise_for_status()
    page = new_page(recruiter)
    with page.expect_response("**/applicants?*") as first:
        page.goto(f"/recruiter/internships/{posting['id']}/applicants")
    old_list = first.value.json()
    page.get_by_role("button", name="View QA Student").click()
    expect(page.get_by_role("dialog", name="QA Student")).to_be_visible()

    held = []  # the reload waits here until the status change is done
    page.route("**/applicants?*", held.append)
    with page.expect_request("**/applicants?*"):
        page.keyboard.press("Escape")
    badge = page.locator("tbody span", has_text="Under review")
    page.get_by_label("Change status of QA Student").select_option("under_review")
    expect(badge).to_be_visible()
    held[0].fulfill(json=old_list)  # the page may have cancelled this request by now, so no response is awaited
    page.wait_for_timeout(300)  # time for a wrong update to reach the screen
    expect(badge, "the screen shows the old status although the server saved the new one").to_be_visible()


@pytest.mark.tc("TC-060")
def test_keyboard_admin(new_page, api, admin, make_recruiter, make_posting):
    """Reject a pending posting with a reason."""
    recruiter = make_recruiter()
    posting = make_posting(recruiter, approve=False)
    page = new_page()
    log_in(page, admin)
    tab_to(page, page.get_by_role("tab", name=re.compile("Recruiters")))
    page.keyboard.press("ArrowRight")
    expect(page.get_by_role("tab", name=re.compile("Postings"))).to_be_focused()

    row = page.get_by_role("listitem").filter(has_text=posting["title"])
    pager = page.get_by_role("navigation", name="Pagination")
    expect(page.locator("#panel-postings li").first).to_be_visible()
    while not row.is_visible():  # oldest first, so a new posting is on the last page
        number = int(re.search(r"Page (\d+)", pager.inner_text())[1])
        tab_to(page, pager.get_by_role("button", name="Next"))
        page.keyboard.press("Enter")
        expect(pager).to_contain_text(f"Page {number + 1} of")

    reject = row.get_by_role("button", name="Reject")
    tab_to(page, reject)
    page.keyboard.press("Enter")
    dialog = page.get_by_role("dialog", name=re.compile("Reject"))
    expect(dialog.get_by_label("Reason")).to_be_focused()
    page.keyboard.press("Escape")
    expect(dialog).to_have_count(0)
    expect(reject).to_be_focused()

    page.keyboard.press("Enter")
    expect(dialog.get_by_label("Reason")).to_be_focused()
    page.keyboard.type("The description is too short.")
    tab_to(page, dialog.get_by_role("button", name="Reject posting"), limit=3)
    page.keyboard.press("Enter")
    expect(row).to_have_count(0)
    after = api.get(f"/recruiter/internships/{posting['id']}", headers=recruiter.headers).json()
    assert after["status"] == "rejected"
