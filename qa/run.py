"""Start the QA dashboard, or run suites without it.

    python qa/run.py                       # dashboard at http://127.0.0.1:8090
    python qa/run.py --port 8091 --no-open
    python qa/run.py --all                 # no server: run every suite, print a table
    python qa/run.py --suites ml,smoke     # the same for some suites; exit 0 only if all passed
"""

from __future__ import annotations

import argparse
import os
import signal
import subprocess
import sys
import threading
import time
import webbrowser

import env as qa_env
import uvicorn
from lib import testcases
from lib.runner import Runner, suites
from server.app import create_app

OWNER = "QA_DASHBOARD_PID"  # environment variable that the QA site inherits from the process that started it


def started_site() -> bool:
    """Whether the running QA site was started by this process, and not by hand or by another dashboard."""
    if not qa_env.PID.exists():
        return False
    pid = qa_env.PID.read_text().strip()
    shown = subprocess.run(["ps", "eww", "-o", "command=", "-p", pid], capture_output=True, text=True).stdout
    return f"{OWNER}={os.getpid()}" in shown.split()


def run_headless(runner: Runner, ids: list[str]) -> bool:
    """Run the suites, print a table of the results and say whether every suite passed."""
    before = runner.results()
    runner.start(ids)
    while runner.state()["active"]:
        time.sleep(0.5)
    after = runner.results()
    print(f"\n{'suite':<14}{'status':<11}{'passed':>7}{'failed':>7}{'skipped':>8}{'seconds':>9}")
    all_passed = True
    for suite_id in ids:
        result = after.get(suite_id)
        if result is None or result == before.get(suite_id):  # an old file is not a result of this run
            print(f"{suite_id:<14}no result")
            all_passed = False
            continue
        counts = result["counts"]
        print(f"{suite_id:<14}{result['status']:<11}{counts['passed']:>7}{counts['failed']:>7}"
              f"{counts['skipped']:>8}{result['duration_s']:>9.1f}")
        if result.get("error"):
            print(f"  {result['error']}")
        all_passed = all_passed and result["status"] == "passed"
    return all_passed


def serve(runner: Runner, suite_list: list[dict], port: int, open_browser: bool) -> None:
    """Serve the dashboard on this machine only, until Ctrl-C."""
    app = create_app(runner, suite_list, testcases.with_results, port)
    url = f"http://127.0.0.1:{port}"
    print(f"QA dashboard: {url}  (Ctrl-C to stop)", flush=True)
    opener = threading.Timer(1, webbrowser.open, [url])
    if open_browser:
        opener.start()
    try:
        uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning", timeout_graceful_shutdown=3)
    finally:
        opener.cancel()


def main() -> int:
    parser = argparse.ArgumentParser(description="QA dashboard: run the test suites and see the results.")
    parser.add_argument("--port", type=int, default=8090)
    parser.add_argument("--no-open", action="store_true", help="do not open the browser")
    headless = parser.add_mutually_exclusive_group()
    headless.add_argument("--all", action="store_true", help="run every suite without the dashboard")
    headless.add_argument("--suites", help="run these suites (comma-separated ids) without the dashboard")
    args = parser.parse_args()

    suite_list = suites()
    known = [suite["id"] for suite in suite_list]
    chosen = known if args.all else None
    if args.suites is not None:
        chosen = list(dict.fromkeys(part.strip() for part in args.suites.split(",") if part.strip()))
        unknown = [suite_id for suite_id in chosen if suite_id not in known]
        if unknown or not chosen:
            parser.error(f"unknown suite: {', '.join(unknown) or '(none given)'}; known: {', '.join(known)}")

    # Treat a "kill" like Ctrl-C, so that the clean-up below always runs.
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    os.environ[OWNER] = str(os.getpid())
    runner = Runner()
    try:
        if chosen is not None:
            return 0 if run_headless(runner, chosen) else 1
        serve(runner, suite_list, args.port, not args.no_open)
        return 0
    except KeyboardInterrupt:
        return 130 if chosen is not None else 0
    finally:
        signal.signal(signal.SIGINT, signal.SIG_IGN)  # a second Ctrl-C must not leave test processes behind
        runner.shutdown()
        if started_site():
            qa_env.stop()


if __name__ == "__main__":
    sys.exit(main())
