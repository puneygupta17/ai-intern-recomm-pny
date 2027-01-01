"""The Lever adapter and its import script: no network (httpx.MockTransport) and no database."""

import sys
from collections import Counter
from contextlib import nullcontext
from types import SimpleNamespace

import httpx
import pytest

from app.ingest.india import is_available_in_india
from app.ingest.lever import fetch_site, parse_posting
from scripts import ingest_lever


def job(**over):
    base = {"id": "abc-1", "text": "Data Analyst  Intern", "hostedUrl": "https://jobs.lever.co/acme/abc-1",
            "country": "IN", "workplaceType": "onsite",
            "categories": {"commitment": "Intern", "department": "Data", "team": "Insights", "location": "Pune",
                           "allLocations": ["Pune", "Mumbai, MH"]},
            "description": "<div>Join us &amp; learn.</div>",
            "lists": [{"text": "Requirements", "content": "<li>SQL</li><li>&lt;2 years of work</li>"}],
            "salaryDescription": "<div>Learn Python.</div>", "additional": "<p>Apply soon.</p>"}
    return base | over


def places(country, location, *more):
    return job(country=country, categories={"location": location, "allLocations": [location, *more]})


def test_parse_posting_maps_the_fields():
    p = parse_posting(job())
    assert (p.external_id, p.title, p.url) == ("abc-1", "Data Analyst Intern", "https://jobs.lever.co/acme/abc-1")
    assert (p.location_text, p.work_mode, p.category_name, p.deadline) == ("Pune; Mumbai, MH", "onsite", "Data Analytics", None)


def test_description_holds_the_text_the_lists_and_the_closing_text():
    text = parse_posting(job()).description
    assert [line for line in text.splitlines() if line] == [
        "Join us & learn.", "Requirements", "SQL", "<2 years of work", "Learn Python.", "Apply soon."]
    assert parse_posting(job(description=None, lists=None, salaryDescription=None, additional=None)).description == ""


@pytest.mark.parametrize("title, commitment, kept", [
    ("Data Analyst Intern", "Full-time", True), ("Data Analyst", "Internship", True),
    ("Data Analyst", "Full time (Intern)", True), ("Data Analyst", "Full-time", False),
    ("Internal Auditor", None, False)])
def test_an_internship_is_known_by_title_or_commitment(title, commitment, kept):
    parsed = parse_posting(job(text=title, categories={"commitment": commitment, "location": "Pune"}))
    assert (parsed is not None) is kept


@pytest.mark.parametrize("missing", ["id", "text", "hostedUrl"])
def test_a_job_without_id_title_or_link_is_ignored(missing):
    assert parse_posting(job(**{missing: None})) is None


@pytest.mark.parametrize("posting, location, in_india", [
    (places("IN", "Remote"), "Remote; India", True),
    (places("IN", "Bengaluru"), "Bengaluru", True),
    (places("US", "Remote"), "Remote, US", False),
    (places("US", "New York", "Pune"), "New York, US; Pune", True),
    (places("PK", "Hyderabad"), "Hyderabad, PK", False),
    (places(None, "Remote"), "Remote", False),
    (job(categories={"commitment": "Intern"}), "India", True)])
def test_the_country_helps_to_judge_the_location(posting, location, in_india):
    text = parse_posting(posting | {"text": "Sales Intern"}).location_text
    assert text == location
    assert is_available_in_india(text) is in_india


def test_work_mode_comes_from_the_workplace_type_then_from_the_location():
    assert parse_posting(job(workplaceType="hybrid")).work_mode == "hybrid"
    unspecified = places("IN", "Remote (India)") | {"workplaceType": "unspecified"}
    assert parse_posting(unspecified).work_mode == "remote"


def client_for(handler):
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_fetch_site_returns_the_jobs_and_raises_on_any_other_answer():
    def handler(request):
        assert request.url.params["mode"] == "json"
        answers = {"/v0/postings/acme": httpx.Response(200, json=[job()]),
                   "/v0/postings/odd": httpx.Response(200, json={"ok": False})}
        return answers.get(request.url.path, httpx.Response(404, json={"ok": False}))

    with client_for(handler) as client:
        assert fetch_site("acme", client) == [job()]
        with pytest.raises(ValueError):
            fetch_site("odd", client)
        with pytest.raises(httpx.HTTPStatusError):
            fetch_site("gone", client)


def test_parse_sites_reads_names_and_rejects_a_line_without_one():
    assert ingest_lever.parse_sites(["# note", "", "acme | Acme (India)  # checked"]) == {"acme": "Acme (India)"}
    with pytest.raises(ValueError):
        ingest_lever.parse_sites(["acme"])


def test_script_skips_a_failed_site_and_still_imports_an_empty_one(monkeypatch, capsys):
    """A failed fetch must not reach the import (it would close postings); an empty site must reach it."""
    imported, ended = {}, Counter()

    def fake_fetch(site, client):
        if site == "down":
            raise httpx.ConnectError("no route")
        return [] if site == "empty" else [job(), job(id="abc-2", text="Manager", categories={})]

    def fake_import(db, source, token, name, postings, matcher, today, ttl_days, close_missing):
        imported[source, token, name] = [p.external_id for p in postings]
        return SimpleNamespace(line=lambda: f"{token} done")

    db = SimpleNamespace(commit=lambda: ended.update(["commit"]), rollback=lambda: ended.update(["rollback"]))
    monkeypatch.setattr(ingest_lever, "fetch_site", fake_fetch)
    monkeypatch.setattr(ingest_lever, "import_postings", fake_import)
    monkeypatch.setattr(ingest_lever, "guarded", lambda db, source, today, force, work, token=None: (work(), None))
    monkeypatch.setattr(ingest_lever, "SessionLocal", lambda: nullcontext(db))
    monkeypatch.setattr(ingest_lever, "skill_entries", lambda db: [])
    monkeypatch.setattr(ingest_lever, "CRAWL_DELAY_SECONDS", 0)
    sites = ["--site", "down | Down", "--site", "empty | Empty", "--site", "acme | Acme"]

    monkeypatch.setattr(sys, "argv", ["ingest_lever.py", *sites, "--dry-run"])
    assert ingest_lever.main() == 1
    assert imported == {("lever", "empty", "Empty"): [], ("lever", "acme", "Acme"): ["abc-1"]}
    assert ended == {"rollback": 1}
    out = capsys.readouterr()
    assert "down: could not fetch" in out.err and "acme done" in out.out

    monkeypatch.setattr(sys, "argv", ["ingest_lever.py", *sites[2:]])
    assert ingest_lever.main() == 0
    assert ended == {"rollback": 1, "commit": 1}
