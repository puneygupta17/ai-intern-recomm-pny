"""Apply the current import rules to postings that are already stored (run after `alembic upgrade head`).

    python scripts/backfill_imports.py --dry-run    # report, change nothing
    python scripts/backfill_imports.py

Updates degrees, city, work mode, skills and wrongly matched categories of imported postings, using the
stored title, description and location. A posting that is not available in India, or whose title fits no
category, is closed, as the importer would skip it (remove_non_india.py deletes the former for good). Covers every
import source. Safe to run again: a second run changes nothing.
"""

from __future__ import annotations

import argparse
import sys
from collections import Counter

from sqlalchemy import select
from sqlalchemy.orm import Session

import app.ingest.cli  # noqa: F401  (first: plain messages for configuration mistakes)
from app.db.session import SessionLocal
from app.ingest.greenhouse import (categorise, excluded_from, graduate_degrees, is_programme_staff, match_city,
                                   work_mode_from_location)
from app.ingest.india import india_part, is_available_in_india
from app.ingest.sources import IMPORT_SOURCES
from app.models import Category, City, Degree, Internship
from app.services.features import skill_entries
from app.services.ingest_service import posting_skills, set_skills
from recsys.skills import SkillMatcher


def backfill(db: Session, matcher: SkillMatcher) -> Counter:
    """Returns how many postings changed in each way. Does not commit."""
    changed: Counter = Counter()
    categories = {c.name: c.id for c in db.scalars(select(Category))}
    names = {cid: name for name, cid in categories.items()}
    cities = {c.name.lower(): c.id for c in db.scalars(select(City))}
    degrees = {d.name: d for d in db.scalars(select(Degree))}
    for i in db.scalars(select(Internship).where(Internship.source.in_(IMPORT_SOURCES)).order_by(Internship.id)):
        changed["checked"] += 1
        if not is_available_in_india(i.location_text or ""):
            if i.status == "open":
                i.status = "closed"
                changed["closed (not in India)"] += 1
            continue
        if is_programme_staff(i.title):
            if i.status == "open":
                i.status = "closed"
                changed["closed (runs an internship programme)"] += 1
            continue
        place = india_part(i.location_text)
        wanted = [degrees[n] for n in graduate_degrees(i.title) if n in degrees]
        if {d.id for d in wanted} != {d.id for d in i.eligible_degrees}:
            i.eligible_degrees = wanted
            changed["degrees"] += 1
        city_id = match_city(place, cities)
        if city_id is not None and city_id != i.city_id:
            i.city_id = city_id
            changed["city"] += 1
        # Only for Greenhouse, where the importer reads the mode from the location too. The other boards state it
        # themselves, which is not stored apart, so a change here would be undone by the next import.
        mode = work_mode_from_location(place)
        if i.source == "greenhouse" and i.work_mode == "onsite" and mode != "onsite":
            i.work_mode = mode
            changed["work mode"] += 1
        if excluded_from(names[i.category_id], i.title):
            new = categorise(i.title, [])
            if new in categories:
                i.category_id = categories[new]
                changed["category"] += 1
            elif i.status == "open":
                i.status = "closed"
                changed["closed (no category)"] += 1
        skills = posting_skills(i.title, i.description, matcher)
        if skills and skills != {s.skill_id: s.importance for s in i.skills}:
            set_skills(i, skills)
            changed["skills"] += 1
    db.flush()
    return changed


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dry-run", action="store_true", help="roll back at the end, so nothing is saved")
    args = parser.parse_args()
    with SessionLocal() as db:
        changed = backfill(db, SkillMatcher(skill_entries(db)))
        for what, n in changed.items():
            print(f"{what}: {n}")
        if args.dry_run:
            db.rollback()
            print("dry run: nothing saved")
        else:
            db.commit()
    return 0


if __name__ == "__main__":
    sys.exit(main())
