"""Load the SYNTHETIC Phase 4 dataset into the database as demo data (for development and the UI).

    python -m datagen.generate            # from ml/, if data/processed/synthetic/ is missing
    python scripts/seed.py --students 100 --internships 300

Everything created here is synthetic and labelled so: users are "Demo Student 001", "Demo Recruiter 01",
emails end in @demo.example (a reserved domain), and companies are the generator's invented names.
Raw skill names in postings are resolved through the same SkillMatcher the API uses, so aliases resolve
and typos are dropped, as they would be for real input. The generator's hidden_* columns are never read.

All demo accounts share one password: DEMO_PASSWORD from the environment, or asked for interactively.
Refuses to run if the database already has internships or accounts other than admins (with --if-empty it exits
successfully instead), so demo accounts never appear beside real users.
Also refuses the real development database (intern_rec) and any database that is not on this machine, because
demo data must not reach the real site; --allow-real-database overrides this. Use a database of its own:
    DATABASE_URL=postgresql+psycopg://…@localhost:5432/intern_rec_demo python scripts/seed.py
The API hides synthetic postings from students unless SHOW_SYNTHETIC_POSTINGS=1 is set for the server.
"""

from __future__ import annotations

import argparse
import csv
import getpass
import json
import os
import sys
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

import app.ingest.cli  # noqa: F401  (first: plain messages for configuration mistakes)
from app.core.config import REPO_ROOT, get_settings
from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models import (Application, ApplicationStatusHistory, Branch, Category, City, Company, Degree, Interaction,
                        Internship, InternshipEligibleYear, InternshipSkill, RecruiterProfile, SavedInternship,
                        StudentProfile, StudentSkill, User)
from app.services.features import skill_entries
from recsys.skills import SkillMatcher

DATA = REPO_ROOT / "data" / "processed" / "synthetic"
DOMAIN = "demo.example"
LOCAL_HOSTS = ("localhost", "127.0.0.1", "::1")
REAL_DATABASE = "intern_rec"  # the development database (real postings); its backups are intern_rec_backup_*


def date_shift(today: date) -> timedelta:
    """How far to move the synthetic dates so that postings are still open after the generator's reference date."""
    manifest = json.loads((DATA / "manifest.json").read_text(encoding="utf-8"))
    reference = date.fromisoformat(manifest["generator_config"]["reference_date"])
    return max(today - reference, timedelta(0))


def later(day: str, shift: timedelta) -> date:
    """An ISO date from the dataset, moved forward by `shift`."""
    return date.fromisoformat(day) + shift


def ids(field: str) -> list[int]:
    return [int(float(x)) for x in field.split("|") if x.strip()] if field else []


def read(name: str) -> list[dict]:
    with (DATA / f"{name}.csv").open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def refusal(database_url: str) -> str | None:
    """Why demo data must not go into this database, or None if it may. The URL is never printed (password)."""
    url = make_url(database_url)
    if url.host not in LOCAL_HOSTS or "host" in url.query or "hostaddr" in url.query:
        return "the database is not on this machine"
    if "dbname" in url.query or "service" in url.query:  # either would connect to another database than named
        return "the database address names the database in its query part"
    if url.database == REAL_DATABASE or (url.database or "").startswith(f"{REAL_DATABASE}_backup"):
        return f"'{url.database}' holds real data"
    return None


def count(text: str) -> int:
    """A command-line number of records: 0 or more."""
    number = int(text)
    if number < 0:
        raise argparse.ArgumentTypeError("must not be negative")
    return number


def in_use(db: Session) -> str | None:
    """Why this database is not empty enough for demo data, or None if it is."""
    if db.scalar(select(Internship.id).limit(1)) is not None:
        return "the database already has internships"
    if db.scalar(select(User.id).where(User.role != "admin").limit(1)) is not None:
        return "the database already has student or recruiter accounts"
    return None


def main() -> int:
    parser = argparse.ArgumentParser(description="Load synthetic demo data")
    parser.add_argument("--students", type=count, default=100)
    parser.add_argument("--internships", type=count, default=300)
    parser.add_argument("--if-empty", action="store_true",
                        help="exit successfully, changing nothing, if the database is already in use (container start-up)")
    parser.add_argument("--allow-real-database", action="store_true",
                        help="load the demo data even into the development database or one on another machine")
    args = parser.parse_args()
    reason = None if args.allow_real_database else refusal(get_settings().database_url)
    if reason:
        print(f"refused: {reason}; synthetic data was not loaded. Use a database of its own, for example "
              "intern_rec_demo, and start the server with SHOW_SYNTHETIC_POSTINGS=1 (see --allow-real-database)",
              file=sys.stderr)
        return 0 if args.if_empty else 1  # 0: a container start-up must go on without the demo data
    if args.if_empty:
        with SessionLocal() as db:
            if why := in_use(db):
                print(f"{why}; not seeding")
                return 0
    if not (DATA / "manifest.json").exists():
        print(f"error: {DATA} not found; run `python -m datagen.generate` in ml/ first", file=sys.stderr)
        return 1
    password = os.environ.get("DEMO_PASSWORD") or getpass.getpass("Password for all demo accounts: ")
    if len(password) < 8:
        print("error: the password must have at least 8 characters", file=sys.stderr)
        return 1
    if password.startswith("change-me"):
        print("error: the password is still the placeholder from .env.example", file=sys.stderr)
        return 1
    pw_hash = hash_password(password)  # one hash, shared: hashing hundreds of times would take minutes

    with SessionLocal() as db:
        if why := in_use(db):
            print(f"error: {why}; seed only an empty database", file=sys.stderr)
            return 1
        matcher = SkillMatcher(skill_entries(db))
        valid = {m: set(db.scalars(select(m.id))) for m in (Degree, Branch, Category, City)}
        now = datetime.now(timezone.utc)
        shift = date_shift(now.date())

        internships = read("internships")[: args.internships]
        used_companies = {int(r["company_id"]) for r in internships}
        recruiter_of: dict[int, int] = {}
        for c in read("companies"):
            cid = int(c["company_id"])
            if cid not in used_companies:
                continue
            company = Company(name=c["name"], description="Synthetic demo company.")
            user = User(email=f"recruiter{cid:02d}@{DOMAIN}", password_hash=pw_hash, role="recruiter",
                        full_name=f"Demo Recruiter {cid:02d}")
            user.recruiter_profile = RecruiterProfile(company=company, job_title="Talent Acquisition",
                                                      approval_status="approved", reviewed_at=now)
            db.add(user)
            db.flush()
            recruiter_of[cid] = user.id

        posting_id: dict[int, int] = {}
        dropped = 0
        for r in internships:
            required = {matcher.resolve(s) for s in r["raw_required_skills"].split("|")} - {None}
            preferred = {matcher.resolve(s) for s in r["raw_preferred_skills"].split("|") if s} - {None} - required
            if not required:  # every posting needs a required skill; typos can leave none
                dropped += 1
                continue
            city = int(float(r["city_id"])) if r["city_id"] else None
            i = Internship(
                posted_by_id=recruiter_of[int(r["company_id"])], title=r["title"], description=r["description"],
                category_id=int(r["category_id"]), work_mode=r["work_mode"], city_id=city,
                stipend_monthly=int(r["stipend_monthly"]), duration_months=int(r["duration_months"]),
                openings=int(r["openings"]), start_date=later(r["start_date"], shift), deadline=later(r["deadline"], shift),
                min_cgpa=Decimal(r["min_cgpa"]) if r["min_cgpa"] else None, status="open", approved_at=now,
                source="synthetic")
            i.skills = ([InternshipSkill(skill_id=s, importance="required") for s in sorted(required)]
                        + [InternshipSkill(skill_id=s, importance="preferred") for s in sorted(preferred)])
            i.eligible_degrees = [db.get(Degree, d) for d in ids(r["eligible_degree_ids"]) if d in valid[Degree]]
            i.eligible_branches = [db.get(Branch, b) for b in ids(r["eligible_branch_ids"]) if b in valid[Branch]]
            i.eligible_year_rows = [InternshipEligibleYear(year=y) for y in ids(r["eligible_years"])]
            db.add(i)
            db.flush()
            posting_id[int(r["internship_id"])] = i.id

        student_id: dict[int, int] = {}
        for r in read("students")[: args.students]:
            n = int(r["student_id"])
            user = User(email=f"student{n:03d}@{DOMAIN}", password_hash=pw_hash, role="student",
                        full_name=f"Demo Student {n:03d}")
            p = StudentProfile(
                institution="Demo Institute of Technology", degree_id=int(r["degree_id"]),
                branch_id=int(r["branch_id"]), year_of_study=int(r["year_of_study"]), cgpa=Decimal(r["cgpa"]),
                work_mode=r["work_mode"],
                min_stipend=int(float(r["min_stipend"])) if r["min_stipend"] else None,
                preferred_duration_months=int(float(r["preferred_duration_months"]))
                if r["preferred_duration_months"] else None)
            p.skills = [StudentSkill(skill_id=s, source="manual") for s in ids(r["skill_ids"])]
            p.interests = [db.get(Category, c) for c in ids(r["interest_category_ids"])]
            p.preferred_cities = [db.get(City, c) for c in ids(r["preferred_city_ids"])]
            user.student_profile = p
            db.add(user)
            db.flush()
            student_id[n] = user.id

        # Interactions, plus the state they imply: a save → saved_internships, an apply → an application.
        counts: dict[str, int] = defaultdict(int)
        applied, saved = set(), set()
        for r in read("interactions"):
            sid, iid = student_id.get(int(r["student_id"])), posting_id.get(int(r["internship_id"]))
            if sid is None or iid is None:
                continue
            when = datetime.fromisoformat(r["timestamp"]).replace(tzinfo=timezone.utc) + shift
            # "direct": these events were simulated, not served by this system, so they must not count
            # as recommendation conversions in the admin analytics
            db.add(Interaction(student_id=sid, internship_id=iid, type=r["type"], source="direct",
                               created_at=when))
            counts[r["type"]] += 1
            if r["type"] == "save" and (sid, iid) not in saved:
                saved.add((sid, iid))
                db.add(SavedInternship(student_id=sid, internship_id=iid, saved_at=when))
            if r["type"] == "apply" and (sid, iid) not in applied:
                applied.add((sid, iid))
                app = Application(student_id=sid, internship_id=iid, status="applied", applied_at=when)
                app.history = [ApplicationStatusHistory(from_status=None, to_status="applied", changed_by=sid,
                                                        changed_at=when)]
                db.add(app)
        db.commit()

    print(f"seeded (synthetic): {len(recruiter_of)} recruiters/companies, {len(posting_id)} internships "
          f"({dropped} dropped: no resolvable required skill), {len(student_id)} students, "
          f"interactions {dict(counts)}, {len(applied)} applications, {len(saved)} saved")
    print(f"log in as student001@{DOMAIN} or recruiter01@{DOMAIN} with the demo password")
    if not get_settings().show_synthetic_postings:
        print("students see these postings only if the server runs with SHOW_SYNTHETIC_POSTINGS=1")
    return 0


if __name__ == "__main__":
    sys.exit(main())
