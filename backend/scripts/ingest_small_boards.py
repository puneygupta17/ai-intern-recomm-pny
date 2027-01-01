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

import app.ingest.cli  # noqa: F401  (first: plain messages for configuration mistakes)
from app.core.config import get_settings
from app.db.session import SessionLocal
from app.ingest.small_boards import PARSERS, fetch_jobs
from app.services.features import skill_entries
from app.services.ingest_service import guarded, import_postings, parse_all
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
        if any(s == parts[0] and t != parts[1] and t.lower() == parts[1].lower() for s, t, _ in boards):
            raise ValueError(f'two boards differ only in upper and lower case: "{parts[1]}"')
        boards.append((parts[0], parts[1], parts[2]))
    return boards


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--boards-file", type=Path, required=True)
    parser.add_argument("--dry-run", action="store_true", help="roll back at the end, so nothing is saved")
    parser.add_argument("--force", action="store_true", help="allow an import that closes most open postings")
    args = parser.parse_args()
    try:
        boards = parse_boards(args.boards_file.read_text(encoding="utf-8").splitlines())
    except ValueError as exc:
        parser.error(str(exc))
    settings = get_settings()
    today = datetime.now(ZoneInfo(settings.app_timezone)).date()
    blocked: set[str] = set()  # sources that answered "too many requests": not called again in this run
    with httpx.Client(headers={"User-Agent": "internship-recommender-import"}) as client, SessionLocal() as db:
        matcher = SkillMatcher(skill_entries(db))

        def import_source(source: str) -> int:
            """Each board on its own, so that a broken one does not stop the others. Returns how many failed."""
            failures = 0
            for _, token, name in (b for b in boards if b[0] == source):
                if source in blocked:
                    print(f"{source} {token}: skipped, the source is limiting requests; try again later",
                          file=sys.stderr)
                    failures += 1
                    continue
                time.sleep(DELAY_SECONDS[source])
                try:
                    postings, unreadable = parse_all(fetch_jobs(source, token, client), PARSERS[source])
                    report, refused = guarded(db, source, today, args.force, lambda: import_postings(
                        db, source, token, name, postings, matcher, today, settings.ingest_ttl_days,
                        close_missing=not unreadable), token=token)
                except Exception as exc:
                    print(f"{source} {token}: could not fetch the board or import it ({exc})", file=sys.stderr)
                    failures += 1
                    if isinstance(exc, httpx.HTTPStatusError) and exc.response.status_code == 429:
                        blocked.add(source)
                    continue
                if unreadable:
                    print(f"{source} {token}: {unreadable} jobs could not be read, so no posting was closed",
                          file=sys.stderr)
                    failures += 1
                if refused:
                    print(f"{source} {token}: {refused}", file=sys.stderr)
                    failures += 1
                else:
                    print(source, report.line())
            return failures

        failures = 0
        for source in dict.fromkeys(b[0] for b in boards):
            failed, refused = guarded(db, source, today, args.force, lambda: import_source(source))
            failures += failed
            if refused:
                print(f"{source}: {refused}", file=sys.stderr)
                failures += 1
        if args.dry_run:
            db.rollback()
            print("dry run: nothing saved")
        else:
            db.commit()
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
