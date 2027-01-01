"""Import internships from public Greenhouse job boards (real postings, not synthetic).

    python scripts/ingest_greenhouse.py --board stripe --board airbnb
    python scripts/ingest_greenhouse.py --boards-file greenhouse_boards.txt   # the maintained list
    python scripts/ingest_greenhouse.py --board stripe --dry-run     # fetch and report, change nothing

A board token is the last part of a company's boards.greenhouse.io/<token> address. Only postings whose
title contains "intern" and that are available in India are kept. Run it again (by hand or from cron) to refresh: postings that left the
board are closed. Imported postings link to the company's own site to apply.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo

import httpx

import app.ingest.cli  # noqa: F401  (first: plain messages for configuration mistakes)
from app.core.config import get_settings
from app.db.session import SessionLocal
from app.ingest.greenhouse import fetch_board, parse_job
from app.services.features import skill_entries
from app.services.ingest_service import guarded, import_postings, parse_all
from recsys.skills import SkillMatcher

SOURCE = "greenhouse"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--board", action="append", default=[], help="a Greenhouse board token; repeatable")
    parser.add_argument("--boards-file", type=Path, help="a text file with one board token per line (# starts a comment)")
    parser.add_argument("--dry-run", action="store_true", help="roll back at the end, so nothing is saved")
    parser.add_argument("--force", action="store_true", help="allow an import that closes most open postings")
    args = parser.parse_args()
    boards = list(args.board)
    if args.boards_file:
        for line in args.boards_file.read_text(encoding="utf-8").splitlines():
            token = line.split("#", 1)[0].strip()
            if token:
                boards.append(token)
    boards = list(dict.fromkeys(boards))  # no repeats, order kept
    if not boards:
        parser.error("give at least one --board or a --boards-file")
    settings = get_settings()
    today = datetime.now(ZoneInfo(settings.app_timezone)).date()
    with httpx.Client(headers={"User-Agent": "internship-recommender-import"}) as client, SessionLocal() as db:
        matcher = SkillMatcher(skill_entries(db))

        def import_all() -> int:
            """Each board on its own, so that a broken one does not stop the others. Returns how many failed."""
            failures = 0
            for token in boards:
                try:
                    name, jobs = fetch_board(token, client)
                    postings, unreadable = parse_all(jobs, parse_job)
                    report, refused = guarded(db, SOURCE, today, args.force, lambda: import_postings(
                        db, SOURCE, token, name, postings, matcher, today, settings.ingest_ttl_days,
                        close_missing=not unreadable), token=token)
                except Exception as exc:
                    print(f"{token}: could not fetch the board or import it ({exc})", file=sys.stderr)
                    failures += 1
                    continue
                if unreadable:
                    print(f"{token}: {unreadable} jobs could not be read, so no posting was closed", file=sys.stderr)
                    failures += 1
                if refused:
                    print(f"{token}: {refused}", file=sys.stderr)
                    failures += 1
                else:
                    print(report.line())
            return failures

        failures, refused = guarded(db, SOURCE, today, args.force, import_all)  # all boards together, too
        if refused:
            print(f"{SOURCE}: {refused}", file=sys.stderr)
            failures += 1
        if args.dry_run:
            db.rollback()
            print("dry run: nothing saved")
        else:
            db.commit()
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
