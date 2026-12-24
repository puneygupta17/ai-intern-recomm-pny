"""Import internships from public Lever job sites (real postings, not synthetic).

    python scripts/ingest_lever.py --sites-file lever_sites.txt                # the maintained list
    python scripts/ingest_lever.py --site "paytm | Paytm" --dry-run            # fetch and report, change nothing

A site is the last part of a company's jobs.lever.co/<site> address. Lever does not give the company's name, so it is
written after a "|". Only internships available in India are kept. Run it again (by hand or from cron) to refresh:
postings that left the site are closed, but a site that could not be fetched is left as it is.
"""

from __future__ import annotations

import argparse
import sys
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import httpx

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.ingest.lever import fetch_site, parse_posting
from app.services.features import skill_entries
from app.services.ingest_service import import_postings
from recsys.skills import SkillMatcher

SOURCE = "lever"
CRAWL_DELAY_SECONDS = 1  # asked for by api.lever.co/robots.txt


def parse_sites(lines: list[str]) -> dict[str, str]:
    """site -> company name, from "site | Company name" lines (# starts a comment). ValueError if a part is missing."""
    sites: dict[str, str] = {}
    for line in lines:
        text = line.split("#", 1)[0].strip()
        if not text:
            continue
        site, _, name = (part.strip() for part in text.partition("|"))
        if not site or not name:
            raise ValueError(f'expected "site | Company name", got "{text}"')
        sites[site] = name
    return sites


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--site", action="append", default=[], help='"site | Company name"; repeatable')
    parser.add_argument("--sites-file", type=Path, help='a text file with one "site | Company name" per line')
    parser.add_argument("--dry-run", action="store_true", help="roll back at the end, so nothing is saved")
    args = parser.parse_args()
    lines = list(args.site)
    if args.sites_file:
        lines += args.sites_file.read_text(encoding="utf-8").splitlines()
    try:
        sites = parse_sites(lines)
    except ValueError as exc:
        parser.error(str(exc))
    if not sites:
        parser.error("give at least one --site or a --sites-file")
    settings = get_settings()
    today = datetime.now(ZoneInfo(settings.app_timezone)).date()
    failures = 0
    with httpx.Client(headers={"User-Agent": "internship-recommender-import"}) as client, SessionLocal() as db:
        matcher = SkillMatcher(skill_entries(db))
        for number, (site, name) in enumerate(sites.items()):
            if number:
                time.sleep(CRAWL_DELAY_SECONDS)
            try:
                jobs = fetch_site(site, client)
            except (httpx.HTTPError, ValueError) as exc:  # skipped, so its stored postings stay open
                print(f"{site}: could not fetch the site ({exc})", file=sys.stderr)
                failures += 1
                continue
            postings = [p for job in jobs if (p := parse_posting(job)) is not None]
            # Called even with no postings, so that the ones imported earlier are closed.
            report = import_postings(db, SOURCE, site, name, postings, matcher, today, settings.ingest_ttl_days)
            print(report.line())
        if args.dry_run:
            db.rollback()
            print("dry run: nothing saved")
        else:
            db.commit()
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
