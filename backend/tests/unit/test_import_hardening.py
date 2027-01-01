"""Import rules added after the break test of 1 Jan 2027: place names, titles, text, dates, fees and fetch shapes."""

from datetime import date

import httpx
import pytest

from app.ingest.cli import explain
from app.ingest.greenhouse import (_deadline, categorise, fetch_board, html_to_text, is_programme_staff,
                                   work_mode_from_location)
from app.ingest.himalayas import IncompleteFetch, asks_for_fee, fetch_all, work_place
from app.ingest.india import is_available_in_india
from app.services.ingest_service import parse_all
from scripts.ingest_lever import parse_sites
from scripts.ingest_small_boards import parse_boards


@pytest.mark.parametrize("location", [
    "Remote (No India)", "India not supported", "Remote - APAC (ex-India)", "Anywhere but India", "Outside India",
    "APAC (India not eligible)", "Goa, Philippines", "Goa, Camarines Sur", "Durgapur, Bangladesh", "Patna, Scotland",
    "Thane, Australia", "NCR, Philippines", "India Point, Providence", "Remote, IN",
])
def test_places_that_are_not_in_india(location):
    assert not is_available_in_india(location)


@pytest.mark.parametrize("location", [
    "IN", "IND", "Remote - IND", "NCR", "Bharat", "BLR", "Ambala", "Karnal", "Sonipat", "Kharagpur", "Kanchipuram",
    "Navsari", "Vapi", "Aurangabad", "Sanand", "Neemrana", "Goa", "Non-technical role, India", "Remote - India / Non-US",
    "Outside Bangalore, India", "Remote, India",
])
def test_places_that_are_in_india(location):
    assert is_available_in_india(location)


@pytest.mark.parametrize("title", [
    "Director of Internship Programs", "Manager, Intern Program", "Senior Recruiter - Internships",
    "University Recruiter, Internships", "Internship Coordinator (Full-time, 5+ years)", "Internship Program Manager",
])
def test_jobs_that_run_internships(title):
    assert is_programme_staff(title)


@pytest.mark.parametrize("title", [
    "Software Engineer Intern", "Product Manager Intern", "HR Recruiter Intern", "Recruitment Coordinator Intern",
    "Product Manager - Internship Program", "Program Manager Internship", "Software Engineer - Internship Program",
    "Office of the Director Intern",
])
def test_titles_that_are_internships(title):
    assert not is_programme_staff(title)


def test_design_of_physical_things_is_not_ui_ux():
    for title in ("Mechanical Design Intern", "Electrical Design Intern", "VLSI Design Intern", "Fashion Design Intern"):
        assert categorise(title, []) is None, title
    assert categorise("Graphic Design Intern", []) == "UI/UX Design"


def test_not_remote_is_not_remote():
    for text in ("Not remote - Pune", "Pune (No remote work)", "Non-hybrid, Pune"):
        assert work_mode_from_location(text) == "onsite"
    assert work_mode_from_location("Remote, Pune") == "remote"
    assert work_place("Intern", "This is not a remote role. This role is onsite in Pune.", ["India"])[0] == "onsite"


def test_html_text_drops_code_and_keeps_less_than_signs():
    text = html_to_text("<p>Python<br/>SQL</p><script>alert(1)</script><style>.a{}</style><!-- note > x -->"
                        "<img alt='a>b'> if a < b and c > d: Git")
    assert text == "Python\nSQL\nif a < b and c > d: Git"


def test_deadline_is_the_date_in_india_and_bad_values_are_ignored():
    assert _deadline("2027-01-01T23:00:00-08:00") == date(2027, 1, 2)
    assert _deadline("TBD") is None
    assert _deadline("9999-12-31T23:00:00Z") is None  # cannot be converted


@pytest.mark.parametrize("text, asks", [
    ("No prior experience needed, registration fee Rs 500", True),
    ("Do not miss this: pay a registration fee", True),
    ("You must pay Rs 2000 as deposit", True),
    ("Pay Rs 999 to enrol", True),
    ("There is a fee of INR 1500", True),
    ("Students must purchase our course", True),
    ("You handle application fees for clients.", False),
    ("We do not charge any registration fee.", False),
    ("We pay Rs 10,000 as a stipend.", False),
])
def test_fee_requests(text, asks):
    assert asks_for_fee(text) is asks


def test_one_unreadable_job_does_not_stop_the_rest():
    def parse(job):
        return job["title"].strip() or None
    assert parse_all([{"title": "a"}, {"title": 7}, "text", {"title": " "}], parse) == (["a"], 2)


def _client(answer) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(lambda request: httpx.Response(200, json=answer(request))))


@pytest.mark.parametrize("listing", [{"error": "try later"}, {"jobs": None}, []])
def test_greenhouse_answer_without_a_job_list_is_an_error(listing):
    with _client(lambda r: listing if r.url.path.endswith("/jobs") else {"name": "Acme"}) as client:
        with pytest.raises(ValueError):
            fetch_board("acme", client)


@pytest.mark.parametrize("answer", [[1], {"error": "x"}, {"jobs": None, "totalCount": 3}])
def test_himalayas_answer_without_a_job_list_is_an_error(answer):
    with _client(lambda r: answer) as client, pytest.raises(IncompleteFetch):
        fetch_all(client)


def test_board_names_that_differ_only_in_case_are_refused():
    with pytest.raises(ValueError):
        parse_sites(["Acme | A", "acme | B"])
    with pytest.raises(ValueError):
        parse_boards(["ashby | Acme | A", "ashby | acme | B"])
    assert len(parse_boards(["ashby | acme | A", "workable | Acme | A"])) == 2


def test_configuration_mistakes_become_one_line():
    assert explain(FileNotFoundError(2, "No such file", "boards.txt")).endswith("'boards.txt'")
    assert explain(KeyError("x")) is None
