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

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.ingest.greenhouse import Posting
from app.ingest.himalayas import IncompleteFetch, company_of, fetch_all, parse_job, skip_reason
from app.services.features import skill_entries
from app.services.ingest_service import close_absent_accounts, import_postings
from recsys.skills import SkillMatcher

SOURCE = "himalayas"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dry-run", action="store_true", help="roll back at the end, so nothing is saved")
    args = parser.parse_args()
    settings = get_settings()
    now = datetime.now(ZoneInfo(settings.app_timezone))
    try:
        with httpx.Client(headers={"User-Agent": "internship-recommender-import"}) as client:
            jobs = fetch_all(client)
    except (httpx.HTTPError, IncompleteFetch, ValueError) as exc:  # ValueError: the answer was not JSON
        print(f"himalayas: nothing imported ({exc})", file=sys.stderr)
        return 1

    skipped: Counter[str] = Counter()
    companies: dict[str, tuple[str, list[Posting]]] = {}
    for job in jobs:
        posting = parse_job(job)
        if posting is None:
            reason = skip_reason(job, now) or "expired"  # it can expire between the two clock readings
            skipped[reason] += 1
            print(f"skipped ({reason}): {company_of(job)[0]} | {job.get('title')}")
            continue
        slug, name = company_of(job)
        companies.setdefault(slug, (name, []))[1].append(posting)

    totals: Counter[str] = Counter()
    with SessionLocal() as db:
        matcher = SkillMatcher(skill_entries(db))
        for slug, (name, postings) in companies.items():
            report = import_postings(db, SOURCE, slug, name, postings, matcher, now.date(), settings.ingest_ttl_days)
            print(report.line())
            totals.update(created=report.created, updated=report.updated, closed=report.closed)
            skipped.update(report.skipped)
        totals["closed"] += close_absent_accounts(db, SOURCE, set(companies))
        print(f"total: {len(jobs)} jobs fetched, {len(companies)} companies with internships, {totals['created']} new, "
              f"{totals['updated']} updated, {totals['closed']} closed")
        print("skipped: " + (", ".join(f"{n} {reason}" for reason, n in sorted(skipped.items())) or "none"))
        if args.dry_run:
            db.rollback()
            print("dry run: nothing saved")
        else:
            db.commit()
    return 0


if __name__ == "__main__":
    sys.exit(main())
