"""Permanently delete imported postings that are not available in India (the site serves India only).

    python scripts/remove_non_india.py --dry-run    # report, change nothing
    python scripts/remove_non_india.py              # names the database, reports, and asks before deleting
    python scripts/remove_non_india.py --yes        # deletes without asking

Covers every import source, with the importer's own rule (app/ingest/india.py) on the stored location. A posting with
applications is never deleted: it is closed and listed. One an admin unpublished is closed and kept, because deleting
it would let a later import publish it again. Import accounts left without postings are deleted next, then import companies
left without recruiters. Postings by recruiters, real accounts and their companies are not touched. Everything
runs in one transaction, and a second run finds nothing more to delete.
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass, field

from sqlalchemy import delete, exists, func, or_, select
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

import app.ingest.cli  # noqa: F401  (first: plain messages for configuration mistakes)
from app.core.config import get_settings
from app.db.session import SessionLocal
from app.ingest.india import is_available_in_india
from app.ingest.sources import IMPORT_COMPANY_DESCRIPTIONS, IMPORT_SOURCES, import_email
from app.models import Application, Company, Internship, RecruiterProfile, SavedInternship, User


@dataclass
class RemovalReport:
    checked: int = 0
    kept: int = 0  # imported postings that are available in India
    deleted: int = 0
    saved_entries: int = 0  # students' bookmarks of the deleted postings, which go with them
    with_applications: list[int] = field(default_factory=list)  # not deleted; closed instead
    accounts: int = 0
    companies: int = 0
    taken_down: int = 0  # unpublished by an admin: closed and kept

    def lines(self) -> list[str]:
        out = [f"imported postings checked: {self.checked}",
               f"available in India, kept: {self.kept}",
               f"not in India, deleted: {self.deleted} (with {self.saved_entries} saved entries of students)",
               f"not in India but with applications, closed instead: {len(self.with_applications)}",
               f"import accounts deleted: {self.accounts}",
               f"import companies deleted: {self.companies}",
               f"not in India but unpublished by an admin, kept: {self.taken_down}"]
        return out + [f"  has applications: internship {i}" for i in self.with_applications]


def remove_non_india(db: Session) -> RemovalReport:
    """Delete the postings, then the accounts and companies left empty. Does not commit."""
    report = RemovalReport()
    applied = set(db.scalars(select(Application.internship_id).distinct()))
    to_delete: list[int] = []
    for i in db.scalars(select(Internship).where(Internship.source.in_(IMPORT_SOURCES)).order_by(Internship.id)):
        report.checked += 1
        if is_available_in_india(i.location_text or ""):
            report.kept += 1
        elif i.rejection_reason is not None:
            i.status = "closed"
            report.taken_down += 1
        elif i.id in applied:
            i.status = "closed"
            report.with_applications.append(i.id)
        else:
            to_delete.append(i.id)
    db.flush()

    if to_delete:
        report.saved_entries = db.scalar(
            select(func.count()).select_from(SavedInternship).where(SavedInternship.internship_id.in_(to_delete)))
        # Skills, embeddings, saved entries and log items go with the posting (ON DELETE CASCADE).
        report.deleted = db.execute(delete(Internship).where(Internship.id.in_(to_delete)),
                                    execution_options={"synchronize_session": False}).rowcount

    # The importer's own accounts only: its e-mail pattern (.invalid cannot be registered) and never active.
    report.accounts = db.execute(
        delete(User).where(or_(*(User.email.like(import_email(s, "%")) for s in IMPORT_SOURCES)), User.role == "recruiter",
                           User.is_active.is_(False), ~exists().where(Internship.posted_by_id == User.id)),
        execution_options={"synchronize_session": False}).rowcount
    # A company that a real recruiter also belongs to still has a profile, so it stays.
    report.companies = db.execute(
        delete(Company).where(Company.description.in_(IMPORT_COMPANY_DESCRIPTIONS.values()),
                              ~exists().where(RecruiterProfile.company_id == Company.id)),
        execution_options={"synchronize_session": False}).rowcount
    db.expire_all()
    return report


def _confirmed() -> bool:
    """True only if the person types "yes"; no terminal counts as no."""
    try:
        return input("Delete these for good? Type yes: ").strip().lower() == "yes"
    except (EOFError, KeyboardInterrupt):
        return False


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dry-run", action="store_true", help="roll back at the end, so nothing is deleted")
    parser.add_argument("--yes", action="store_true", help="delete without asking")
    args = parser.parse_args()
    url = make_url(get_settings().database_url)  # never printed whole: it holds the password
    print(f"database: {url.database} on {url.host or 'this machine'}")
    with SessionLocal() as db:
        report = remove_non_india(db)
        print("\n".join(report.lines()))
        if args.dry_run:
            db.rollback()
            print("dry run: nothing deleted")
        elif not args.yes and not _confirmed():
            db.rollback()
            print("not confirmed: nothing deleted")
            return 1
        else:
            db.commit()
    return 0


if __name__ == "__main__":
    sys.exit(main())
