"""Lever job-site adapter: fetch and parse only, no database.

Lever publishes each company's open roles as public JSON, with no key:
    GET https://api.lever.co/v0/postings/{site}?mode=json -> [{"id": ..., "text": title, ...}, ...]
`site` is the last part of the company's jobs.lever.co/<site> address (upper and lower case matter). The answer does
not hold the company's display name, so the caller supplies it (backend/lever_sites.txt).
"""

from __future__ import annotations

import html

import httpx

from app.ingest.greenhouse import (MAX_DESCRIPTION_CHARS, MAX_LOCATION_CHARS, TIMEOUT_SECONDS, Posting, categorise,
                                   html_to_text, is_internship, work_mode_from_location)
from app.ingest.india import india_part, is_available_in_india, location_text

API = "https://api.lever.co/v0/postings"
WORK_MODES = {"onsite": "onsite", "on-site": "onsite", "remote": "remote", "hybrid": "hybrid"}


def fetch_site(site: str, client: httpx.Client) -> list[dict]:
    """Every open job of one site. Raises an httpx error, or ValueError if the answer is not a list of jobs."""
    response = client.get(f"{API}/{site}", params={"mode": "json"}, timeout=TIMEOUT_SECONDS)
    response.raise_for_status()
    jobs = response.json()
    if not isinstance(jobs, list):
        raise ValueError("the answer is not a list of postings")
    return jobs


def _markup_text(markup: str) -> str:
    """Lever's HTML is escaped once, but html_to_text expects Greenhouse's double escaping."""
    return html_to_text(html.escape(markup or ""))


def _description(job: dict) -> str:
    """The introduction, each list under its heading (responsibilities, requirements, ...) and the closing text.

    The salary text is included because some companies write the whole role in it.
    """
    lists = [f"{(item.get('text') or '').strip()}\n{_markup_text(item.get('content'))}" for item in job.get("lists") or []]
    parts = [_markup_text(job.get("description")), *lists, _markup_text(job.get("salaryDescription")),
             _markup_text(job.get("additional"))]
    return "\n\n".join(p.strip() for p in parts if p.strip())


def _location(job: dict) -> str:
    """Every location, joined with "; ", with the country added where it says something new.

    `country` is a two-letter code that belongs to the main location. India is added only if no location names it
    ("Remote" -> "Remote; India"). Any other code stays on the main location, so "Hyderabad" in "PK" is not India.
    """
    categories = job.get("categories") or {}
    main = (categories.get("location") or "").strip()
    others = [text for item in categories.get("allLocations") or [] if (text := (item or "").strip()) and text != main]
    country = (job.get("country") or "").strip().upper()
    if country and country != "IN":
        main = f"{main}, {country}" if main else country
    location = "; ".join(dict.fromkeys(p for p in (main, *others) if p))
    if country == "IN" and not is_available_in_india(location):
        location = f"{location}; India" if location else "India"
    return location_text(location, limit=MAX_LOCATION_CHARS)


def parse_posting(job: dict) -> Posting | None:
    """A Posting for an internship, or None for any other job or a job without an id, title or link."""
    title = " ".join((job.get("text") or "").split())
    categories = job.get("categories") or {}
    if not title or not job.get("id") or not job.get("hostedUrl"):
        return None
    if not (is_internship(title) or is_internship(categories.get("commitment") or "")):
        return None
    location = _location(job)
    mode = WORK_MODES.get((job.get("workplaceType") or "").lower())  # "unspecified" is not in the table
    departments = [name for key in ("department", "team") if (name := categories.get(key))]
    return Posting(
        external_id=str(job["id"]), title=title[:150], description=_description(job)[:MAX_DESCRIPTION_CHARS],
        url=job["hostedUrl"][:500], location_text=location,
        work_mode=mode or work_mode_from_location(india_part(location) or location),
        category_name=categorise(title, departments), deadline=None)  # Lever gives no application deadline
