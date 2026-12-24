"""Ashby, Workable and Recruitee adapters: fetch and parse only, no database.

All three publish a company's open roles as public JSON, with no key:
    Ashby      GET https://api.ashbyhq.com/posting-api/job-board/{token}   -> {"jobs": [...]}
    Workable   GET https://www.workable.com/api/accounts/{token}?details=true -> {"jobs": [...]}
    Recruitee  GET https://{token}.recruitee.com/api/offers/               -> {"offers": [...]}
Recruitee's documentation says a company-issued token is needed from 10 Feb 2027, so that import will then stop.
None of them gives an application deadline that can be relied on, except Recruitee's `close_at`.
"""

from __future__ import annotations

import html
from collections.abc import Callable
from datetime import date

import httpx

from app.ingest.greenhouse import (MAX_DESCRIPTION_CHARS, MAX_LOCATION_CHARS, TIMEOUT_SECONDS, Posting, categorise,
                                   html_to_text, is_internship, work_mode_from_location)
from app.ingest.india import location_text

URLS = {
    "ashby": "https://api.ashbyhq.com/posting-api/job-board/{token}",
    "workable": "https://www.workable.com/api/accounts/{token}?details=true",
    "recruitee": "https://{token}.recruitee.com/api/offers/",
}


def fetch_jobs(source: str, token: str, client: httpx.Client) -> list[dict]:
    """Every open job of one board. Raises an httpx error, or ValueError if the answer holds no list of jobs."""
    response = client.get(URLS[source].format(token=token), timeout=TIMEOUT_SECONDS, follow_redirects=True)
    response.raise_for_status()
    data = response.json()
    jobs = data.get("offers" if source == "recruitee" else "jobs") if isinstance(data, dict) else None
    if not isinstance(jobs, list):
        raise ValueError("the answer holds no list of jobs")
    return jobs


def _join(*parts: str | None) -> str:
    """ "Pune", "Maharashtra", "India" -> "Pune, Maharashtra, India", without empty or repeated parts."""
    return ", ".join(dict.fromkeys(p.strip() for p in parts if p and p.strip()))


def _posting(external_id: object, title: str | None, markup: str, url: str | None, places: list[str],
             mode: str | None, department: str | None, deadline: date | None = None) -> Posting | None:
    title = " ".join((title or "").split())
    if not external_id or not title or not url:
        return None
    location = location_text("; ".join(dict.fromkeys(p for p in places if p)), limit=MAX_LOCATION_CHARS)
    return Posting(
        external_id=str(external_id)[:100], title=title[:150],
        # The HTML is escaped once, but html_to_text expects Greenhouse's double escaping.
        description=html_to_text(html.escape(markup))[:MAX_DESCRIPTION_CHARS], url=url[:500], location_text=location,
        work_mode=mode or work_mode_from_location(location),
        category_name=categorise(title, [department] if department else []), deadline=deadline)


def parse_ashby(job: dict) -> Posting | None:
    """A Posting for a listed internship, else None."""
    if not (is_internship(job.get("title") or "") or job.get("employmentType") == "Intern") or job.get("isListed") is False:
        return None

    def place(item: dict) -> str:
        address = (item.get("address") or {}).get("postalAddress") or item.get("address") or {}
        return _join(item.get("location"), address.get("addressLocality"), address.get("addressRegion"),
                     address.get("addressCountry"))

    mode = {"onsite": "onsite", "remote": "remote", "hybrid": "hybrid"}.get((job.get("workplaceType") or "").lower())
    places = [place(job), *(place(s) for s in job.get("secondaryLocations") or [])]
    return _posting(job.get("id"), job.get("title"), job.get("descriptionHtml") or "", job.get("jobUrl"), places,
                    mode or ("remote" if job.get("isRemote") else None), job.get("department"))


def parse_workable(job: dict) -> Posting | None:
    """A Posting for an internship, else None."""
    if not is_internship(job.get("title") or "") and not is_internship(job.get("employment_type") or ""):
        return None
    places = [_join(p.get("city"), p.get("region"), p.get("country")) for p in job.get("locations") or []]
    places = places or [_join(job.get("city"), job.get("state"), job.get("country"))]
    return _posting(job.get("shortcode"), job.get("title"), job.get("description") or "", job.get("url"), places,
                    "remote" if job.get("telecommuting") else None, job.get("department"))


def parse_recruitee(job: dict) -> Posting | None:
    """A Posting for a published internship, else None."""
    if not is_internship(job.get("title") or "") or job.get("status", "published") != "published":
        return None
    places = [_join(p.get("city") or p.get("name"), p.get("state"), p.get("country")) for p in job.get("locations") or []]
    places = places or [job.get("location") or ""]
    mode = "hybrid" if job.get("hybrid") else "remote" if job.get("remote") else "onsite"
    closes = (job.get("close_at") or "")[:10]
    return _posting(job.get("id"), job.get("title"), f"{job.get('description') or ''}\n{job.get('requirements') or ''}",
                    job.get("careers_url") or job.get("careers_apply_url"), places, mode, job.get("department"),
                    date.fromisoformat(closes) if closes else None)


PARSERS: dict[str, Callable[[dict], Posting | None]] = {
    "ashby": parse_ashby, "workable": parse_workable, "recruitee": parse_recruitee}
