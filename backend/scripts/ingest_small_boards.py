"""Import internships from public Ashby, Workable and Recruitee job boards (real postings, not synthetic).

    python scripts/ingest_small_boards.py --boards-file small_boards.txt [--dry-run]

Each line of the file is "source | token | Company name" (# starts a comment). Only internships available in India
are kept. Postings that left a board are closed; a board that could not be fetched is left as it is.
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
from app.ingest.small_boards import PARSERS, fetch_jobs
from app.services.features import skill_entries
from app.services.ingest_service import import_postings
from recsys.skills import SkillMatcher

DELAY_SECONDS = {"ashby": 1, "workable": 10, "recruitee": 1}  # Workable blocks quick callers


def parse_boards(lines: list[str]) -> list[tuple[str, str, str]]:
    """(source, token, company name) per line. ValueError if a line is incomplete or names another source."""
    boards = []
    for line in lines:
        text = line.split("#", 1)[0].strip()
        if not text:
            continue
        parts = [p.strip() for p in text.split("|")]
        if len(parts) != 3 or not all(parts) or parts[0] not in PARSERS:
            raise ValueError(f'expected "source | token | Company name", got "{text}"')
        boards.append((parts[0], parts[1], parts[2]))
    return boards


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--boards-file", type=Path, required=True)
    parser.add_argument("--dry-run", action="store_true", help="roll back at the end, so nothing is saved")
    args = parser.parse_args()
    boards = parse_boards(args.boards_file.read_text(encoding="utf-8").splitlines())
    settings = get_settings()
    today = datetime.now(ZoneInfo(settings.app_timezone)).date()
    failures = 0
    blocked: set[str] = set()  # sources that answered "too many requests": not called again in this run
    with httpx.Client(headers={"User-Agent": "internship-recommender-import"}) as client, SessionLocal() as db:
        matcher = SkillMatcher(skill_entries(db))
        for source, token, name in boards:
            if source in blocked:
                print(f"{source} {token}: skipped, the source is limiting requests; try again later", file=sys.stderr)
                failures += 1
                continue
            time.sleep(DELAY_SECONDS[source])
            try:
                jobs = fetch_jobs(source, token, client)
            except (httpx.HTTPError, ValueError) as exc:
                print(f"{source} {token}: could not fetch the board ({exc})", file=sys.stderr)
                failures += 1
                if isinstance(exc, httpx.HTTPStatusError) and exc.response.status_code == 429:
                    blocked.add(source)
                continue
            postings = [p for job in jobs if (p := PARSERS[source](job)) is not None]
            print(source, import_postings(db, source, token, name, postings, matcher, today,
                                          settings.ingest_ttl_days).line())
        if args.dry_run:
            db.rollback()
            print("dry run: nothing saved")
        else:
            db.commit()
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
