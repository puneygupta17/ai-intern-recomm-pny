"""Stores imported postings (design §10.2, data ingestion). The network and parsing live in app/ingest.

Each company on a source gets one inactive recruiter account that owns its postings, because an internship's
company is derived through `posted_by_id` (3NF, design §5.4). The account cannot log in. The sources are listed in
app/ingest/sources.py; an import never changes another source's postings or accounts, but companies are shared by
name, and a posting that is already open from another source is skipped as a duplicate.
Re-running is safe: a posting is matched on (source, external_id) and updated; one that disappears from
the source is closed; one that comes back is reopened. Only postings available in India are kept
(app/ingest/india.py), and a company without any gets no row or account.

Imported postings have no stipend, duration, start date or application deadline of their own. The columns are
NOT NULL, so placeholders are stored (stipend 0, 3 months, start = deadline) and are never shown: the
presenters hide them for imported rows. The deadline is today + ingest_ttl_days unless the source gives one, and
is pushed forward on every run, so a posting that stops being refreshed expires by itself (no scheduler).
"""

from __future__ import annotations

import re
import secrets
from collections import Counter
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.ingest.greenhouse import Posting, graduate_degrees, is_high_school, match_city, parse_job
from app.ingest.india import india_part, is_available_in_india
from app.ingest.skill_text import role_text
from app.ingest.sources import IMPORT_COMPANY_DESCRIPTIONS, IMPORT_SOURCES, import_email
from app.models import (Category, City, Company, Degree, Internship, InternshipSkill, RecruiterProfile, User)
from recsys.skills import SkillMatcher

MAX_COMPANY_NAME = 150  # the size of companies.name
PLACEHOLDER_STIPEND = 0
PLACEHOLDER_MONTHS = 3


@dataclass
class ImportReport:
    board: str  # the company's token on the source
    company: str = ""
    seen: int = 0  # internship postings found on the source
    created: int = 0
    updated: int = 0
    closed: int = 0
    skipped: Counter = field(default_factory=Counter)  # reason -> count

    def line(self) -> str:
        skipped = ", ".join(f"{n} {reason}" for reason, n in sorted(self.skipped.items())) or "none"
        return (f"{self.board} ({self.company}): {self.seen} internships found, {self.created} new, "
                f"{self.updated} updated, {self.closed} closed; skipped: {skipped}")


def _find_recruiter(db: Session, source: str, token: str) -> RecruiterProfile | None:
    user = db.scalar(select(User).where(User.email == import_email(source, token)))
    return user.recruiter_profile if user else None


def _create_recruiter(db: Session, source: str, token: str, company_name: str) -> RecruiterProfile:
    company = db.scalar(select(Company).where(func.lower(Company.name) == company_name.lower())
                        .order_by(Company.id).limit(1))
    if company is None:
        company = Company(name=company_name, description=IMPORT_COMPANY_DESCRIPTIONS[source])
        db.add(company)
        db.flush()
    # A random password nobody knows, and is_active=False: this account only owns postings.
    user = User(email=import_email(source, token), password_hash=hash_password(secrets.token_urlsafe(32)),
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


def _normalised(title: str) -> str:
    """Lower case, with punctuation and spacing evened out: "Data-Analyst  Intern" -> "data analyst intern"."""
    return " ".join(re.findall(r"\w+", title.lower()))


def _titles_elsewhere(db: Session, source: str, company_name: str, today: date) -> set[str]:
    """Normalised titles of this company's open postings that came from any other source."""
    return {_normalised(t) for t in db.scalars(
        select(Internship.title)
        .join(RecruiterProfile, RecruiterProfile.user_id == Internship.posted_by_id)
        .join(Company, Company.id == RecruiterProfile.company_id)
        .where(Internship.source != source, Internship.status == "open", Internship.deadline >= today,
               func.lower(Company.name) == company_name.lower()))}


def import_postings(db: Session, source: str, token: str, company_name: str, postings: list[Posting],
                    matcher: SkillMatcher, today: date, ttl_days: int) -> ImportReport:
    """Upsert `postings`, all of one company's internships on one source, and close its postings that are not in
    the list. `token` identifies the company on the source. Does not commit."""
    if source not in IMPORT_SOURCES:
        raise ValueError(f"unknown import source: {source}")
    company_name = company_name.strip()[:MAX_COMPANY_NAME]
    report = ImportReport(board=token, company=company_name)
    categories = {c.name: c.id for c in db.scalars(select(Category))}
    cities = {c.name.lower(): c.id for c in db.scalars(select(City))}
    degrees = {d.name: d for d in db.scalars(select(Degree))}
    recruiter = _find_recruiter(db, source, token)  # created below, with the first posting that is accepted
    existing: dict[str, Internship] = {}
    if recruiter is not None:
        existing = {i.external_id: i for i in db.scalars(
            select(Internship).where(Internship.source == source, Internship.posted_by_id == recruiter.user_id))}
    # Ids are unique within a source, so a posting stored under another of its accounts (the company's token
    # changed, or two boards list the same job) is taken over instead of being inserted twice.
    known = existing | {i.external_id: i for i in db.scalars(
        select(Internship).where(Internship.source == source,
                                 Internship.external_id.in_([p.external_id for p in postings])))}
    elsewhere = _titles_elsewhere(db, source, company_name, today)
    seen_ids: set[str] = set()

    for p in postings:
        report.seen += 1
        # An already-imported posting that is skipped here is closed below, as it is not in seen_ids.
        if not is_available_in_india(p.location_text):
            report.skipped["not in India"] += 1
            continue
        if is_high_school(p.title):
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
        if _normalised(p.title) in elsewhere:
            report.skipped["duplicate"] += 1
            continue
        if p.external_id in seen_ids:  # the source listed it twice
            continue
        seen_ids.add(p.external_id)
        if recruiter is None:
            recruiter = _create_recruiter(db, source, token, company_name)
        city_id = match_city(india_part(p.location_text), cities)
        row = known.get(p.external_id)
        if row is None:
            row = Internship(source=source, external_id=p.external_id, approved_at=datetime.now(timezone.utc))
            db.add(row)
            report.created += 1
        else:
            report.updated += 1
        row.posted_by_id = recruiter.user_id
        wanted = [degrees[n] for n in graduate_degrees(p.title) if n in degrees]
        _apply(row, p, categories[p.category_name], city_id, skills, wanted, deadline)

    for external_id, row in existing.items():
        if external_id not in seen_ids and row.status == "open":
            row.status = "closed"
            report.closed += 1
    db.flush()
    return report


def close_absent_accounts(db: Session, source: str, seen_tokens: set[str]) -> int:
    """Close the open postings of this source's accounts whose token is not in `seen_tokens`; returns how many.

    For a source read as one list, where a company with nothing left simply does not appear. Call it only after
    a complete fetch: a missing token closes that account's postings. Does not commit.
    """
    seen = {import_email(source, t) for t in seen_tokens}
    rows = db.scalars(select(Internship).join(User, User.id == Internship.posted_by_id)
                      .where(Internship.source == source, Internship.status == "open", User.email.not_in(seen))).all()
    for row in rows:
        row.status = "closed"
    db.flush()
    return len(rows)


def import_board(db: Session, token: str, company_name: str, jobs: list[dict], matcher: SkillMatcher,
                 today: date, ttl_days: int) -> ImportReport:
    """Import the internships among the raw jobs of one Greenhouse board. Does not commit."""
    postings = [p for job in jobs if (p := parse_job(job)) is not None]
    return import_postings(db, "greenhouse", token, company_name, postings, matcher, today, ttl_days)
