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

from app.ingest.india import india_part, location_text

API = "https://boards-api.greenhouse.io/v1/boards"
TIMEOUT_SECONDS = 30
MAX_DESCRIPTION_CHARS = 10_000
MAX_LOCATION_CHARS = 200  # the size of internships.location_text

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
    ("DevOps and Cloud", r"\b(devops|cloud|sre|site reliability|infrastructure|platform reliability|azure|aws|"
                         r"network engineer\w*|systems? administrat\w*)\b"),
    ("UI/UX Design", r"\b(ux|ui|product design|designer|design)\b"),
    ("Mobile App Development", r"\b(mobile|ios|android|react native|flutter)\b"),
    ("Embedded Systems and IoT", r"\b(embedded|firmware|iot|hardware)\b"),
    ("Web Development", r"\b(front.?end|web|full.?stack|wordpress)\b"),
    ("Backend Development", r"\b(back.?end|software|engineer|engineering|developer|platform|java)\b"),
    ("Digital Marketing", r"\b(marketing|growth|brand|content|seo|social media|copywrit\w*|public relations|"
                          r"video edit\w*|youtube|ai visibility)\b"),
    ("Business and Finance Analysis", r"\b(finance|financial|business|strategy|accounting|analyst|operations)\b"),
]

_TECHNICAL = r"engineer\w*|developer|software|analytics|data (?!entry)\w*|machine learning"

# People, sales, operations, product and legal roles: (category, pattern, words that rule it out). They are checked
# first and on the title only, because departments are often broad ("Operations", "Business") or name the team that is
# served. A title ruled out here ("HR Analytics Intern", "Sales Engineer Intern") goes on to CATEGORY_RULES.
TITLE_RULES: list[tuple[str, str, str]] = [
    ("Human Resources", r"\b(talent ac?quisition|recruiter)\b", r"\b(engineer|developer) intern\b"),
    ("Human Resources", r"\b(hr|human resources?|recruit(ment|ing)|talent (operations|management)|"
                        r"people (operations|ops|partner|team)|interview coordinat\w*|bgv|background verification)\b",
     rf"\b({_TECHNICAL})\b"),
    ("Sales and Business Development", r"\b(sales|business development|sdr|bdr|lead generation)\b",
     rf"\b({_TECHNICAL}|marketing)\b"),
    ("Legal and Compliance", r"\b(legal|paralegal|law|company secretary|secretarial|compliance)\b",
     rf"\b({_TECHNICAL}|security|cyber\w*)\b"),
    ("Product and Project Management", r"\b(product|project|program) manage(r|ment)\b",
     rf"\b({_TECHNICAL}|marketing|construction)\b"),
    ("Operations and Customer Success", r"\b(operations?|(customer|client|community|candidate) (success|support)|"
                                        r"founder['’]?s['’]? office|data entry)\b",
     rf"\b({_TECHNICAL}|marketing|content|finance|financial|strategy|analyst|analysis|security|cloud|network|"
     r"infrastructure|platform|ml|ai|it|tech|devops|design)\b"),
]


# Physical-engineering and plant roles. The broad keyword rules ("engineer", "operations", ...) would otherwise file
# "Mechanical Engineering Intern" under Backend Development, so for the broad categories these titles are skipped.
BROAD_CATEGORIES = {"Backend Development", "Business and Finance Analysis", "Product and Project Management",
                    "Operations and Customer Success"}
NON_SOFTWARE_TITLE = re.compile(
    r"\b(mechanical|electrical|electronics?|manufacturing|propulsion|aerospace|avionics|structur\w*|thermal|civil|"
    r"chemical|materials?|industrial|mechatronics|machinist|technician|welding|fabrication|quality engineer\w*|"
    r"test engineer\w*|facilities|warehouse|logistics|supply chain)\b", re.IGNORECASE)

# Titles a category's keyword rule wrongly picks up ("RF Design" is not UI/UX; "Sales Engineer" is not backend).
CATEGORY_EXCLUSIONS: dict[str, re.Pattern] = {
    # Content, hardware and analytics roles that only mention AI.
    "Machine Learning and AI": re.compile(r"\b(creative content|hardware intern\w*|data analytics (&|and) ai|"
                                          r"ai visibility)\b", re.IGNORECASE),
    "Business and Finance Analysis": re.compile(r"\b(it intern|tech support)\b", re.IGNORECASE),
    "UI/UX Design": re.compile(r"\b(rf|radio frequency|systems? engineer\w*|game|level design\w*|circuit|analog|asic|"
                               r"sales|support|product manag\w*)\b", re.IGNORECASE),
    "Backend Development": re.compile(r"\b(rf|radio frequency|radiation|game design\w*|level design\w*|sales|"
                                      r"(technical|customer|product) support|support engineer\w*|product manag\w*|ai visibility)\b",
                                      re.IGNORECASE),
}

# City spellings used by job boards -> our city names (compared in lower case).
CITY_ALIASES = {"bangalore": "bengaluru", "bombay": "mumbai", "gurgaon": "gurugram", "delhi": "new delhi",
                "madras": "chennai", "calcutta": "kolkata", "cochin": "kochi"}

# "BS" and "MS" are matched case-sensitively; the words are not.
_BACHELORS = re.compile(r"(?i:\bbachelor'?s?\b|\bundergrad\w*|\bb\.?tech\b)|\bBS\b|\bB\.S\.|\bBSc\b|\bB\.E\.")
_PHD = re.compile(r"\bph\.?\s?d\b|\bdoctoral\b", re.IGNORECASE)
_MASTERS = re.compile(r"(?i:\bmaster['’]?s\b)|\bMS\b|\bM\.S\.|\bMSc\b")
_MBA = re.compile(r"\bmba\b", re.IGNORECASE)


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
    """Our category for a posting, or None if no rule fits (the importer then skips it)."""
    for name, pattern, ruled_out in TITLE_RULES:
        if re.search(pattern, title, re.IGNORECASE) and not re.search(ruled_out, title, re.IGNORECASE):
            return None if name in BROAD_CATEGORIES and NON_SOFTWARE_TITLE.search(title) else name
    haystack = " ".join([title, *departments])
    for name, pattern in CATEGORY_RULES:
        if re.search(pattern, haystack, re.IGNORECASE):
            if excluded_from(name, title):
                continue
            if name in BROAD_CATEGORIES and NON_SOFTWARE_TITLE.search(title):
                return None
            return name
    return None


def excluded_from(category: str, title: str) -> bool:
    pattern = CATEGORY_EXCLUSIONS.get(category)
    return bool(pattern and pattern.search(title))


def graduate_degrees(title: str) -> list[str]:
    """Degrees a graduate-only title asks for; empty (no restriction) if it names none or also takes Bachelor's."""
    if _BACHELORS.search(title):
        return []
    degrees: list[str] = []
    if _MASTERS.search(title):
        degrees += ["MCA", "M.Tech"]
    if _MBA.search(title):
        degrees.append("MBA")
    if _PHD.search(title):
        degrees.append("PhD")
    return degrees


def match_city(location: str, cities: dict[str, int]) -> int | None:
    """The id of the first of our cities named in the location. `cities` maps lower-case name -> id."""
    names = {name: cid for name, cid in cities.items()}
    names.update({alias: cities[name] for alias, name in CITY_ALIASES.items() if name in cities})
    found = [(m.start(), cid) for name, cid in names.items()
             if (m := re.search(rf"\b{re.escape(name)}\b", location, re.IGNORECASE))]
    return min(found)[1] if found else None


def work_mode_from_location(location: str) -> str:
    text = location.lower()
    if "hybrid" in text:
        return "hybrid"
    return "remote" if "remote" in text else "onsite"


def work_mode(job: dict, location: str) -> str:
    """Remote or hybrid if the board's 'Workplace Type' field or the location says so, else onsite."""
    for item in job.get("metadata") or []:
        if str(item.get("name", "")).lower() == "workplace type" and item.get("value"):
            value = str(item["value"]).lower()
            if "remote" in value:
                return "remote"
            if "hybrid" in value:
                return "hybrid"
    return work_mode_from_location(location)


def _deadline(raw) -> date | None:
    if not raw:
        return None
    try:
        return datetime.fromisoformat(str(raw).replace("Z", "+00:00")).date()
    except ValueError:
        return None


def office_locations(job: dict) -> list[str]:
    """The places of the offices the job is attached to: each office's address if it has one, else its name."""
    offices = job.get("offices") or []
    return [text for o in offices if (text := (o.get("location") or o.get("name") or "").strip())]


def parse_job(job: dict) -> Posting | None:
    """A Posting for an internship job, or None for any other job or a job without an id, title or link."""
    title = (job.get("title") or "").strip()
    if not title or not is_internship(title) or job.get("id") is None or not job.get("absolute_url"):
        return None
    location = ((job.get("location") or {}).get("name") or "").strip()
    location = location_text(location, office_locations(job), MAX_LOCATION_CHARS)
    # For a job in several countries, "Remote, US; Pune, India" is an onsite job for a student in India.
    mode = work_mode(job, india_part(location) or location)
    departments = [d.get("name", "") for d in job.get("departments") or []]
    return Posting(
        external_id=str(job["id"]), title=title[:150], description=html_to_text(job.get("content", ""))[:MAX_DESCRIPTION_CHARS],
        url=job["absolute_url"][:500], location_text=location, work_mode=mode,
        category_name=categorise(title, departments), deadline=_deadline(job.get("application_deadline")))
