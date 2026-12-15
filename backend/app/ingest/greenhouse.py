"""Greenhouse job-board adapter: fetch and parse only, no database.

Greenhouse publishes each company's open roles as public JSON, with no key:
    GET https://boards-api.greenhouse.io/v1/boards/{token}        -> {"name": ...}
    GET https://boards-api.greenhouse.io/v1/boards/{token}/jobs?content=true -> {"jobs": [...]}
`content` is HTML that has been escaped once more, so it is unescaped, then stripped to plain text here.
Only postings whose title says "intern" are kept. The mapping to our categories is a keyword heuristic.
"""

from __future__ import annotations

import html
import re
from dataclasses import dataclass
from datetime import date, datetime

import httpx

API = "https://boards-api.greenhouse.io/v1/boards"
TIMEOUT_SECONDS = 30
MAX_DESCRIPTION_CHARS = 10_000

_INTERN = re.compile(r"\bintern(ship)?s?\b", re.IGNORECASE)
_HIGH_SCHOOL = re.compile(r"\bhigh[\s-]?school\b", re.IGNORECASE)
_TAGS = re.compile(r"<[^>]+>")
_BLOCKS = re.compile(r"</?(p|div|br|li|ul|ol|h[1-6]|tr)\b[^>]*>", re.IGNORECASE)

# First match wins, so the specific areas come before the broad ones. Matched on title and department names.
CATEGORY_RULES: list[tuple[str, str]] = [
    ("Machine Learning and AI", r"\b(machine learning|ml|ai|deep learning|nlp|computer vision)\b"),
    ("Data Science", r"\bdata scien"),
    ("Data Analytics", r"\b(data analy|analytics|business intelligence|bi analyst)"),
    ("Cybersecurity", r"\b(security|cyber|infosec)\b"),
    ("DevOps and Cloud", r"\b(devops|cloud|sre|site reliability|infrastructure|platform reliability)\b"),
    ("UI/UX Design", r"\b(ux|ui|product design|designer|design)\b"),
    ("Mobile App Development", r"\b(mobile|ios|android)\b"),
    ("Embedded Systems and IoT", r"\b(embedded|firmware|iot|hardware)\b"),
    ("Web Development", r"\b(front.?end|web|full.?stack)\b"),
    ("Backend Development", r"\b(back.?end|software|engineer|engineering|developer|platform)\b"),
    ("Digital Marketing", r"\b(marketing|growth|brand|content|seo|social media)\b"),
    ("Business and Finance Analysis", r"\b(finance|financial|business|strategy|accounting|analyst|operations)\b"),
]


# Physical-engineering and plant roles. The broad keyword rules ("engineer", "operations", ...) would otherwise file
# "Mechanical Engineering Intern" under Backend Development, so for the two broad categories these titles are skipped.
BROAD_CATEGORIES = {"Backend Development", "Business and Finance Analysis"}
NON_SOFTWARE_TITLE = re.compile(
    r"\b(mechanical|electrical|electronics?|manufacturing|propulsion|aerospace|avionics|structur\w*|thermal|civil|"
    r"chemical|materials?|industrial|mechatronics|machinist|technician|welding|fabrication|quality engineer\w*|"
    r"test engineer\w*|facilities|warehouse|logistics|supply chain)\b", re.IGNORECASE)


@dataclass(frozen=True)
class Posting:
    """One internship as read from a board, before it is matched to our reference data."""
    external_id: str
    title: str
    description: str
    url: str
    location_text: str
    work_mode: str  # onsite | remote | hybrid
    category_name: str | None
    deadline: date | None  # only if the board states one


def fetch_board(token: str, client: httpx.Client) -> tuple[str, list[dict]]:
    """The company name and every open job (with description) on one board. Raises httpx errors on failure."""
    name = client.get(f"{API}/{token}", timeout=TIMEOUT_SECONDS)
    name.raise_for_status()
    jobs = client.get(f"{API}/{token}/jobs", params={"content": "true"}, timeout=TIMEOUT_SECONDS)
    jobs.raise_for_status()
    return name.json().get("name") or token, jobs.json().get("jobs", [])


def is_internship(title: str) -> bool:
    return bool(_INTERN.search(title))


def is_high_school(title: str) -> bool:
    """High-school programmes are not for college students, so they are not imported."""
    return bool(_HIGH_SCHOOL.search(title))


def html_to_text(escaped: str) -> str:
    """Greenhouse sends escaped HTML: unescape, turn block tags into line breaks, drop the rest."""
    markup = html.unescape(escaped or "")
    text = html.unescape(_TAGS.sub("", _BLOCKS.sub("\n", markup)))
    lines = (re.sub(r"[ \t ]+", " ", line).strip() for line in text.splitlines())
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


def categorise(title: str, departments: list[str]) -> str | None:
    haystack = " ".join([title, *departments])
    for name, pattern in CATEGORY_RULES:
        if re.search(pattern, haystack, re.IGNORECASE):
            if name in BROAD_CATEGORIES and NON_SOFTWARE_TITLE.search(title):
                return None
            return name
    return None


def work_mode(job: dict, location: str) -> str:
    """The board's 'Workplace Type' field if it has one, else the word 'remote' in the location."""
    for item in job.get("metadata") or []:
        if str(item.get("name", "")).lower() == "workplace type" and item.get("value"):
            value = str(item["value"]).lower()
            if "remote" in value:
                return "remote"
            if "hybrid" in value:
                return "hybrid"
            return "onsite"
    return "remote" if "remote" in location.lower() else "onsite"


def _deadline(raw) -> date | None:
    if not raw:
        return None
    try:
        return datetime.fromisoformat(str(raw).replace("Z", "+00:00")).date()
    except ValueError:
        return None


def parse_job(job: dict) -> Posting | None:
    """A Posting for an internship job, or None for any other job or a job without an id, title or link."""
    title = (job.get("title") or "").strip()
    if not title or not is_internship(title) or job.get("id") is None or not job.get("absolute_url"):
        return None
    location = ((job.get("location") or {}).get("name") or "").strip()
    departments = [d.get("name", "") for d in job.get("departments") or []]
    return Posting(
        external_id=str(job["id"]), title=title[:150], description=html_to_text(job.get("content", ""))[:MAX_DESCRIPTION_CHARS],
        url=job["absolute_url"][:500], location_text=location[:200], work_mode=work_mode(job, location),
        category_name=categorise(title, departments), deadline=_deadline(job.get("application_deadline")))
