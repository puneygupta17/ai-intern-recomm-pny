"""Ashby, Workable and Recruitee adapters: parsing only, no network."""

from datetime import date

import httpx
import pytest

from app.ingest.india import is_available_in_india
from app.ingest.small_boards import fetch_jobs, parse_ashby, parse_recruitee, parse_workable
from scripts.ingest_small_boards import parse_boards

ASHBY = {"id": "a1", "title": "Software Engineer - Internship", "department": "Engineering", "employmentType": "FullTime",
         "location": "Bangalore", "secondaryLocations": [], "isListed": True, "workplaceType": "OnSite",
         "address": {"postalAddress": {"addressRegion": "Karnataka ", "addressCountry": "India"}},
         "jobUrl": "https://jobs.ashbyhq.com/x/a1", "descriptionHtml": "<p>Build &amp; test in Python</p>"}
WORKABLE = {"shortcode": "W1", "title": "HR Intern", "employment_type": "Full-time", "telecommuting": True,
            "url": "https://apply.workable.com/j/W1", "description": "<p>Recruitment</p>",
            "locations": [{"city": "Pune", "region": "Maharashtra", "country": "India"}]}
RECRUITEE = {"id": 5, "title": "Marketing Intern", "status": "published", "hybrid": True, "close_at": "2027-01-31 00:00:00 UTC",
             "careers_url": "https://x.recruitee.com/o/m", "description": "<p>SEO</p>", "requirements": "<p>Excel</p>",
             "locations": [{"city": "Mumbai", "state": "Maharashtra", "country": "India"}]}


def test_ashby():
    p = parse_ashby(ASHBY)
    assert (p.external_id, p.location_text, p.work_mode) == ("a1", "Bangalore, Karnataka, India", "onsite")
    assert p.description == "Build & test in Python"
    assert parse_ashby({**ASHBY, "title": "Fellowship", "employmentType": "Intern"}) is not None
    assert parse_ashby({**ASHBY, "title": "Software Engineer"}) is None
    assert parse_ashby({**ASHBY, "isListed": False}) is None


def test_ashby_reads_secondary_locations():
    p = parse_ashby({**ASHBY, "location": "Palo Alto", "address": None, "secondaryLocations": [{"location": "Bengaluru"}]})
    assert p.location_text == "Palo Alto; Bengaluru"
    assert is_available_in_india(p.location_text)


def test_workable():
    p = parse_workable(WORKABLE)
    assert (p.location_text, p.work_mode, p.url) == ("Pune, Maharashtra, India", "remote", WORKABLE["url"])
    assert parse_workable({**WORKABLE, "title": "Internal Auditor"}) is None


def test_recruitee():
    p = parse_recruitee(RECRUITEE)
    assert (p.external_id, p.work_mode, p.deadline) == ("5", "hybrid", date(2027, 1, 31))
    assert "SEO" in p.description and "Excel" in p.description
    assert parse_recruitee({**RECRUITEE, "status": "closed"}) is None


def test_fetch_rejects_an_answer_without_jobs():
    client = httpx.Client(transport=httpx.MockTransport(lambda request: httpx.Response(200, json={"error": "x"})))
    with pytest.raises(ValueError):
        fetch_jobs("ashby", "x", client)


def test_board_lines():
    assert parse_boards(["# c", "ashby | x | X Co"]) == [("ashby", "x", "X Co")]
    with pytest.raises(ValueError):
        parse_boards(["other | x | X Co"])
