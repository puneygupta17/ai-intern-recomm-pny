"""Decides whether a posting is available in India, from its location text. Pure functions, no database.

The site lists internships in India only. A location counts as Indian when it names India, or an Indian state or
city. "Remote", "APAC" or an empty location is not enough on its own; the offices a job board attaches to the job
are looked at only in that case, because a location that names a place is more precise than the office list.

Used by every import adapter, so nothing here depends on one job board.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable

# Each entry is a regular expression. Common names that are also ordinary places elsewhere (Salem, Kota, Anand,
# Hassan) are left out on purpose: they count only when the location also names India or the state.
_STATES = [
    "andhra pradesh", "arunachal pradesh", "assam", "bihar", "chhattisgarh", "goa", "gujarat", "haryana",
    "himachal pradesh", "jharkhand", "karnataka", "kerala", "madhya pradesh", "maharashtra", "manipur", "meghalaya",
    "mizoram", "nagaland", "odisha", "orissa", "punjab", "rajasthan", "sikkim", "tamil ?nadu", "telangana", "tripura",
    "uttar pradesh", "uttarakhand", "west bengal", "jammu", "kashmir", "ladakh", "puducherry", "pondicherry",
    "lakshadweep", "andaman",
]
_CITIES = [
    "bengaluru", "bangalore", "mumbai", "bombay", "new delhi", "delhi", "gurugram", "gurgaon", "noida", "ghaziabad",
    "faridabad", "manesar", "hyderabad", "secunderabad", "chennai", "madras", "kolkata", "calcutta", "howrah", "pune",
    "pimpri", "chinchwad", "hinjewadi", "thane", "nashik", "nagpur", "solapur", "kolhapur", "ahmedabad", "gandhinagar",
    "gift city", "surat", "vadodara", "baroda", "rajkot", "jaipur", "jodhpur", "udaipur", "chandigarh", "mohali",
    "panchkula", "ludhiana", "amritsar", "jalandhar", "lucknow", "kanpur", "varanasi", "prayagraj", "allahabad",
    "agra", "meerut", "dehradun", "roorkee", "shimla", "srinagar", "indore", "bhopal", "jabalpur", "gwalior",
    "raipur", "bhilai", "patna", "ranchi", "jamshedpur", "dhanbad", "bhubaneswar", "cuttack", "rourkela", "guwahati",
    "shillong", "imphal", "agartala", "siliguri", "durgapur", "visakhapatnam", "vizag", "vijayawada", "guntur",
    "nellore", "tirupati", "sri city", "warangal", "coimbatore", "madurai", "tiruchirappalli", "trichy", "tiruppur",
    "vellore", "hosur", "sriperumbudur", "kochi", "cochin", "thiruvananthapuram", "trivandrum", "kozhikode", "calicut",
    "thrissur", "mysore", "mysuru", "mangalore", "mangaluru", "manipal", "hubli", "hubballi", "belgaum", "belagavi",
    "panaji", "ambala", "karnal", "sonipat", "panipat", "rohtak", "hisar", "bhiwadi", "neemrana", "moradabad",
    "aligarh", "bareilly", "gorakhpur", "jhansi", "ajmer", "bikaner", "bhavnagar", "jamnagar", "vapi", "navsari",
    "sanand", "ujjain", "bilaspur", "bokaro", "kharagpur", "silchar", "dibrugarh", "aurangabad", "sambhajinagar",
    "ahmednagar", "amravati", "nanded", "latur", "sangli", "satara", "jalgaon", "kanchipuram", "tirunelveli", "erode",
    "kurnool", "rajahmundry", "kakinada", "karimnagar", "anantapur", "kollam", "kannur", "palakkad", "davangere",
    "bellary", "tumkur", "udupi",
    # Other ways of naming India or its capital region
    "bharat", "ncr", "blr",
]
# Longest first, so that "new delhi" is read as a whole and not as "delhi".
_PLACE = re.compile(r"\b(" + "|".join(sorted(_STATES + _CITIES, key=len, reverse=True)) + r")\b", re.IGNORECASE)

# "Indiana" does not match \bindia\b. The rest are places outside India whose name contains the word.
_INDIA = re.compile(r"(?<!\blittle )\bindia\b(?! (quay|docks?|street|wharf|hook|point)\b)", re.IGNORECASE)
# The country code. "IN" is also Indiana, so it counts only on its own; "IND" is matched in capitals.
_INDIA_CODE = re.compile(r"^\s*IN\s*$|\bIND\b")
# "Remote - APAC (excluding India)", "Remote (No India)", "India not supported"
_INDIA_EXCLUDED = re.compile(
    r"\b(excluding|excludes?|except(ing)?|other than|not (in|available in|open to))\b[^;()]*?\bindia\b|"
    r"\b(no|non|ex|but|outside( of)?)[\s-]+india\b|"
    r"\bindia\b[\s:-]*((is|are) )?(not (eligible|supported|included|available|accepted|considered)|excluded)",
    re.IGNORECASE)

# A same-named place in another country, told apart by what follows the name ("Delhi, NY", "Hyderabad, Pakistan").
_NORTH_AMERICA = re.compile(
    r"[\s,(-]*(charter township\b|township\b|hills\b|beach\b|"
    r"(usa?|u\.s\.a?\.?|united states|canada|can|alabama|alaska|arizona|arkansas|california|colorado|connecticut|"
    r"delaware|florida|georgia|hawaii|idaho|illinois|indiana|iowa|kansas|kentucky|louisiana|maine|maryland|"
    r"massachusetts|michigan|minnesota|mississippi|missouri|montana|nebraska|nevada|new hampshire|new jersey|"
    r"new mexico|new york|north carolina|north dakota|ohio|oklahoma|oregon|pennsylvania|rhode island|south carolina|"
    r"south dakota|tennessee|texas|utah|vermont|virginia|washington|west virginia|wisconsin|wyoming|ontario|quebec|"
    r"british columbia|alberta|manitoba|saskatchewan|nova scotia|new brunswick)\b|"
    # Two-letter codes must end the item, so "Delhi or London" is not Oregon. "IN" is left out: it is also India.
    r"(al|ak|az|ar|ca|co|ct|de|fl|ga|hi|id|il|ia|ks|ky|la|me|md|ma|mi|mn|ms|mo|mt|ne|nv|nh|nj|nm|ny|nc|nd|oh|ok|or|pa|"
    r"ri|sc|sd|tx|ut|vt|va|wa|wv|wi|wy|on|qc|bc|ab)(?=\s*([,)]|\d|$)))", re.IGNORECASE)
_PAKISTAN = re.compile(r".*\b(pakistan|pak|pk|sindh?|lahore|karachi|islamabad|rawalpindi|faisalabad|multan)\b",
                       re.IGNORECASE)
_AUSTRALIA = re.compile(r"[\s,(-]*(australia|victoria|vic|nsw|new south wales|tasmania|tas)\b", re.IGNORECASE)
_NAMESAKES: dict[str, list[re.Pattern]] = {
    "hyderabad": [_PAKISTAN], "punjab": [_PAKISTAN], "kashmir": [_PAKISTAN],
    "delhi": [_NORTH_AMERICA], "madras": [_NORTH_AMERICA], "calcutta": [_NORTH_AMERICA], "bombay": [_NORTH_AMERICA],
    "baroda": [_NORTH_AMERICA], "lucknow": [_NORTH_AMERICA, _AUSTRALIA],
    "howrah": [_AUSTRALIA], "mangalore": [_AUSTRALIA], "thane": [_AUSTRALIA],
    "goa": [re.compile(r".*\b(philippines|camarines)\b", re.IGNORECASE)],
    "ncr": [re.compile(r".*\b(philippines|manila|canada|ottawa|atlanta)\b", re.IGNORECASE)],
    "patna": [re.compile(r".*\bscotland\b", re.IGNORECASE)],
    "durgapur": [re.compile(r".*\bbangladesh\b", re.IGNORECASE)],
    "kochi": [re.compile(r".*\bjapan\b", re.IGNORECASE)], "surat": [re.compile(r"\s+thani\b", re.IGNORECASE)],
}

_SEPARATORS = re.compile(r"\s*[;|/•\n]\s*")
# Words that say how or roughly where, but name no place. What remains after removing them is a place.
_VAGUE = re.compile(r"\b(remote|hybrid|on-?site|in-?office|multiple|various|several|locations?|offices?|anywhere|"
                    r"flexible|distributed|n/a|global(ly)?|worldwide|apac|blank|work|from|home|wfh|tbd|or|and)\b", re.IGNORECASE)


def _plain(text: str) -> str:
    """Accents removed, so that spellings such as "Bengalūru" match."""
    return "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))


def _names_india(part: str) -> bool:
    text = _plain(part)
    if _INDIA_EXCLUDED.search(text):
        return False
    if _INDIA.search(text) or _INDIA_CODE.search(text):
        return True
    for m in _PLACE.finditer(text):
        after = text[m.end():]
        # A pattern that starts with ".*" checks the whole item: the country may come first ("Lahore, Punjab").
        blocked = any(p.match(text if p.pattern.startswith(".*") else after) for p in _NAMESAKES.get(m.group().lower(), []))
        if not blocked:
            return True
    return False


def _is_vague(part: str) -> bool:
    return not re.search(r"[^\W\d_]", _VAGUE.sub(" ", part))


def india_part(location: str) -> str:
    """The location without the places outside India ("London; Pune (Hybrid)" -> "Pune (Hybrid)").

    Empty if the location does not name India. Items that name no place ("Remote") are kept, as they apply to all.
    """
    parts = [p for p in _SEPARATORS.split(location or "") if p.strip()]
    if not any(_names_india(p) for p in parts):
        return ""
    return "; ".join(p for p in parts if _names_india(p) or _is_vague(p))


def is_available_in_india(location: str) -> bool:
    """True if the location names India, or a state or city in India."""
    return bool(india_part(location))


def location_text(location: str, offices: Iterable[str] = (), limit: int = 200) -> str:
    """The location to store, at most `limit` characters, which `is_available_in_india` can judge again later.

    If the board's location names no place, the job's Indian offices are added to it. If cutting the text to the
    limit would lose the Indian places, only those are kept.
    """
    if _is_vague(location):
        # An office called "Remote India" says where, not how: the job itself may be in an office.
        places = (re.sub(r"\bremote\b[\s:,-]*", "", o, flags=re.IGNORECASE).strip() for o in offices)
        indian = list(dict.fromkeys(p for p in places if is_available_in_india(p)))
        location = "; ".join([p for p in (location, *indian) if p])
    if is_available_in_india(location) and not is_available_in_india(location[:limit]):
        location = india_part(location)
    return location[:limit]
