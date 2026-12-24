"""Runs the test suites of suites.json and keeps their results, logs and history in reports/qa/.

At most MAX_PARALLEL suites run at once, each in its own thread and its own process group. Suites with the
same "lock" (they share a database) never overlap. A suite only counts as "passed" when it wrote a fresh
report, at least one test passed, none failed, and the test tool exited with code 0.
"""

from __future__ import annotations

import codecs
import json
import os
import signal
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

QA = Path(__file__).resolve().parents[1]
REPO = QA.parent
OUT = REPO / "reports" / "qa"
MAX_PARALLEL = 3           # browsers and the ML model are heavy: 3 suites suit a 10-core, 16 GB Mac
SUITE_TIMEOUT_S = 600.0
SITE_TIMEOUT_S = 600.0     # the first start also creates and seeds the QA database
KILL_AFTER_S = 5.0
LOG_CHUNK = 512 * 1024     # most bytes that one log() call reads


def suites() -> list[dict]:
    """The suite list of suites.json."""
    return json.loads((QA / "suites.json").read_text(encoding="utf-8"))


def judge(exit_code: int, counts: dict) -> tuple[str, str | None]:
    """(status, error) of a suite that ran to its end and wrote a report."""
    if counts["failed"]:
        return "failed", None
    if exit_code != 0:
        return "error", f"The test tool exited with code {exit_code} although no test failed; see the log."
    if counts["total"] == 0:
        return "error", "The suite ran no tests."
    if counts["passed"] == 0:
        return "error", "Every test was skipped, so nothing was checked."
    return "passed", None


class Runner:
    """Queues and runs suites. Thread-safe. The arguments exist so that the self-tests can use fake suites."""

    def __init__(self, suite_list: list[dict] | None = None, repo: Path = REPO, out: Path = OUT,
                 site_command: list[str] | None = None, timeout_s: float = SUITE_TIMEOUT_S) -> None:
        self._suites = {s["id"]: s for s in (suites() if suite_list is None else suite_list)}
        self._repo, self._out, self._timeout_s = repo, out, timeout_s
        self._site_command = site_command or [sys.executable, "qa/env.py", "start"]
        self._lock = threading.Lock()          # guards the five fields below
        self._queue: list[str] = []
        self._running: dict[str, dict] = {}    # id → {"started_at", "cancel": Event, "thread"}
        self._closed = False
        self._site_ready = False
        self._site_lock = threading.Lock()     # only one thread starts the QA site
        self._history_lock = threading.Lock()
        for name in ("raw", "logs", "results"):
            (out / name).mkdir(parents=True, exist_ok=True)

    # --- public interface (qa/CONTRACT.md) ---

    def start(self, ids: list[str]) -> list[str]:
        """Queue the suites that are not already queued or running, and return their ids."""
        self._check_known(ids)
        with self._lock:
            if self._closed:
                raise RuntimeError("the runner is shut down")
            added = []
            for suite_id in ids:
                if suite_id not in self._queue and suite_id not in self._running:
                    self._queue.append(suite_id)
                    added.append(suite_id)
            self._schedule()
        return added

    def cancel(self, ids: list[str] | None = None) -> None:
        """Drop queued suites and stop running ones (None = all)."""
        self._check_known(ids or [])
        with self._lock:
            chosen = set(self._suites if ids is None else ids)
            self._queue = [i for i in self._queue if i not in chosen]
            for suite_id, run in self._running.items():
                if suite_id in chosen:
                    run["cancel"].set()

    def shutdown(self) -> None:
        """Cancel everything, wait until the child processes are gone, and accept no new runs."""
        with self._lock:
            self._closed = True
            threads = [run["thread"] for run in self._running.values()]
        self.cancel()
        for thread in threads:
            thread.join(timeout=KILL_AFTER_S + 5)

    def state(self) -> dict:
        """What is idle, queued and running now."""
        with self._lock:
            items = {}
            for suite_id in self._suites:
                run = self._running.get(suite_id)
                name = "running" if run else "queued" if suite_id in self._queue else "idle"
                items[suite_id] = {"state": name, "started_at": run["started_at"] if run else None}
            return {"active": bool(self._running or self._queue), "suites": items}

    def log(self, suite_id: str, offset: int = 0) -> dict:
        """Log text from byte `offset` on, and the offset for the next call. A new run starts again at 0."""
        self._check_known([suite_id])
        path = self._log_path(suite_id)
        if not path.exists():
            return {"text": "", "offset": 0}
        with path.open("rb") as file:
            if offset < 0 or offset > path.stat().st_size:
                offset = 0
            file.seek(offset)
            data = file.read(LOG_CHUNK)
        decoder = codecs.getincrementaldecoder("utf-8")(errors="replace")
        text = decoder.decode(data)
        half_character = len(decoder.getstate()[0])  # left for the next call
        return {"text": text, "offset": offset + len(data) - half_character}

    def results(self) -> dict[str, dict]:
        """The latest result file of each suite that has one."""
        found = {}
        for suite_id in self._suites:
            try:
                found[suite_id] = json.loads(self._result_path(suite_id).read_text(encoding="utf-8"))
            except (FileNotFoundError, json.JSONDecodeError):
                continue
        return found

    def history(self, limit: int = 200) -> list[dict]:
        """Finished runs, newest first."""
        path = self._out / "history.jsonl"
        if limit <= 0 or not path.exists():
            return []
        with self._history_lock:
            lines = path.read_text(encoding="utf-8").splitlines()
        items = []
        for line in reversed(lines):
            try:
                items.append(json.loads(line))
            except json.JSONDecodeError:  # half a line, left by a crash
                continue
            if len(items) == limit:
                break
        return items

    # --- scheduling ---

    def _check_known(self, ids: list[str]) -> None:
        unknown = [i for i in ids if i not in self._suites]
        if unknown:
            raise ValueError(f"unknown suite: {', '.join(map(str, unknown))}")

    def _schedule(self) -> None:
        """Start every queued suite that may run now. The caller holds self._lock."""
        for suite_id in list(self._queue):
            if len(self._running) >= MAX_PARALLEL:
                return
            busy = {self._suites[i]["lock"] for i in self._running} - {None}
            if self._suites[suite_id]["lock"] in busy:
                continue
            self._queue.remove(suite_id)
            thread = threading.Thread(target=self._run, args=(suite_id,), name=f"suite-{suite_id}", daemon=True)
            self._running[suite_id] = {"started_at": _now(), "cancel": threading.Event(), "thread": thread}
            thread.start()

    def _run(self, suite_id: str) -> None:
        """Thread body: run one suite, save its result, then let the next one start."""
        with self._lock:
            run = self._running[suite_id]
        begun = time.monotonic()
        result = {"suite": suite_id, "status": "error", "started_at": run["started_at"], "duration_s": 0.0,
                  "exit_code": None, "error": None,
                  "counts": {"total": 0, "passed": 0, "failed": 0, "skipped": 0}, "tests": []}
        try:
            try:
                result.update(self._run_suite(self._suites[suite_id], run["cancel"]))
            except Exception as error:  # a broken report must not stop the runner
                result.update(status="error", error=f"The runner failed: {type(error).__name__}: {error}")
            result["duration_s"] = round(time.monotonic() - begun, 2)
            self._save(result)
        finally:
            with self._lock:
                del self._running[suite_id]
                if not self._running and not self._queue:
                    self._site_ready = False  # check the site again before the next batch
                self._schedule()

    # --- running one suite ---

    def _run_suite(self, suite: dict, cancel: threading.Event) -> dict:
        """Run the suite and return the result fields that it decides."""
        report = self._report_path(suite)
        report.unlink(missing_ok=True)  # an old report must never be read as a new result
        with self._log_path(suite["id"]).open("wb") as log:
            if suite["needs_site"]:
                problem = self._ensure_site(log, cancel)
                if problem:
                    return problem
            outcome, code = self._execute(self._command(suite), self._repo / suite["cwd"], log, cancel,
                                          self._timeout_s)
        if outcome == "cancelled":
            return {"status": "cancelled", "exit_code": code}
        if outcome == "timeout":
            return {"status": "error", "exit_code": code,
                    "error": f"Stopped: the suite took longer than {self._timeout_s:g} s."}
        if outcome == "not started":
            return {"status": "error", "error": "The test tool could not be started; see the log."}
        if not report.exists():
            return {"status": "error", "exit_code": code,
                    "error": f"The suite wrote no report (exit code {code}); see the log."}
        from lib import parsers
        tests = (parsers.parse_vitest(report) if suite["kind"] == "vitest"
                 else parsers.parse_pytest(report, suite["cwd"]))
        counts = parsers.counts(tests)
        status, error = judge(code, counts)
        return {"status": status, "error": error, "exit_code": code, "counts": counts, "tests": tests}

    def _command(self, suite: dict) -> list[str]:
        """The command line, built only from suites.json (no shell)."""
        report = self._report_path(suite)
        if suite["kind"] == "pytest":
            return [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", f"--junitxml={report}",
                    *suite["args"]]
        if suite["kind"] == "vitest":
            return ["npx", "vitest", "run", "--reporter=default", "--reporter=json", f"--outputFile.json={report}",
                    *suite["args"]]
        raise ValueError(f"unknown suite kind: {suite['kind']}")

    def _ensure_site(self, log, cancel: threading.Event) -> dict | None:
        """Start the QA site once per batch of runs. Returns the result fields if that did not work."""
        while not self._site_lock.acquire(timeout=0.2):  # another suite is starting the site
            if cancel.is_set():
                return {"status": "cancelled"}
        try:
            if self._site_ready:
                return None
            outcome, code = self._execute(self._site_command, self._repo, log, cancel, SITE_TIMEOUT_S)
            if outcome == "cancelled":
                return {"status": "cancelled"}
            if outcome != "finished" or code != 0:
                return {"status": "error", "error": "The QA site did not start, so no test ran. Is PostgreSQL "
                                                    "running? See the log, or run: python qa/env.py start"}
            self._site_ready = True
            return None
        finally:
            self._site_lock.release()

    def _execute(self, command: list[str], cwd: Path, log, cancel: threading.Event,
                 timeout_s: float) -> tuple[str, int | None]:
        """Run a command in its own process group: ("finished" | "cancelled" | "timeout" | "not started", code)."""
        if cancel.is_set():
            return "cancelled", None
        env = {**os.environ, "HF_HUB_OFFLINE": "1", "PYTHONUNBUFFERED": "1", "NO_COLOR": "1"}
        env.pop("FORCE_COLOR", None)
        try:
            process = subprocess.Popen(command, cwd=cwd, env=env, stdin=subprocess.DEVNULL, stdout=log,
                                       stderr=subprocess.STDOUT, start_new_session=True)
        except OSError as error:
            log.write(f"could not start {command[0]}: {error.strerror}\n".encode())
            return "not started", None
        outcome, deadline = "finished", time.monotonic() + timeout_s
        while process.poll() is None:
            if cancel.wait(0.1):
                outcome = "cancelled"
                break
            if time.monotonic() > deadline:
                outcome = "timeout"
                break
        _end_group(process)  # after a normal end this only catches children that were left behind
        return outcome, process.returncode

    # --- files ---

    def _report_path(self, suite: dict) -> Path:
        return self._out / "raw" / f"{suite['id']}.{'json' if suite['kind'] == 'vitest' else 'xml'}"

    def _log_path(self, suite_id: str) -> Path:
        return self._out / "logs" / f"{suite_id}.log"

    def _result_path(self, suite_id: str) -> Path:
        return self._out / "results" / f"{suite_id}.json"

    def _save(self, result: dict) -> None:
        """Replace the suite's result file in one step and add a line to the history."""
        path = self._result_path(result["suite"])
        temporary = path.with_suffix(".tmp")
        temporary.write_text(json.dumps(result, indent=1), encoding="utf-8")
        os.replace(temporary, path)
        entry = {key: value for key, value in result.items() if key != "tests"}
        entry["failed_tests"] = [t["id"] for t in result["tests"] if t["status"] == "failed"]
        with self._history_lock, (self._out / "history.jsonl").open("a", encoding="utf-8") as file:
            file.write(json.dumps(entry) + "\n")


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _signal_group(process: subprocess.Popen, number: int) -> bool:
    """Send a signal to the process group that we created; False if the group is gone."""
    try:
        os.killpg(process.pid, number)  # start_new_session makes the child's pid the group id
        return True
    except (ProcessLookupError, PermissionError):  # macOS answers "not permitted" when only zombies are left
        return False


def _end_group(process: subprocess.Popen) -> None:
    """TERM the whole group, then KILL what is left after KILL_AFTER_S seconds."""
    if _signal_group(process, signal.SIGTERM):
        deadline = time.monotonic() + KILL_AFTER_S
        while time.monotonic() < deadline:
            process.poll()  # reap the child, so that it no longer counts as a member
            if not _signal_group(process, 0):
                break
            time.sleep(0.05)
        else:
            _signal_group(process, signal.SIGKILL)
    process.wait()
