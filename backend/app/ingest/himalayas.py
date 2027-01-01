"""Himalayas remote-job adapter: fetch and parse only, no database.

Himalayas publishes its remote jobs as public JSON, with no key (https://himalayas.app/api.md):
    GET https://himalayas.app/jobs/api/search?employment_type=Intern&country=IN&exclude_worldwide=true&page=N
Conditions of use (https://himalayas.app/terms, clause 113): keep `applicationLink` unchanged as the apply link, name
Himalayas as the source with a visible link, show the jobs only on our own site (no feeds, no JobPosting structured
data), and remove jobs once they expire. `expiryDate` is when the listing ends, not an employer's closing date.
"""

from __future__ import annotations

import hashlib
import re
import time
from datetime import date, datetime
from zoneinfo import ZoneInfo

import httpx

from app.ingest.greenhouse import (MAX_DESCRIPTION_CHARS, MAX_LOCATION_CHARS, NOT_THIS_MODE, TIMEOUT_SECONDS, Posting,
                                   categorise, html_to_text, is_internship)
from app.ingest.india import is_available_in_india

SEARCH_URL = "https://himalayas.app/jobs/api/search"
SEARCH_PARAMS = {"employment_type": "Intern", "country": "IN", "exclude_worldwide": "true"}
INDIA_TIME = ZoneInfo("Asia/Kolkata")

SECONDS_BETWEEN_REQUESTS = 1.2
MAX_TRIES = 5  # per page, when the server answers 429 or 5xx
MAX_WAIT_SECONDS = 60
MAX_PAGES = 100  # a stop for a feed that never ends; 163 jobs were 9 pages on 24 Dec 2026
MAX_EXTERNAL_ID_CHARS = 100  # the size of internships.external_id
MAX_URL_CHARS = 500  # the size of internships.external_url

# `totalCount` is an estimate that "can run slightly high", so a small gap is normal (163 of 166 on 24 Dec 2026).
ALLOWED_GAP_JOBS = 5
ALLOWED_GAP_SHARE = 0.05

_REMOTE = re.compile(r"\b(remote(ly)?|work(ing)?[\s-]from[\s-](home|anywhere)|wfh)\b", re.IGNORECASE)
_OFFICE_WORD = r"(?P<mode>hybrid|on-?\s?site|in-?office|work from office)"
_TITLE_MODE = re.compile(rf"\b{_OFFICE_WORD}\b", re.IGNORECASE)
_STATED_MODE = re.compile(rf"\b(this|the) (role|position|internship|job)? ?is (an? )?(fully |strictly )?{_OFFICE_WORD}\b",
                          re.IGNORECASE)
# A short line of its own, "Job Location - Mumbai, Lucknow", or a residence rule, "must be staying in New Delhi".
_PLACE_LINES = [
    re.compile(r"^(?:job |work |office )?location\s*[:–-]\s*(?P<place>.{3,80})$", re.IGNORECASE | re.MULTILINE),
    re.compile(r"\b[Mm]ust be (?:currently )?(?:staying|living|residing|based|located) in (?P<place>[A-Z]\w+(?: [A-Z]\w+)*)"),
]

# The student is asked for money. "No registration fee" is the opposite, so a negation shortly before it, in the same
# clause, does not count.
_MONEY = r"(rs\.?|inr|₹)\s?[\d,]+"
_PAYER = r"(you|students?|candidates?|interns?|applicants?)"
_FEE = re.compile(
    r"(?P<before>[^.\n]{0,40})(\b(registration|application|enrol?lment|training|course|joining|processing|"
    r"program(me)?|internship|certificat(e|ion)|security) (fees?|deposit|charges?)\b|\brefundable (fee|deposit|amount)\b|"
    r"\b(pay|deposit) (a|an|the|us) [^.\n]{0,20}(fee|deposit|amount)\b|"
    rf"\b{_PAYER} (must|needs? to|have to|has to|should|will) (pay|deposit)\b|"
    rf"\b{_PAYER} (must|needs? to|have to|has to) (purchase|buy) (our|the|a)\b|"
    rf"\bpay {_MONEY} (to (enrol+|register|join|apply)\b|as (a )?(deposit|fee)\b)|"
    rf"\bfee of {_MONEY})", re.IGNORECASE)
_NEGATION = re.compile(r"\b(no|not|never|without|zero|free of|don['’]?t|doesn['’]?t|won['’]?t)(\s+[\w'’]+){0,3}\s*$",
                       re.IGNORECASE)
# The work is about fees ("you handle application fees"), so nothing is asked of the student.
_FEE_AS_WORK = re.compile(r"\b(handl|process|manag|collect|reconcil|calculat)\w*\s+$", re.IGNORECASE)

# Some listings are renewed for years: "Free Internship 2021", "Expected Start Date: 12/09/2022".
_YEAR = re.compile(r"\b(20\d\d)\b")
_START_YEAR = re.compile(r"\bstart(?:ing)? date\s*[:–-]\s*[^\n]{0,20}?\b(20\d\d)\b", re.IGNORECASE)


class IncompleteFetch(RuntimeError):
    """Fewer jobs than announced. Importing them would close postings that are still open."""


def _get_page(client: httpx.Client, page: int) -> dict:
    """One page of results; waits and tries again when the server is busy. Raises httpx errors on failure."""
    for attempt in range(1, MAX_TRIES + 1):
        response = client.get(SEARCH_URL, params={**SEARCH_PARAMS, "page": page}, timeout=TIMEOUT_SECONDS)
        busy = response.status_code == 429 or response.status_code >= 500
        if not busy or attempt == MAX_TRIES:
            break
        asked = response.headers.get("Retry-After", "")
        time.sleep(min(int(asked) if asked.isdigit() else 5 * 2 ** (attempt - 1), MAX_WAIT_SECONDS))
    response.raise_for_status()
    data = response.json()
    # An error answered with status 200 must not be read as the end of the list.
    if not isinstance(data, dict) or not isinstance(data.get("jobs"), list):
        raise IncompleteFetch("the answer holds no list of jobs")
    return data


def fetch_all(client: httpx.Client) -> list[dict]:
    """Every internship open to India, without repeats. Raises IncompleteFetch if too many are missing."""
    jobs: dict[str, dict] = {}
    announced = 0
    for page in range(1, MAX_PAGES + 1):
        if page > 1:
            time.sleep(SECONDS_BETWEEN_REQUESTS)
        data = _get_page(client, page)
        announced = max(announced, int(data.get("totalCount") or 0))
        if not data["jobs"]:  # the documented end; a short page is not the end
            break
        for job in data["jobs"]:
            if isinstance(job, dict) and job.get("guid"):  # anything else is counted as missing below
                jobs.setdefault(str(job["guid"]), job)
    else:
        raise IncompleteFetch(f"Himalayas still had results after {MAX_PAGES} pages")
    missing = announced - len(jobs)
    if not jobs or missing > max(ALLOWED_GAP_JOBS, announced * ALLOWED_GAP_SHARE):
        raise IncompleteFetch(f"Himalayas announced {announced} jobs but sent {len(jobs)}")
    return list(jobs.values())


def company_of(job: dict) -> tuple[str, str]:
    """(slug, name) of the hiring company; the slug is the stable key."""
    slug = (job.get("companySlug") or "").strip()
    return slug, (job.get("companyName") or "").strip() or slug


def external_id(guid: str) -> str:
    """The part of the guid after /companies/, which is stable. A long one is cut and ends in a hash of the whole."""
    key = guid.split("/companies/", 1)[-1]
    if len(key) <= MAX_EXTERNAL_ID_CHARS:
        return key
    digest = hashlib.sha256(key.encode()).hexdigest()[:12]
    return f"{key[:MAX_EXTERNAL_ID_CHARS - len(digest) - 1]}-{digest}"


def asks_for_fee(text: str) -> bool:
    """True if the text asks the student to pay (a sign of a scam)."""
    return any(not _NEGATION.search(m["before"]) and not _FEE_AS_WORK.search(m["before"])
               for m in _FEE.finditer(text))


def is_outdated(title: str, text: str, year: int) -> bool:
    """True if the title, or a start date in the text, names only years before `year`."""
    years = [int(y) for y in _YEAR.findall(title)] or [int(y) for y in _START_YEAR.findall(text)]
    return bool(years) and max(years) < year


def _stated_place(text: str) -> str:
    """The Indian place the text clearly gives as the job's location, or "" ("Remote/Mumbai" is not clear)."""
    for pattern in _PLACE_LINES:
        for m in pattern.finditer(text):
            place = m["place"].strip(" .")
            if is_available_in_india(place) and not _REMOTE.search(place) and place.lower() != "india":
                return place if re.search(r"\bindia\b", place, re.IGNORECASE) else f"{place}, India"
    return ""


def work_place(title: str, text: str, countries: list[str]) -> tuple[str, str]:
    """(work_mode, location_text). Remote, as on the board, unless the posting clearly says otherwise."""
    if "India" not in countries:  # also an empty list, which means worldwide
        return "remote", "Remote"
    text, title = NOT_THIS_MODE.sub(" ", text), NOT_THIS_MODE.sub(" ", title)
    place = _stated_place(text)
    stated = _TITLE_MODE.search(title) or _STATED_MODE.search(text)
    if not _REMOTE.search(f"{title}\n{text}") and (stated or place):
        words = stated["mode"] if stated else place
        mode = "hybrid" if "hybrid" in words.lower() else "onsite"
        return mode, (place or "India")[:MAX_LOCATION_CHARS]
    if len(countries) > 1:
        return "remote", "Remote; India"
    return "remote", f"Remote ({place or 'India'})"[:MAX_LOCATION_CHARS]


def _expiry(job: dict) -> datetime | None:
    raw = job.get("expiryDate")
    return datetime.fromtimestamp(raw, INDIA_TIME) if isinstance(raw, (int, float)) and raw > 0 else None


def skip_reason(job: dict, now: datetime) -> str | None:
    """Why a job is not imported, or None if it is. `now` must have a time zone."""
    title = (job.get("title") or "").strip()
    link = job.get("applicationLink") or ""
    if not title or not job.get("guid") or not company_of(job)[0]:
        return "incomplete"
    if not link or len(link) > MAX_URL_CHARS:  # the link may not be changed, so it is never cut
        return "no usable apply link"
    if not is_internship(title):
        return "title is not an internship"
    text = html_to_text(job.get("description") or "")
    if asks_for_fee(f"{title}\n{text}"):
        return "asks for a fee"
    if is_outdated(title, text, now.year):
        return "from a past year"
    expiry = _expiry(job)
    return "expired" if expiry and expiry <= now else None


def parse_job(job: dict) -> Posting | None:
    """A Posting, or None for a job that is not an internship, is out of date, asks for a fee or lacks a field."""
    if skip_reason(job, datetime.now(INDIA_TIME)):
        return None
    title = job["title"].strip()
    text = html_to_text(job.get("description") or "")
    mode, location = work_place(title, text, job.get("locationRestrictions") or [])
    expiry = _expiry(job)
    deadline: date | None = expiry.date() if expiry else None
    return Posting(
        external_id=external_id(job["guid"]), title=title[:150], description=text[:MAX_DESCRIPTION_CHARS],
        url=job["applicationLink"], location_text=location, work_mode=mode,
        # The title only: the board's own category tags are broad ("Operations") and would file jobs wrongly.
        category_name=categorise(title, []), deadline=deadline)
