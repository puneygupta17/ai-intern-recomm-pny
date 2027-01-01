"""Import internships open to India from the public Himalayas API (real postings, not synthetic).

    python scripts/ingest_himalayas.py --dry-run     # fetch and report, change nothing
    python scripts/ingest_himalayas.py

Run it again (by hand or from cron, at most daily) to refresh: postings that left Himalayas are closed. If the fetch
fails or is incomplete, nothing is changed. The apply link is Himalayas' own, as its terms require.
"""

from __future__ import annotations

import argparse
import sys
from collections import Counter
from datetime import datetime
from zoneinfo import ZoneInfo

import httpx

import app.ingest.cli  # noqa: F401  (first: plain messages for configuration mistakes)
from app.core.config import get_settings
from app.db.session import SessionLocal
from app.ingest.greenhouse import Posting
from app.ingest.himalayas import IncompleteFetch, company_of, fetch_all, parse_job, skip_reason
from app.services.features import skill_entries
from app.services.ingest_service import close_absent_accounts, guarded, import_postings
from recsys.skills import SkillMatcher

SOURCE = "himalayas"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dry-run", action="store_true", help="roll back at the end, so nothing is saved")
    parser.add_argument("--force", action="store_true", help="allow an import that closes most open postings")
    args = parser.parse_args()
    settings = get_settings()
    now = datetime.now(ZoneInfo(settings.app_timezone))
    try:
        with httpx.Client(headers={"User-Agent": "internship-recommender-import"}) as client:
            jobs = fetch_all(client)
    except (httpx.HTTPError, IncompleteFetch, ValueError, TypeError) as exc:  # the last two: an answer of another shape
        print(f"himalayas: nothing imported ({exc})", file=sys.stderr)
        return 1

    skipped: Counter[str] = Counter()
    companies: dict[str, tuple[str, list[Posting]]] = {}
    unreadable = 0
    for job in jobs:
        try:
            posting = parse_job(job)
            if posting is None:
                reason = skip_reason(job, now) or "expired"  # it can expire between the two clock readings
                skipped[reason] += 1
                print(f"skipped ({reason}): {company_of(job)[0]} | {job.get('title')}")
                continue
            slug, name = company_of(job)
        except Exception as exc:  # one bad record must not stop the others
            unreadable += 1
            print(f"himalayas: could not read a job ({exc})", file=sys.stderr)
            continue
        companies.setdefault(slug, (name, []))[1].append(posting)
    if unreadable:
        print(f"himalayas: {unreadable} jobs could not be read, so no posting is closed", file=sys.stderr)

    totals: Counter[str] = Counter()
    with SessionLocal() as db:
        matcher = SkillMatcher(skill_entries(db))

        def import_all() -> int:
            """Each company on its own, then the companies that left the list. Returns how many failed."""
            failures = 0
            for slug, (name, postings) in companies.items():
                try:
                    report, _ = guarded(db, SOURCE, now.date(), True, lambda: import_postings(
                        db, SOURCE, slug, name, postings, matcher, now.date(), settings.ingest_ttl_days,
                        close_missing=not unreadable), token=slug)
                except Exception as exc:
                    print(f"{slug}: could not import the company ({exc})", file=sys.stderr)
                    failures += 1
                    continue
                print(report.line())
                totals.update(created=report.created, updated=report.updated, closed=report.closed)
                skipped.update(report.skipped)
            if not unreadable:
                totals["closed"] += close_absent_accounts(db, SOURCE, set(companies))
            return failures

        # One list for the whole source, so the share of closed postings is judged over all of it.
        failures, refused = guarded(db, SOURCE, now.date(), args.force, import_all)
        if refused:
            print(f"{SOURCE}: {refused}", file=sys.stderr)
        else:
            print(f"total: {len(jobs)} jobs fetched, {len(companies)} companies with internships, "
                  f"{totals['created']} new, {totals['updated']} updated, {totals['closed']} closed")
        print("skipped: " + (", ".join(f"{n} {reason}" for reason, n in sorted(skipped.items())) or "none"))
        if args.dry_run:
            db.rollback()
            print("dry run: nothing saved")
        else:
            db.commit()
    return 1 if failures or refused or unreadable else 0


if __name__ == "__main__":
    sys.exit(main())
