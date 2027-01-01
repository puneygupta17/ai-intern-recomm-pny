"""Recruiter and admin work in a real browser, from posting an internship to shortlisting a student."""

import re
import uuid
from datetime import date, timedelta
from pathlib import Path

import pytest
from fpdf import FPDF
from playwright.sync_api import expect

DESCRIPTION = "Synthetic posting written by the QA suite: build and test small web services with a friendly team."


# ------------------------------------------------------------------ helpers
def unique(prefix: str) -> str:
    return f"{prefix} {uuid.uuid4().hex[:8]}"


def row(page, text: str, role: str = "row"):
    """The table row (or list item) that contains the text."""
    return page.get_by_role(role).filter(has_text=text)


def fill_posting(page, api, account, title: str, category: str) -> None:
    """Fill every required field of the posting form."""
    skill = api.get("/skills", headers=account.headers, params={"size": 1}).json()["items"][0]
    page.get_by_label("Title").fill(title)
    page.get_by_label("Category").select_option(label=category)
    page.get_by_label("Work mode").select_option("remote")
    page.get_by_label("Stipend").fill("12000")
    page.get_by_label("Start date").fill(str(date.today() + timedelta(days=60)))
    page.get_by_label("Application deadline").fill(str(date.today() + timedelta(days=30)))
    page.get_by_label("Description").fill(DESCRIPTION)
    page.get_by_role("combobox", name="Required skills").fill(skill["name"])
    page.get_by_role("option", name=f"{skill['name']} {skill['skill_type']}", exact=True).click()


def open_tab(page, name: str):
    """Open a tab of the admin panel and return its panel."""
    page.goto("/admin")
    page.get_by_role("tab", name=re.compile(f"^{name}")).click()
    return page.get_by_role("tabpanel", name=re.compile(f"^{name}"))


def find_in_list(page, tab: str, text: str, show: str | None = None):
    """Open an admin list and return the item with the text. The oldest is first, so go forward page by page."""
    panel = open_tab(page, tab)
    if show:
        with page.expect_response(re.compile("/admin/.*status=")):
            panel.get_by_label("Show").select_option(label=show)
        expect(panel.get_by_role("button", name="Unpublish").first).to_be_visible()
    item, next_button = row(panel, text, "listitem"), panel.get_by_role("button", name="Next")
    expect(panel.get_by_role("listitem").first).to_be_visible()
    number = 1
    while item.count() == 0 and next_button.count() and next_button.is_enabled():
        next_button.click()
        number += 1
        expect(panel.get_by_text(f"Page {number} of")).to_be_visible()
    expect(item).to_be_visible()
    return item


def reject(page, item, button: str, reason: str) -> None:
    """Reject an item of an admin list, giving a reason in the dialog."""
    item.get_by_role("button", name="Reject").click()
    dialog = page.get_by_role("dialog")
    dialog.get_by_label("Reason").fill(reason)
    dialog.get_by_role("button", name=button).click()
    expect(item).to_have_count(0)


def move_to(page, applicant, status: str) -> None:
    """Change an applicant's status with the menu and wait until it is saved and shown."""
    with page.expect_response(lambda r: r.request.method == "PATCH") as response:
        applicant.get_by_label("Change status of").select_option(label=status)
        if status != "Under review":  # the other steps cannot be undone, so the page asks first
            page.get_by_role("button", name=f"Move to {status}").click()
    assert response.value.status == 200
    expect(applicant.get_by_text(status, exact=True)).to_be_visible()


def search_total(api, student, title: str) -> int:
    return api.get("/internships", headers=student.headers, params={"q": title}).json()["total"]


def recruiter_posting(api, recruiter, posting: dict) -> dict:
    return api.get(f"/recruiter/internships/{posting['id']}", headers=recruiter.headers).json()


# ------------------------------------------------------------------ recruiter
@pytest.mark.tc("TC-019", "TC-072")
def test_unapproved_recruiter_cannot_post(new_page, api, make_recruiter, options):
    recruiter = make_recruiter(approved=False)
    page = new_page(recruiter)
    page.goto("/recruiter")
    expect(page.get_by_role("heading", name="Your account is awaiting admin approval")).to_be_visible()
    expect(page.get_by_role("link", name="+ New internship")).to_have_count(0)

    page.goto("/recruiter/internships/new")  # typing the address does not help either
    fill_posting(page, api, recruiter, unique("QA Blocked"), options["categories"][0]["name"])
    with page.expect_response(lambda r: r.request.method == "POST") as response:
        page.get_by_role("button", name="Submit for approval").click()
    assert response.value.status == 403
    expect(page.get_by_role("alert")).to_be_visible()


@pytest.mark.tc("TC-021")
def test_new_posting_waits_for_approval(new_page, api, make_recruiter, make_student, options):
    recruiter, title = make_recruiter(), unique("QA Posting")
    category = options["categories"][0]["name"]
    page = new_page(recruiter)
    page.goto("/recruiter")
    page.get_by_role("link", name="+ New internship").click()
    fill_posting(page, api, recruiter, title, category)
    page.get_by_role("button", name="Submit for approval").click()

    expect(row(page, title)).to_contain_text("Pending approval")
    saved = api.get("/recruiter/internships", headers=recruiter.headers).json()["items"][0]
    detail = recruiter_posting(api, recruiter, saved)
    assert (detail["title"], detail["description"], detail["category"]["name"]) == (title, DESCRIPTION, category)
    assert (detail["status"], detail["work_mode"], detail["stipend_monthly"]) == ("pending_approval", "remote", 12000)
    assert search_total(api, make_student(), title) == 0


@pytest.mark.tc("TC-021")
def test_posting_form_lists_problems_and_sends_nothing(new_page, make_recruiter):
    page = new_page(make_recruiter())
    sent = []
    page.on("request", lambda r: sent.append(r.url) if r.method == "POST" else None)
    page.goto("/recruiter/internships/new")
    submit, alert = page.get_by_role("button", name="Submit for approval"), page.get_by_role("alert")
    submit.click()
    for problem in ["Title needs at least 3 characters.", "Description needs at least 50 characters.",
                    "Choose a category.", "Choose an Indian city", "Stipend must be 0 or more.",
                    "Choose a start date.", "Choose an application deadline.", "Add at least one required skill."]:
        expect(alert).to_contain_text(problem)

    page.get_by_label("Start date").fill(str(date.today() - timedelta(days=9)))
    page.get_by_label("Application deadline").fill(str(date.today() - timedelta(days=5)))
    page.get_by_label("Minimum CGPA").fill("11")
    submit.click()
    for problem in ["The deadline must be on or before the start date.", "The deadline cannot be in the past.",
                    "Minimum CGPA must be between 0 and 10."]:
        expect(alert).to_contain_text(problem)
    assert sent == []


@pytest.mark.tc("TC-022")
def test_edit_postings(new_page, api, admin, make_recruiter, make_posting):
    recruiter = make_recruiter()
    live, rejected = make_posting(recruiter), make_posting(recruiter, approve=False)
    r = api.post(f"/admin/internships/{rejected['id']}/reject", headers=admin.headers, json={"reason": "Too vague"})
    assert r.status_code == 200, r.text
    page = new_page(recruiter)

    page.goto("/recruiter")
    row(page, live["title"]).get_by_role("link", name="Edit").click()
    expect(page.get_by_text("your changes go live as soon as you save")).to_be_visible()
    new_title = unique("QA Edited")
    page.get_by_label("Title").fill(new_title)
    page.get_by_role("button", name="Save changes").click()
    expect(row(page, new_title).get_by_text("Open", exact=True)).to_be_visible()
    assert recruiter_posting(api, recruiter, live)["status"] == "open"

    row(page, rejected["title"]).get_by_role("link", name="Edit").click()
    expect(page.get_by_text("Rejected: Too vague")).to_be_visible()
    page.get_by_label("Stipend").fill("15000")
    page.get_by_role("button", name="Resubmit for approval").click()
    expect(row(page, rejected["title"])).to_contain_text("Pending approval")
    assert recruiter_posting(api, recruiter, rejected)["stipend_monthly"] == 15000

    other = new_page(make_recruiter())  # another recruiter cannot open it
    with other.expect_response(re.compile(f"/recruiter/internships/{live['id']}$")) as response:
        other.goto(f"/recruiter/internships/{live['id']}/edit")
    assert response.value.status == 404
    expect(other.get_by_role("alert")).to_be_visible()
    expect(other.get_by_label("Title")).to_have_count(0)


@pytest.mark.tc("TC-023")
def test_close_posting(new_page, api, make_recruiter, make_student, make_posting):
    recruiter, student = make_recruiter(), make_student()
    posting = make_posting(recruiter)
    assert api.post(f"/internships/{posting['id']}/applications", headers=student.headers, json={}).status_code == 201
    assert search_total(api, student, posting["title"]) == 1

    page = new_page(recruiter)
    page.goto("/recruiter")
    line = row(page, posting["title"])
    line.get_by_role("button", name="Close").click()
    page.get_by_role("dialog").get_by_role("button", name="Close posting").click()
    expect(line).to_contain_text("Closed")
    expect(line.get_by_role("link", name="Edit")).to_have_count(0)
    expect(line.get_by_role("link", name="Applicants")).to_be_visible()  # the application is kept

    assert search_total(api, student, posting["title"]) == 0
    r = api.patch(f"/recruiter/internships/{posting['id']}", headers=recruiter.headers, json={"openings": 5})
    assert r.status_code == 409, r.text


@pytest.mark.tc("TC-024", "TC-026", "TC-027", "TC-073")
def test_applicants_resume_and_status(new_page, api, make_recruiter, make_student, make_posting):
    recruiter, other, student = make_recruiter(), make_recruiter(), make_student()
    posting, foreign = make_posting(recruiter), make_posting(other)
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", size=11)
    pdf.multi_cell(0, 6, "Synthetic resume of a QA student. Skills: Python, SQL and Git.")
    resume = bytes(pdf.output())
    r = api.post("/students/me/resume", headers=student.headers, files={"file": ("cv.pdf", resume, "application/pdf")})
    assert r.status_code == 201, r.text
    r = api.post(f"/internships/{posting['id']}/applications", headers=student.headers,
                 json={"cover_note": "I like testing."})
    assert r.status_code == 201, r.text
    application = r.json()["id"]

    page = new_page(recruiter)
    page.goto("/recruiter")
    expect(row(page, posting["title"])).to_contain_text("1 (1 new)")
    expect(row(page, foreign["title"])).to_have_count(0)  # only this recruiter's own postings
    row(page, posting["title"]).get_by_role("link", name="Applicants").click()
    applicant = row(page, "QA Student")

    applicant.get_by_role("button", name="View QA Student").click()
    dialog = page.get_by_role("dialog", name="QA Student")
    expect(dialog).to_contain_text(student.email)
    expect(dialog).to_contain_text("I like testing.")
    with page.expect_download() as download:
        dialog.get_by_role("button", name="Download resume").click()
    assert Path(download.value.path()).read_bytes() == resume
    dialog.get_by_role("button", name="Close").click()

    student_page = new_page(student)
    for status in ["Under review", "Shortlisted", "Selected"]:
        move_to(page, applicant, status)
        student_page.goto("/student/applications")
        expect(row(student_page, posting["title"]).get_by_text(status, exact=True)).to_be_visible()
    student_page.get_by_role("button", name="History").click()
    history = student_page.get_by_role("list", name="Status history for").get_by_role("listitem")
    expect(history).to_contain_text(["Applied", "Under review", "Shortlisted", "Selected"])

    expect(applicant.get_by_label("Change status of")).to_have_count(0)  # "selected" is final
    path = f"/recruiter/applications/{application}"
    r = api.patch(f"{path}/status", headers=recruiter.headers, json={"status": "under_review"})
    assert r.status_code == 409, r.text
    for url in [path, f"{path}/resume", f"/recruiter/internships/{posting['id']}/applicants"]:
        assert api.get(url, headers=other.headers).status_code == 404


@pytest.mark.tc("TC-020")
def test_edit_company_profile(new_page, api, make_recruiter):
    recruiter = make_recruiter()
    before = api.get("/recruiters/me", headers=recruiter.headers).json()
    page = new_page(recruiter)
    page.goto("/recruiter/profile")
    page.get_by_label("Your job title").fill("Talent Lead")
    page.get_by_label("Company website").fill("https://qa-company.example/")
    page.get_by_label("About the company").fill("A synthetic company.")
    page.get_by_role("button", name="Save").click()
    expect(page.get_by_text("Saved. Changes appear")).to_be_visible()

    page.reload()
    expect(page.get_by_label("Your job title")).to_have_value("Talent Lead")
    expect(page.get_by_label("Company website")).to_have_value("https://qa-company.example/")
    expect(page.get_by_label("About the company")).to_have_value("A synthetic company.")
    expect(page.get_by_text("To change the company name, contact an admin.")).to_be_visible()
    expect(page.get_by_role("textbox")).to_have_count(3)  # so there is no field for the company name
    after = api.get("/recruiters/me", headers=recruiter.headers).json()
    assert after["company"]["name"] == before["company"]["name"]


# ------------------------------------------------------------------ admin
@pytest.mark.tc("TC-019", "TC-029")
def test_admin_approves_and_rejects_recruiters(new_page, admin, make_recruiter):
    good, bad = make_recruiter(approved=False), make_recruiter(approved=False)
    page = new_page(admin)
    item = find_in_list(page, "Recruiters", good.email)
    item.get_by_role("button", name="Approve").click()
    expect(item).to_have_count(0)
    reject(page, find_in_list(page, "Recruiters", bad.email), "Reject recruiter", "Company not found")

    good_page, bad_page = new_page(good), new_page(bad)
    good_page.goto("/recruiter")
    expect(good_page.get_by_role("link", name="+ New internship")).to_be_visible()
    bad_page.goto("/recruiter")
    expect(bad_page.get_by_role("heading", name="Your recruiter account was not approved")).to_be_visible()
    expect(bad_page.get_by_text("Company not found")).to_be_visible()
    expect(bad_page.get_by_role("link", name="+ New internship")).to_have_count(0)


@pytest.mark.tc("TC-030", "TC-072")
def test_admin_approves_and_rejects_postings(new_page, api, admin, make_recruiter, make_student, make_posting):
    recruiter, student = make_recruiter(), make_student()
    good, bad = make_posting(recruiter, approve=False), make_posting(recruiter, approve=False)

    def student_status(posting):
        return api.get(f"/internships/{posting['id']}", headers=student.headers).status_code

    assert student_status(good) == 404  # still pending
    page = new_page(admin)
    item = find_in_list(page, "Postings", good["title"])
    item.get_by_role("button", name="Approve").click()
    expect(item).to_have_count(0)
    assert student_status(good) == 200

    item = find_in_list(page, "Postings", bad["title"])
    item.get_by_role("button", name="Reject").click()
    expect(page.get_by_role("dialog").get_by_role("button", name="Reject posting")).to_be_disabled()  # no reason yet
    page.get_by_role("dialog").get_by_role("button", name="Cancel").click()
    reject(page, item, "Reject posting", "Please describe the work")
    assert student_status(bad) == 404

    recruiter_page = new_page(recruiter)
    recruiter_page.goto("/recruiter")
    expect(row(recruiter_page, good["title"]).get_by_text("Open", exact=True)).to_be_visible()
    expect(row(recruiter_page, bad["title"])).to_contain_text("Reason: Please describe the work")


@pytest.mark.tc("TC-034")
def test_admin_unpublishes_posting(new_page, api, admin, make_recruiter, make_student, make_posting):
    recruiter, student = make_recruiter(), make_student()
    posting = make_posting(recruiter)
    assert search_total(api, student, posting["title"]) == 1
    page = new_page(admin)
    item = find_in_list(page, "Postings", posting["title"], show="Open")
    item.get_by_role("button", name="Unpublish").click()
    dialog = page.get_by_role("dialog")
    dialog.get_by_label("Reason").fill("Reported by students")
    dialog.get_by_role("button", name="Unpublish").click()
    expect(item).to_have_count(0)

    student_page = new_page(student)
    student_page.goto(f"/student/internships?q={posting['title']}")
    expect(student_page.get_by_text("No internships match these filters")).to_be_visible()
    recommended = api.get("/students/me/recommendations", headers=student.headers, params={"n": 50})
    assert recommended.status_code == 200 and posting["title"] not in recommended.text
    recruiter_page = new_page(recruiter)
    recruiter_page.goto("/recruiter")
    expect(row(recruiter_page, posting["title"])).to_contain_text("Closed")
    expect(row(recruiter_page, posting["title"])).to_contain_text("Reason: Reported by students")


@pytest.mark.tc("TC-031")
def test_deactivated_user_is_locked_out(new_page, api, admin, make_student):
    student = make_student(complete=False)
    page = new_page(admin)
    panel = open_tab(page, "Users")
    panel.get_by_label("Name or email").fill(admin.email)
    panel.get_by_role("button", name="Search").click()
    expect(row(panel, student.email)).to_have_count(0)
    expect(row(panel, admin.email)).to_be_visible()
    expect(row(panel, admin.email).get_by_role("button")).to_have_count(0)  # never themself

    panel.get_by_label("Name or email").fill(student.email)
    panel.get_by_role("button", name="Search").click()
    row(panel, student.email).get_by_role("button", name="Deactivate").click()
    expect(row(panel, student.email).get_by_role("button", name="Reactivate")).to_be_visible()
    expect(row(panel, student.email)).to_contain_text("Deactivated")

    r = api.get("/students/me/profile", headers=student.headers)  # the old token (design §6.2: 403)
    assert (r.status_code, r.json()["error"]["code"]) == (403, "ACCOUNT_DEACTIVATED")
    login = new_page()
    login.goto("/login")
    login.get_by_label("Email").fill(student.email)
    login.get_by_label("Password", exact=True).fill(student.password)
    login.get_by_role("main").get_by_role("button", name="Log in").click()
    expect(login.get_by_role("alert")).to_be_visible()
    expect(login).to_have_url(re.compile("/login$"))


@pytest.mark.tc("TC-032")
def test_admin_manages_skills(new_page, api, admin):
    tag = uuid.uuid4().hex[:8]
    first, second, renamed = f"Qafirst {tag}", f"Qasecond {tag}", f"Qarenamed {tag}"

    def lookup(text):
        """What the skill box of students and recruiters suggests for this text."""
        return [s["name"] for s in api.get("/skills", headers=admin.headers, params={"q": text}).json()["items"]]

    page = new_page(admin)
    panel = open_tab(page, "Skills")
    for name, aliases in [(first, f"qaone{tag}, qatwo{tag}"), (second, "")]:
        panel.get_by_label("New skill").fill(name)
        panel.get_by_label("Aliases (comma-separated)").fill(aliases)
        panel.get_by_role("button", name="Add skill").click()
        expect(panel.get_by_text(f"Added “{name}”.")).to_be_visible()
    panel.get_by_label("Search skills or aliases").fill(tag)
    panel.get_by_role("button", name="Search").click()
    item = row(panel, first, "listitem")
    expect(item).to_contain_text(f"qaone{tag}")

    alias = item.get_by_label(f"New alias for {first}")
    alias.fill(f"qathree{tag}")
    alias.press("Enter")
    expect(item).to_contain_text(f"qathree{tag}")
    item.get_by_role("button", name=f"Remove alias qatwo{tag}").click()
    expect(item).not_to_contain_text(f"qatwo{tag}")
    assert (lookup(f"qathree{tag}"), lookup(f"qatwo{tag}")) == ([first], [])

    item.get_by_role("button", name="Rename").click()
    item.get_by_label(f"New name for {first}").fill(renamed)
    item.get_by_role("button", name="Save name").click()
    item = row(panel, renamed, "listitem")
    expect(item).to_be_visible()

    item.get_by_role("button", name="Merge into…").click()
    dialog = page.get_by_role("dialog")
    dialog.get_by_role("combobox", name="Merge into").fill(second)
    dialog.get_by_role("option", name=second).click()
    dialog.get_by_role("button", name="Merge", exact=True).click()
    item = row(panel, second, "listitem")
    expect(item.get_by_role("button", name=f"Remove alias {renamed}")).to_be_visible()
    assert lookup(f"qathree{tag}") == [second]

    item.get_by_role("button", name="Deactivate").click()
    expect(item).to_contain_text("inactive")
    assert lookup(second) == []


def test_analytics_shows_the_figures_of_the_api(new_page, api, admin):
    page = new_page(admin)
    with page.expect_response(re.compile("/admin/analytics$")) as response:
        panel = open_tab(page, "Analytics")
    data = response.value.json()
    for title, counts in [("Users by role", data["users"]["by_role"]),
                          ("Internships by status", data["internships"]["by_status"]),
                          ("Applications by status", data["applications"]["by_status"])]:
        box = panel.get_by_role("region", name=title)
        expect(box.get_by_role("heading")).to_have_text(f"{title} ({sum(counts.values())})")
        expect(box.get_by_role("definition")).to_have_text([str(n) for n in counts.values()])
    top = data["top_demanded_skills"]
    expect(panel.get_by_role("region", name="Most-demanded skills").get_by_role("listitem")).to_have_text(
        [f"{s['skill']['name']} — {s['internships']}" for s in top])
    lists = panel.get_by_role("region", name="Recommendations").get_by_role("definition")
    expect(lists.first).to_have_text(str(data["recommendations"]["lists_served"]))
    admins = api.get("/admin/users", headers=admin.headers, params={"role": "admin"}).json()["total"]
    assert data["users"]["by_role"]["admin"] == admins


# ------------------------------------------------------------------ everything together
def test_full_chain_from_posting_to_shortlist(new_page, api, admin, make_recruiter, make_student, options):
    recruiter, student, title = make_recruiter(), make_student(), unique("QA Chain")
    recruiter_page, admin_page, student_page = new_page(recruiter), new_page(admin), new_page(student)

    recruiter_page.goto("/recruiter/internships/new")
    fill_posting(recruiter_page, api, recruiter, title, options["categories"][0]["name"])
    recruiter_page.get_by_role("button", name="Submit for approval").click()
    expect(row(recruiter_page, title)).to_contain_text("Pending approval")

    item = find_in_list(admin_page, "Postings", title)
    item.get_by_role("button", name="Approve").click()
    expect(item).to_have_count(0)

    student_page.goto("/student/internships")
    student_page.get_by_label("Search title, description or company").fill(title)
    student_page.get_by_role("main").get_by_role("button", name="Search").click()
    expect(student_page.get_by_role("heading", name="1 result")).to_be_visible()
    student_page.get_by_role("link", name=title).first.click()
    student_page.get_by_role("button", name="Apply", exact=True).click()
    student_page.get_by_label("Cover note").fill("Please consider me.")
    student_page.get_by_role("button", name="Send application").click()
    expect(student_page.get_by_text("Application sent.")).to_be_visible()

    recruiter_page.reload()
    row(recruiter_page, title).get_by_role("link", name="Applicants").click()
    applicant = row(recruiter_page, "QA Student")
    move_to(recruiter_page, applicant, "Under review")
    move_to(recruiter_page, applicant, "Shortlisted")

    student_page.goto("/student/applications")
    expect(row(student_page, title).get_by_text("Shortlisted", exact=True)).to_be_visible()
    saved = api.get("/students/me/applications", headers=student.headers).json()["items"][0]
    assert (saved["internship"]["title"], saved["status"]) == (title, "shortlisted")


def test_handling_the_last_posting_of_a_page_does_not_leave_a_blank_list(api, admin, new_page, make_recruiter, make_posting):
    """11 pending postings: approving the only one on page 2 must still show the 10 that are left.

    The list request is answered here, because other suites change the real number of pending postings.
    """
    posting = make_posting(make_recruiter(), approve=False)
    real = api.get("/admin/internships", params={"status": "pending_approval", "size": 100}, headers=admin.headers).json()
    mine = next((i for i in real["items"] if i["id"] == posting["id"]), None)
    assert mine, "the new posting should be on the first 100 pending ones"
    others = [{**mine, "id": 900_000 + n, "title": f"Waiting posting {n}"} for n in range(10)]
    approved = []

    def answer(route):
        page_no = int(re.search(r"[?&]page=(\d+)", route.request.url)[1]) if "page=" in route.request.url else 1
        rows = others + ([] if approved else [mine])
        route.fulfill(json={"items": rows[(page_no - 1) * 10:page_no * 10], "total": len(rows), "page": page_no, "size": 10})

    page = new_page(admin)
    page.route(re.compile(r"/api/v1/admin/internships\?"), answer)
    page.route(re.compile(r"/api/v1/admin/internships/\d+/approve"), lambda route: (approved.append(1), route.continue_()))
    page.goto("/admin")
    page.get_by_role("tab", name=re.compile("Postings")).click()
    page.get_by_role("button", name=re.compile("Next")).click()
    expect(page.get_by_text(mine["title"])).to_be_visible()
    page.get_by_role("button", name=re.compile("Approve")).click()
    expect(page.get_by_text(mine["title"])).to_have_count(0)
    expect(page.get_by_text("Waiting posting 0")).to_be_visible()


def test_handling_the_last_recruiter_of_a_page_does_not_leave_a_blank_list(api, admin, new_page, make_recruiter):
    """The same check for the Recruiters list, which shows 20 per page."""
    new = make_recruiter(approved=False)
    listed = api.get("/admin/recruiters", params={"status": "pending", "size": 100}, headers=admin.headers).json()["items"]
    mine = next(r for r in listed if r["user"]["id"] == new.user["id"])
    others = [{**mine, "user": {**mine["user"], "id": 900_000 + n, "full_name": f"Waiting recruiter {n}",
                                "email": f"waiting{n}@qa.example"}} for n in range(20)]
    approved = []

    def answer(route):
        page_no = int(re.search(r"[?&]page=(\d+)", route.request.url)[1]) if "page=" in route.request.url else 1
        rows = others + ([] if approved else [mine])
        route.fulfill(json={"items": rows[(page_no - 1) * 20:page_no * 20], "total": len(rows), "page": page_no, "size": 20})

    page = new_page(admin)
    page.route(re.compile(r"/api/v1/admin/recruiters\?"), answer)
    page.route(re.compile(r"/api/v1/admin/recruiters/\d+/approve"), lambda route: (approved.append(1), route.continue_()))
    page.goto("/admin")
    page.get_by_role("button", name="Next").click()
    expect(page.get_by_text(new.email)).to_be_visible()
    page.get_by_role("button", name="Approve").click()
    expect(page.get_by_text("Waiting recruiter 0 ")).to_be_visible()
