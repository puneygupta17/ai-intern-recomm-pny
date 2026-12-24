"""Stores imported postings (design §10.2, data ingestion). The network and parsing live in app/ingest.

Each board becomes one company with one inactive recruiter account that owns its postings, because an
internship's company is derived through `posted_by_id` (3NF, design §5.4). The account cannot log in.
Re-running is safe: a posting is matched on (source, external_id) and updated; one that disappears from
the board is closed; one that comes back is reopened.

Imported postings have no stipend, duration, start date or application deadline of their own. The columns are
NOT NULL, so placeholders are stored (stipend 0, 3 months, start = deadline) and are never shown: the
presenters hide them for imported rows. The deadline is today + ingest_ttl_days unless the board gives one, and
is pushed forward on every run, so a posting that stops being refreshed expires by itself (no scheduler).
"""

from __future__ import annotations

import secrets
from collections import Counter
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.ingest.greenhouse import Posting, graduate_degrees, is_high_school, match_city, parse_job
from app.ingest.skill_text import role_text
from app.models import (Category, City, Company, Degree, Internship, InternshipSkill, RecruiterProfile, User)
from recsys.skills import SkillMatcher

SOURCE = "greenhouse"
PLACEHOLDER_STIPEND = 0
PLACEHOLDER_MONTHS = 3


@dataclass
class ImportReport:
    board: str
    company: str = ""
    seen: int = 0  # internship postings found on the board
    created: int = 0
    updated: int = 0
    closed: int = 0
    skipped: Counter = field(default_factory=Counter)  # reason -> count

    def line(self) -> str:
        skipped = ", ".join(f"{n} {reason}" for reason, n in sorted(self.skipped.items())) or "none"
        return (f"{self.board} ({self.company}): {self.seen} internships found, {self.created} new, "
                f"{self.updated} updated, {self.closed} closed; skipped: {skipped}")


def _recruiter_for(db: Session, token: str, company_name: str) -> RecruiterProfile:
    email = f"greenhouse-{token.lower()}@import.invalid"
    user = db.scalar(select(User).where(User.email == email))
    if user is not None:
        return user.recruiter_profile
    company = db.scalar(select(Company).where(Company.name == company_name))
    if company is None:
        company = Company(name=company_name[:150], description="Imported from the company's public Greenhouse job board.")
        db.add(company)
        db.flush()
    # A random password nobody knows, and is_active=False: this account only owns postings.
    user = User(email=email, password_hash=hash_password(secrets.token_urlsafe(32)),
                full_name=f"{company_name[:80]} (imported)", role="recruiter", is_active=False)
    user.recruiter_profile = RecruiterProfile(company_id=company.id, job_title="Imported postings",
                                              approval_status="approved")
    db.add(user)
    db.flush()
    return user.recruiter_profile


def posting_skills(title: str, description: str, matcher: SkillMatcher) -> dict[int, str]:
    """skill id -> importance. Soft skills are preferred, unless the posting names no other skill
    (every posting needs a required one). If the role sections name none, the whole text is used."""
    found = matcher.extract(f"{title}\n{role_text(description)}") or matcher.extract(f"{title}\n{description}")
    hard = {s for s in found if matcher.entries[s].skill_type != "soft"}
    return {s: "required" if s in hard or not hard else "preferred" for s in sorted(found)}


def set_skills(i: Internship, skills: dict[int, str]) -> None:
    """Make the posting's skill rows equal `skills`, keeping the rows that stay."""
    kept = [row for row in i.skills if row.skill_id in skills]
    for row in kept:
        row.importance = skills[row.skill_id]
    have = {row.skill_id for row in kept}
    i.skills = kept + [InternshipSkill(skill_id=s, importance=imp) for s, imp in skills.items() if s not in have]


def _apply(i: Internship, p: Posting, category_id: int, city_id: int | None, skills: dict[int, str],
           degrees: list[Degree], deadline: date) -> None:
    i.title, i.description, i.category_id, i.work_mode = p.title, p.description, category_id, p.work_mode
    i.city_id, i.location_text, i.external_url = city_id, p.location_text or None, p.url
    i.stipend_monthly, i.duration_months, i.openings = PLACEHOLDER_STIPEND, PLACEHOLDER_MONTHS, 1
    i.start_date = i.deadline = deadline
    i.status = "open"
    i.eligible_degrees = degrees
    set_skills(i, skills)


def import_board(db: Session, token: str, company_name: str, jobs: list[dict], matcher: SkillMatcher,
                 today: date, ttl_days: int) -> ImportReport:
    """Upsert the internships among `jobs` and close the ones that left the board. Does not commit."""
    report = ImportReport(board=token, company=company_name)
    categories = {c.name: c.id for c in db.scalars(select(Category))}
    cities = {c.name.lower(): c.id for c in db.scalars(select(City))}
    degrees = {d.name: d for d in db.scalars(select(Degree))}
    recruiter = _recruiter_for(db, token, company_name)
    existing = {i.external_id: i for i in db.scalars(
        select(Internship).where(Internship.source == SOURCE, Internship.posted_by_id == recruiter.user_id))}
    seen_ids: set[str] = set()

    for job in jobs:
        p = parse_job(job)
        if p is None:
            continue
        report.seen += 1
        if is_high_school(p.title):  # an already-imported one is closed below, as it is not in seen_ids
            report.skipped["high school"] += 1
            continue
        if p.category_name is None or p.category_name not in categories:
            report.skipped["no matching category"] += 1
            continue
        if not p.description:
            report.skipped["no description"] += 1
            continue
        skills = posting_skills(p.title, p.description, matcher)
        if not skills:  # every posting needs at least one required skill (SRS)
            report.skipped["no recognised skills"] += 1
            continue
        deadline = p.deadline or today + timedelta(days=ttl_days)
        if deadline < today:
            report.skipped["deadline passed"] += 1
            continue
        if p.external_id in seen_ids:  # the board listed it twice
            continue
        seen_ids.add(p.external_id)
        city_id = match_city(p.location_text, cities)
        row = existing.get(p.external_id)
        if row is None:
            row = Internship(posted_by_id=recruiter.user_id, source=SOURCE, external_id=p.external_id,
                             approved_at=datetime.now(timezone.utc))
            db.add(row)
            report.created += 1
        else:
            report.updated += 1
        wanted = [degrees[n] for n in graduate_degrees(p.title) if n in degrees]
        _apply(row, p, categories[p.category_name], city_id, skills, wanted, deadline)

    for external_id, row in existing.items():
        if external_id not in seen_ids and row.status == "open":
            row.status = "closed"
            report.closed += 1
    db.flush()
    return report
