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
from app.ingest.greenhouse import Posting, is_high_school, parse_job
from app.models import (Category, City, Company, Internship, InternshipSkill, RecruiterProfile, User)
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


def _apply(i: Internship, p: Posting, category_id: int, city_id: int | None, skill_ids: list[int],
           deadline: date) -> None:
    i.title, i.description, i.category_id, i.work_mode = p.title, p.description, category_id, p.work_mode
    i.city_id, i.location_text, i.external_url = city_id, p.location_text or None, p.url
    i.stipend_monthly, i.duration_months, i.openings = PLACEHOLDER_STIPEND, PLACEHOLDER_MONTHS, 1
    i.start_date = i.deadline = deadline
    i.status = "open"
    wanted = set(skill_ids)
    kept = [s for s in i.skills if s.skill_id in wanted]
    have = {s.skill_id for s in kept}
    i.skills = kept + [InternshipSkill(skill_id=s, importance="required") for s in sorted(wanted - have)]


def import_board(db: Session, token: str, company_name: str, jobs: list[dict], matcher: SkillMatcher,
                 today: date, ttl_days: int) -> ImportReport:
    """Upsert the internships among `jobs` and close the ones that left the board. Does not commit."""
    report = ImportReport(board=token, company=company_name)
    categories = {c.name: c.id for c in db.scalars(select(Category))}
    cities = {c.name.lower(): c.id for c in db.scalars(select(City))}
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
        skill_ids = sorted(matcher.extract(f"{p.title}\n{p.description}"))
        if not skill_ids:  # every posting needs at least one required skill (SRS)
            report.skipped["no recognised skills"] += 1
            continue
        deadline = p.deadline or today + timedelta(days=ttl_days)
        if deadline < today:
            report.skipped["deadline passed"] += 1
            continue
        if p.external_id in seen_ids:  # the board listed it twice
            continue
        seen_ids.add(p.external_id)
        city_id = next((cid for name, cid in cities.items() if name in p.location_text.lower()), None)
        row = existing.get(p.external_id)
        if row is None:
            row = Internship(posted_by_id=recruiter.user_id, source=SOURCE, external_id=p.external_id,
                             approved_at=datetime.now(timezone.utc))
            db.add(row)
            report.created += 1
        else:
            report.updated += 1
        _apply(row, p, categories[p.category_name], city_id, skill_ids, deadline)

    for external_id, row in existing.items():
        if external_id not in seen_ids and row.status == "open":
            row.status = "closed"
            report.closed += 1
    db.flush()
    return report
