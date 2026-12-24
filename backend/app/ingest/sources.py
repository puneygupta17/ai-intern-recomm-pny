"""The outside sources that postings are imported from. Pure data, so models, services and scripts can all use it.

To add a source: add it here (at most 10 characters, the size of internships.source), then write a migration that
extends the CHECK constraints on `internships` (see alembic/versions/0007_more_import_sources.py).
"""

from __future__ import annotations

# internships.source -> the name to show
IMPORT_SOURCES: dict[str, str] = {
    "greenhouse": "Greenhouse",
    "lever": "Lever",
    "himalayas": "Himalayas",
    "ashby": "Ashby",
    "workable": "Workable",
    "recruitee": "Recruitee",
}

# The description given to a company that an import creates. remove_non_india.py recognises such companies by it,
# so if a text is changed, companies stored with the old one are no longer cleaned up.
IMPORT_COMPANY_DESCRIPTIONS: dict[str, str] = {
    "greenhouse": "Imported from the company's public Greenhouse job board.",
    "lever": "Imported from the company's public Lever job board.",
    "himalayas": "Imported from the company's public listings on the Himalayas job site.",
    "ashby": "Imported from the company's public Ashby job board.",
    "workable": "Imported from the company's public Workable job board.",
    "recruitee": "Imported from the company's public Recruitee job board.",
}


def import_email(source: str, token: str) -> str:
    """The address of the inactive account that owns one board's postings (.invalid can never be registered)."""
    return f"{source}-{token.lower()}@import.invalid"
