"""Student journeys in a real browser (FR-S-xx). All accounts, postings and resumes here are SYNTHETIC."""

import re
import uuid
from datetime import date, timedelta

import pytest
from fpdf import FPDF
from playwright.sync_api import expect

DETAIL = "/student/internships/{}"


def resume_pdf(text: str) -> bytes:
    """A one-page synthetic resume with selectable text."""
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", size=12)
    pdf.multi_cell(0, 8, text)
    return bytes(pdf.output())


def upload(page, name: str, content: bytes, mime: str = "application/pdf") -> None:
    with page.expect_file_chooser() as chooser:
        page.get_by_role("button", name=re.compile("^(Upload|Replace) resume$")).click()
    chooser.value.set_files({"name": name, "mimeType": mime, "buffer": content})


def pick_skill(page, typed: str, name: str) -> None:
    page.get_by_role("combobox", name="Add a skill", exact=True).fill(typed)
    page.get_by_role("option", name=re.compile(f"^{name} ")).click()


def profile(api, student) -> dict:
    r = api.get("/students/me/profile", headers=student.headers)
    assert r.status_code == 200, r.text
    return r.json()


def skill_names(api, student) -> set[str]:
    return {s["skill"]["name"] for s in profile(api, student)["skills"]}


def applications(api, student) -> list[dict]:
    return api.get("/students/me/applications", headers=student.headers).json()["items"]


def recommended(api, student) -> list[dict]:
    return api.get("/students/me/recommendations", headers=student.headers).json()["items"]


@pytest.fixture(scope="module")
def recruiter(make_recruiter):
    return make_recruiter()


@pytest.fixture(scope="module")
def skill_id(api, admin):
    """skill_id("Python") -> the id of that dictionary skill."""
    def _find(name: str) -> int:
        items = api.get("/skills", headers=admin.headers, params={"q": name, "size": 20}).json()["items"]
        return next(s["id"] for s in items if s["name"] == name)
    return _find


@pytest.mark.tc("TC-003", "TC-005")
def test_new_student_fills_profile_and_gets_recommendations(api, new_page, make_student):
    student = make_student(complete=False)
    page = new_page(student)
    page.goto("/student/profile")

    # Education: an impossible CGPA is blocked in the form and by the API
    page.get_by_label("Institution").fill("QA College")
    page.get_by_label("Degree").select_option(label="B.Tech")
    page.get_by_label("Branch").select_option(label="Computer Science")
    page.get_by_label("Year of study").select_option(label="Year 3")
    page.get_by_label("CGPA (out of 10)").fill("10.5")
    save = page.get_by_role("button", name="Save education")
    expect(save).to_be_disabled()
    for bad in ({"cgpa": 10.5}, {"degree_id": 999}):
        assert api.put("/students/me/profile", headers=student.headers, json=bad).status_code == 422
    page.get_by_label("CGPA (out of 10)").fill("8.25")
    save.click()
    expect(page.get_by_text("Education saved.")).to_be_visible()

    # Skills: the alias "reactjs" gives the dictionary skill React
    mine = page.get_by_role("list", name="Your skills")
    pick_skill(page, "reactjs", "React")
    expect(mine.get_by_text("React", exact=True)).to_be_visible()
    pick_skill(page, "python", "Python")
    expect(mine.get_by_text("Python", exact=True)).to_be_visible()

    # Preferences
    page.get_by_role("group", name="Interests").get_by_label("Web Development").check()
    page.get_by_role("group", name="Preferred cities").get_by_label("Pune").check()
    page.get_by_role("group", name="Work mode").get_by_label("Remote").check()
    page.get_by_label("Minimum stipend (₹/month)").fill("5000")
    page.get_by_label("Preferred duration").select_option(label="3 months")
    start = str(date.today() + timedelta(days=30))
    page.get_by_label("Available from").fill(start)
    page.get_by_role("button", name="Save preferences").click()
    expect(page.get_by_text("Preferences saved.")).to_be_visible()

    saved = profile(api, student)
    assert (saved["institution"], saved["degree"]["name"], saved["branch"]["name"]) == (
        "QA College", "B.Tech", "Computer Science")
    assert (saved["year_of_study"], saved["cgpa"]) == (3, 8.25)
    assert {s["skill"]["name"] for s in saved["skills"]} == {"React", "Python"}
    assert [c["name"] for c in saved["interests"]] == ["Web Development"]
    assert [c["name"] for c in saved["preferred_cities"]] == ["Pune"]
    assert (saved["work_mode"], saved["min_stipend"], saved["preferred_duration_months"], saved["available_from"]) == (
        "remote", 5000, 3, start)

    page.goto("/student/recommendations")
    expect(page.get_by_role("heading", level=1, name=re.compile(r"Recommended for you \([1-9]"))).to_be_visible()
    expect(page.get_by_role("list", name="Matches your preferences").first).to_be_visible()


@pytest.mark.tc("TC-003")
def test_very_large_unknown_degree_id_is_rejected(api, make_student):
    student = make_student(complete=False)
    # "Connection: close" keeps a server error here from breaking the next test's request
    r = api.put("/students/me/profile", headers={**student.headers, "Connection": "close"}, json={"degree_id": 999999})
    assert r.status_code == 422, r.text


def test_incomplete_profile_gets_guidance(new_page, make_student):
    page = new_page(make_student(complete=False))
    page.goto("/student/recommendations")
    expect(page.get_by_role("heading", name="Complete your profile to get recommendations")).to_be_visible()
    page.get_by_role("link", name="Go to profile").click()
    expect(page.get_by_role("heading", level=1, name="My profile")).to_be_visible()


@pytest.mark.tc("TC-007")
def test_resume_skills_are_added_only_after_confirming(api, new_page, make_student):
    student = make_student(complete=False)
    page = new_page(student)
    page.goto("/student/profile")
    upload(page, "synthetic.pdf", resume_pdf("Synthetic Student\nSkills: Python, Docker, Figma"))

    found = page.get_by_role("list", name="Skills found in your resume")
    for name in ("Python", "Docker", "Figma"):
        expect(found.get_by_label(name, exact=True)).to_be_checked()
    assert skill_names(api, student) == set()  # nothing is added before confirming

    found.get_by_label("Docker", exact=True).uncheck()
    page.get_by_role("button", name="Add 2 skills").click()
    expect(page.get_by_text("2 skills added to your profile.")).to_be_visible()
    assert skill_names(api, student) == {"Python", "Figma"}


@pytest.mark.tc("TC-006", "TC-016")
def test_resume_is_replaced_and_deleted(api, new_page, make_student):
    student = make_student()
    skills_before = skill_names(api, student)
    page = new_page(student)
    page.goto("/student/profile")
    for name in ("first.pdf", "second.pdf"):
        content = resume_pdf(f"Synthetic resume {name}. Skills: Python")
        upload(page, name, content)
        expect(page.get_by_text(name, exact=True)).to_be_visible()
        assert api.get("/students/me/resume/file", headers=student.headers).content == content
    expect(page.get_by_text("first.pdf", exact=True)).to_have_count(0)

    page.get_by_role("region", name="Resume").get_by_role("button", name="Delete", exact=True).click()
    page.get_by_role("dialog").get_by_role("button", name="Delete resume").click()
    expect(page.get_by_text("No resume uploaded.")).to_be_visible()
    for path in ("/students/me/resume", "/students/me/resume/file"):
        assert api.get(path, headers=student.headers).status_code == 404
    assert skill_names(api, student) == skills_before


@pytest.mark.parametrize(("name", "mime", "message"), [
    ("notes.txt", "text/plain", "Please choose a PDF file."),            # refused by the page
    ("renamed.pdf", "application/pdf", "Only PDF files are accepted."),  # refused by the server
])
def test_non_pdf_resume_is_refused(api, new_page, make_student, name, mime, message):
    student = make_student(complete=False)
    page = new_page(student)
    page.goto("/student/profile")
    upload(page, name, b"This is plain text, not a PDF.", mime)
    expect(page.get_by_role("alert")).to_have_text(message)
    assert api.get("/students/me/resume", headers=student.headers).status_code == 404


@pytest.mark.tc("TC-008")
def test_recommendations_show_score_and_reasons(api, new_page, make_student):
    student = make_student()
    items = recommended(api, student)
    assert items
    assert [i["score"] for i in items] == sorted((i["score"] for i in items), reverse=True)
    for item in items:
        assert sum(item["explanation"]["contributions"].values()) == pytest.approx(item["score"], abs=0.001)

    page = new_page(student)
    page.goto("/student/recommendations")
    cards = page.get_by_role("article")
    expect(cards.first).to_be_visible()
    percents = []
    for card in cards.all():
        more = card.get_by_role("button", name=re.compile("^Skills and reasons"))
        if more.count():  # only the best match is open from the start
            more.click()
        expect(card.get_by_role("heading", name="Why this fits")).to_be_visible()
        expect(card.get_by_role("img", name=re.compile(r"^Match score \d+%"))).to_be_visible()
        percents.append(int(card.get_by_text(re.compile(r"^\d+% match$")).inner_text().split("%")[0]))
        chips = card.get_by_role("list", name=re.compile("^Skills you (have|are missing)$"))
        expect(chips.first).to_be_visible()
    assert percents == sorted(percents, reverse=True)


@pytest.mark.tc("TC-013")
def test_dismissed_recommendation_disappears_but_stays_in_search(api, new_page, make_student):
    student = make_student()
    page = new_page(student)
    page.goto("/student/recommendations")
    link = page.get_by_role("article").first.get_by_role("heading", level=2).get_by_role("link")
    title = link.inner_text()
    path = link.get_attribute("href").split("?")[0]
    card = page.get_by_role("article").filter(has=page.locator(f'a[href^="{path}?"]'))

    card.get_by_role("button", name="Not interested").click()
    expect(page.get_by_text(f"Removed “{title}”.")).to_be_visible()
    expect(card).to_have_count(0)
    page.reload()
    expect(page.get_by_role("article").first).to_be_visible()
    expect(card).to_have_count(0)

    found = api.get("/internships", headers=student.headers, params={"q": title, "size": 50}).json()["items"]
    assert path.rsplit("/", 1)[1] in {str(i["id"]) for i in found}


@pytest.mark.tc("TC-011")
def test_search_filters_sorting_paging_and_ineligible_label(
        new_page, make_student, make_recruiter, make_posting, options, skill_id):
    tag = f"qa{uuid.uuid4().hex[:8]}"  # a keyword that only these 13 postings contain
    owner = make_recruiter()
    for n in range(11):
        make_posting(owner, title=f"{tag} regular {n}", required_skill_ids=[skill_id("Python")])
    pune = next(c["id"] for c in options["cities"] if c["name"] == "Pune")
    category = options["categories"][3]
    special = make_posting(
        owner, title=f"{tag} special", category_id=category["id"], work_mode="onsite", city_id=pune,
        stipend_monthly=30000, duration_months=6, deadline=str(date.today() + timedelta(days=10)),
        required_skill_ids=[skill_id("Figma")], min_cgpa=10)
    make_posting(owner, approve=False, title=f"{tag} pending")

    page = new_page(make_student())
    page.goto("/student/internships")
    page.get_by_label("Search title, description or company").fill(tag)
    page.get_by_role("button", name="Search", exact=True).click()
    results = page.get_by_role("region", name=re.compile("result"))
    cards = results.get_by_role("article")
    total = page.get_by_role("heading", name=re.compile(r"^\d+ results?$"))
    expect(total).to_have_text("12 results")  # the pending posting is not listed

    # Paging
    expect(cards).to_have_count(10)
    page.get_by_role("button", name="Next").click()
    expect(page.get_by_text("Page 2 of 2")).to_be_visible()
    expect(cards).to_have_count(2)

    # Sorting: the special posting has the highest stipend and the first deadline
    for option in ("Highest stipend", "Deadline soonest"):
        page.get_by_label("Sort", exact=True).select_option(label=option)
        expect(cards.first.get_by_role("heading")).to_have_text(special["title"])
    expect(cards.first.get_by_text("Not eligible: Your CGPA is below the minimum required.")).to_be_visible()
    expect(page.get_by_text("Not eligible:")).to_have_count(1)

    # Each filter alone finds only the special posting
    filters = page.get_by_role("complementary", name="Filters")
    for name, value in (("Category", category["name"]), ("City", "Pune"), ("Work mode", "On-site")):
        select = filters.get_by_label(name, exact=True)
        select.select_option(label=value)
        expect(total).to_have_text("1 result")
        expect(cards).to_contain_text(special["title"])
        select.select_option(label="Any")
        expect(total).to_have_text("12 results")
    stipend = filters.get_by_label("Stipend at least (₹)")
    stipend.fill("20000")
    stipend.blur()
    expect(total).to_have_text("1 result")
    stipend.fill("")
    stipend.blur()
    expect(total).to_have_text("12 results")
    filters.get_by_role("combobox", name="Requires skill").fill("figma")
    filters.get_by_role("option", name=re.compile("^Figma ")).click()
    expect(total).to_have_text("1 result")
    filters.get_by_role("button", name="Remove Figma").click()
    expect(total).to_have_text("12 results")

    # These two filters leave the special posting out
    filters.get_by_label("Duration at most").select_option(label="3 months")
    expect(total).to_have_text("11 results")
    filters.get_by_label("Duration at most").select_option(label="Any")
    expect(total).to_have_text("12 results")
    filters.get_by_label("Only internships I'm eligible for").click()  # ticked once the URL has changed
    expect(total).to_have_text("11 results")

    page.reload()  # the filters are kept in the URL
    expect(total).to_have_text("11 results")
    expect(filters.get_by_label("Only internships I'm eligible for")).to_be_checked()


@pytest.mark.tc("TC-009")
def test_detail_page_shows_the_skill_gap(api, new_page, make_student, make_posting, recruiter, skill_id):
    student = make_student()
    mine = [{"skill_id": skill_id(name)} for name in ("Python", "Docker")]
    assert api.put("/students/me/skills", headers=student.headers, json={"skills": mine}).status_code == 200
    posting = make_posting(recruiter, required_skill_ids=[skill_id("Python"), skill_id("React")],
                           preferred_skill_ids=[skill_id("Docker"), skill_id("Figma")])
    page = new_page(student)
    page.goto(DETAIL.format(posting["id"]))
    gap = page.get_by_role("region", name="Your skill gap")
    for label, chip in (("Required skills you have", "✓ Python"), ("Required skills you are missing", "✗ React"),
                        ("Preferred skills you have", "✓ Docker"), ("Preferred skills you are missing", "✗ Figma")):
        expect(gap.get_by_role("list", name=label).get_by_role("listitem")).to_have_text([chip])


@pytest.mark.tc("TC-012")
def test_save_and_unsave(api, new_page, make_student, make_posting, recruiter):
    student = make_student()
    posting = make_posting(recruiter)
    page = new_page(student)
    page.goto(DETAIL.format(posting["id"]))
    page.get_by_role("button", name="Save", exact=False).click()
    expect(page.get_by_role("button", name="Saved")).to_have_attribute("aria-pressed", "true")
    # Saving again changes nothing: there is still one entry
    assert api.put(f"/internships/{posting['id']}/save", headers=student.headers).status_code == 204
    assert api.get("/students/me/saved", headers=student.headers).json()["total"] == 1

    page.goto("/student/saved")
    card = page.get_by_role("article", name=posting["title"])
    expect(card).to_have_count(1)
    card.get_by_role("button", name="Saved").click()
    expect(page.get_by_role("heading", name="Nothing saved yet")).to_be_visible()
    assert api.get("/students/me/saved", headers=student.headers).json()["total"] == 0


@pytest.mark.tc("TC-014")
def test_apply_with_a_note_only_once(api, new_page, make_student, make_posting, recruiter):
    student = make_student()
    posting = make_posting(recruiter)
    page = new_page(student)
    page.goto(DETAIL.format(posting["id"]))
    page.get_by_role("button", name="Apply", exact=True).click()
    page.get_by_label("Cover note (optional)").fill("I would like to learn from your team.")
    page.get_by_role("button", name="Send application").click()
    expect(page.get_by_text("Application sent.")).to_be_visible()
    (application,) = applications(api, student)
    assert (application["internship"]["id"], application["status"]) == (posting["id"], "applied")
    assert application["cover_note"] == "I would like to learn from your team."
    assert [h["to_status"] for h in application["history"]] == ["applied"]

    page.goto("/student/applications")
    row = page.get_by_role("row").filter(has_text=posting["title"])
    expect(row.get_by_role("cell", name="Applied", exact=True)).to_be_visible()

    # A second application is blocked on the page and by the API
    page.goto(DETAIL.format(posting["id"]))
    expect(page.get_by_text("You have applied.")).to_be_visible()
    expect(page.get_by_role("link", name="Track your application")).to_be_visible()
    expect(page.get_by_role("button", name="Apply", exact=True)).to_have_count(0)
    again = api.post(f"/internships/{posting['id']}/applications", headers=student.headers, json={})
    assert again.status_code == 409, again.text
    assert len(applications(api, student)) == 1


@pytest.mark.tc("TC-015")
def test_withdraw_only_before_shortlisting(api, new_page, make_student, make_posting, recruiter):
    student, other = make_student(), make_student()
    early, late = make_posting(recruiter), make_posting(recruiter)
    ids = {}
    for posting in (early, late):
        r = api.post(f"/internships/{posting['id']}/applications", headers=student.headers, json={})
        assert r.status_code == 201, r.text
        ids[posting["id"]] = r.json()["id"]
    for status in ("under_review", "shortlisted"):
        r = api.patch(f"/recruiter/applications/{ids[late['id']]}/status", headers=recruiter.headers,
                      json={"status": status})
        assert r.status_code == 200, r.text
    r = api.post(f"/applications/{ids[early['id']]}/withdraw", headers=other.headers)
    assert r.status_code == 404  # someone else's application

    page = new_page(student)
    page.goto("/student/applications")
    late_row = page.get_by_role("row").filter(has_text=late["title"])
    expect(late_row.get_by_role("cell", name="Shortlisted")).to_be_visible()
    expect(late_row.get_by_role("button", name="Withdraw")).to_have_count(0)
    assert api.post(f"/applications/{ids[late['id']]}/withdraw", headers=student.headers).status_code == 409

    row = page.get_by_role("row").filter(has_text=early["title"])
    row.get_by_role("button", name="Withdraw").click()
    page.get_by_role("dialog").get_by_role("button", name="Withdraw", exact=True).click()
    expect(row.get_by_role("cell", name="Withdrawn")).to_be_visible()
    row.get_by_role("button", name="History").click()
    expect(page.get_by_role("list", name=f"Status history for {early['title']}").get_by_role("listitem")).to_have_text(
        [re.compile("Applied"), re.compile("Withdrawn")])
    assert {a["id"]: a["status"] for a in applications(api, student)} == {
        ids[early["id"]]: "withdrawn", ids[late["id"]]: "shortlisted"}


@pytest.mark.tc("TC-017")
def test_delete_account_signs_out_and_blocks_login(api, new_page, make_student):
    student = make_student()
    page = new_page(student)
    page.goto("/student/profile")
    page.get_by_role("button", name="Delete my account").click()
    dialog = page.get_by_role("dialog")
    dialog.get_by_label("Password", exact=True).fill(student.password)
    dialog.get_by_role("button", name="Delete account").click()
    expect(dialog).to_have_count(0)
    page.goto("/student/profile")
    expect(page).to_have_url(re.compile("/login$"))  # signed out

    page.get_by_label("Email").fill(student.email)
    page.get_by_label("Password", exact=True).fill(student.password)
    page.get_by_role("button", name="Log in", exact=True).click()
    expect(page.get_by_role("alert")).to_be_visible()
    expect(page).to_have_url(re.compile("/login$"))
    r = api.post("/auth/login", json={"email": student.email, "password": student.password})
    assert r.status_code == 401
    assert api.get("/students/me/profile", headers=student.headers).status_code == 401


@pytest.mark.tc("TC-017")
def test_wrong_password_keeps_the_account_and_the_session(api, new_page, make_student):
    student = make_student()
    page = new_page(student)
    page.goto("/student/profile")
    page.get_by_role("button", name="Delete my account").click()
    dialog = page.get_by_role("dialog")
    with page.expect_response("**/students/me/delete-account") as response:
        dialog.get_by_label("Password", exact=True).fill("not-my-password")
        dialog.get_by_role("button", name="Delete account").click()
    assert response.value.status == 401
    assert profile(api, student)  # the account is still there
    expect(dialog.get_by_role("alert")).to_be_visible()  # the student is told why, and stays signed in


def test_unsaving_the_last_item_of_a_page_does_not_leave_a_blank_list(api, new_page, make_student, make_recruiter, make_posting):
    """11 saved postings: removing the only one on page 2 must show the 10 that are left."""
    student, owner = make_student(), make_recruiter()
    postings = [make_posting(owner) for _ in range(11)]
    for posting in postings:
        api.put(f"/internships/{posting['id']}/save", headers=student.headers).raise_for_status()
    page = new_page(student)
    page.goto("/student/saved")
    page.get_by_role("button", name="Next").click()
    expect(page.get_by_text(postings[0]["title"])).to_be_visible()  # newest first, so the oldest is on page 2
    page.locator("main li").get_by_role("button", name=re.compile("save", re.I)).click()
    expect(page.get_by_text(postings[-1]["title"])).to_be_visible()
    expect(page.get_by_text(postings[0]["title"])).to_have_count(0)
