"""The Himalayas adapter: fetching and parsing only, no database and no network (httpx.MockTransport)."""

from datetime import datetime, timedelta

import httpx
import pytest

from app.ingest import himalayas
from app.ingest.himalayas import (INDIA_TIME, IncompleteFetch, asks_for_fee, company_of, external_id, fetch_all,
                                  is_outdated, parse_job, skip_reason)
from app.ingest.india import is_available_in_india

NOW = datetime.now(INDIA_TIME)
IN_A_MONTH = NOW + timedelta(days=30)


def job(**over) -> dict:
    base = {"title": "Data Analyst Intern", "companyName": "Example Co", "companySlug": "example-co",
            "locationRestrictions": ["India"], "description": "<p>Use <b>SQL</b> &amp; Python.</p>",
            "expiryDate": int(IN_A_MONTH.timestamp()),
            "applicationLink": "https://himalayas.app/companies/example-co/jobs/data-analyst-intern?utm_source=api",
            "guid": "https://himalayas.app/companies/example-co/jobs/data-analyst-intern"}
    return base | over


def client_for(pages: dict[int, list[dict]], total: int, calls: list[int] | None = None) -> httpx.Client:
    def answer(request: httpx.Request) -> httpx.Response:
        page = int(request.url.params["page"])
        if calls is not None:
            calls.append(page)
        return httpx.Response(200, json={"totalCount": total, "jobs": pages.get(page, [])})
    return httpx.Client(transport=httpx.MockTransport(answer))


@pytest.fixture(autouse=True)
def waits(monkeypatch) -> list[float]:
    """Record the pauses instead of sleeping."""
    seconds: list[float] = []
    monkeypatch.setattr(himalayas.time, "sleep", seconds.append)
    return seconds


# --- fetching ---

def test_fetch_all_reads_until_an_empty_page_and_drops_repeats(waits):
    calls: list[int] = []
    pages = {1: [job(guid="a"), job(guid="b")], 2: [job(guid="b")], 3: [job(guid="c")]}
    jobs = fetch_all(client_for(pages, 3, calls))
    assert [j["guid"] for j in jobs] == ["a", "b", "c"]
    assert calls == [1, 2, 3, 4]  # a short page is not the end
    assert waits == [himalayas.SECONDS_BETWEEN_REQUESTS] * 3


def test_a_small_gap_is_allowed_but_an_incomplete_set_raises():
    pages = {1: [job(guid=str(n)) for n in range(163)]}
    assert len(fetch_all(client_for(pages, 166))) == 163
    with pytest.raises(IncompleteFetch):
        fetch_all(client_for(pages, 200))
    with pytest.raises(IncompleteFetch):
        fetch_all(client_for({}, 0))


def test_a_feed_that_never_ends_raises(monkeypatch):
    monkeypatch.setattr(himalayas, "MAX_PAGES", 2)
    with pytest.raises(IncompleteFetch):
        fetch_all(client_for({n: [job(guid=str(n))] for n in range(1, 5)}, 4))


def test_busy_answers_are_retried_then_given_up(waits):
    answers = [httpx.Response(429, headers={"Retry-After": "7"}), httpx.Response(503),
               httpx.Response(200, json={"totalCount": 1, "jobs": [job()]}),
               httpx.Response(200, json={"totalCount": 1, "jobs": []})]
    client = httpx.Client(transport=httpx.MockTransport(lambda request: answers.pop(0)))
    assert len(fetch_all(client)) == 1
    assert waits == [7, 10, himalayas.SECONDS_BETWEEN_REQUESTS]

    always_busy = httpx.Client(transport=httpx.MockTransport(lambda request: httpx.Response(429)))
    with pytest.raises(httpx.HTTPStatusError):
        fetch_all(always_busy)


# --- parsing ---

def test_parse_job_maps_fields_and_keeps_the_apply_link():
    p = parse_job(job())
    assert (p.external_id, p.title) == ("example-co/jobs/data-analyst-intern", "Data Analyst Intern")
    assert p.url == job()["applicationLink"]
    assert p.description == "Use SQL & Python."
    assert (p.work_mode, p.location_text, p.category_name) == ("remote", "Remote (India)", "Data Analytics")
    assert p.deadline == IN_A_MONTH.date()
    assert company_of(job()) == ("example-co", "Example Co")


def test_jobs_that_are_not_imported_have_a_reason():
    cases = {
        "title is not an internship": job(title="Panel Helpdesk Trainee (Voice)"),
        "expired": job(expiryDate=int((NOW - timedelta(hours=1)).timestamp())),
        "asks for a fee": job(description="<p>A refundable deposit of Rs 999 is required.</p>"),
        "from a past year": job(title="Free Internship 2021"),
        "no usable apply link": job(applicationLink="https://himalayas.app/" + "x" * 500),
        "incomplete": job(guid=None),
    }
    for reason, item in cases.items():
        assert skip_reason(item, NOW) == reason
        assert parse_job(item) is None
    assert skip_reason(job(), NOW) is None


def test_no_expiry_date_means_no_deadline():
    assert parse_job(job(expiryDate=None)).deadline is None


@pytest.mark.parametrize("text, expected", [
    ("Pay a registration fee of Rs 500 to confirm.", True),
    ("Training fee: Rs 2,000", True),
    ("There is no registration fee.", False),
    ("We never ask you to pay a fee.", False),
    ("Fixed-fee engagements for our clients. Stipend: Rs 10,000.", False),
])
def test_fee_requests(text, expected):
    assert asks_for_fee(text) is expected


def test_postings_of_past_years():
    assert is_outdated("HR Intern", "Expected Start Date: 12/09/2022", 2026)
    assert not is_outdated("Intern 2025/2026", "", 2026)
    assert not is_outdated("HR Intern", "Founded in 2019. Batches 2024, 2025. Start date: immediately", 2026)


def test_countries_decide_whether_it_is_in_india():
    many = parse_job(job(locationRestrictions=["Nepal", "India", "Kenya"]))
    assert many.location_text == "Remote; India" and is_available_in_india(many.location_text)
    for countries in ([], ["Nepal"], None):  # an empty list means worldwide, which is not enough
        assert not is_available_in_india(parse_job(job(locationRestrictions=countries)).location_text)


@pytest.mark.parametrize("title, text, expected", [
    ("HR Intern", "<p>Location: Pune, Maharashtra</p>", ("onsite", "Pune, Maharashtra, India")),
    ("HR Intern (Hybrid)", "<p>Location: Pune</p>", ("hybrid", "Pune, India")),
    ("HR Intern", "<p>This is an on-site role.</p>", ("onsite", "India")),
    # Contradictory text stays remote, but the place is shown.
    ("HR Intern", "<p>This is a remote position.</p><p>Job Location - Mumbai</p>", ("remote", "Remote (Mumbai, India)")),
    ("HR Intern", "<p>Remote. Must be currently staying in New Delhi or relocate</p>", ("remote", "Remote (New Delhi, India)")),
    # Not a clear statement of where the job is.
    ("HR Intern", "<p>Location: Remote/Panchgani Maharashtra India</p>", ("remote", "Remote (India)")),
    ("HR Intern", "<p>Job Location: Remote/Hybrid/In-Office</p>", ("remote", "Remote (India)")),
    ("HR Intern", "<p>Our head office is in Mumbai.</p>", ("remote", "Remote (India)")),
    ("HR Intern", "<p>Must be based in India</p>", ("remote", "Remote (India)")),
])
def test_work_mode_and_place(title, text, expected):
    p = parse_job(job(title=title, description=text))
    assert (p.work_mode, p.location_text) == expected
    assert is_available_in_india(p.location_text)


def test_long_ids_are_cut_but_stay_different():
    prefix = "https://himalayas.app/companies/example-co/jobs/" + "a" * 120
    first, second = external_id(prefix + "1"), external_id(prefix + "2")
    assert len(first) == len(second) == 100 and first != second
    assert first == external_id(prefix + "1")
