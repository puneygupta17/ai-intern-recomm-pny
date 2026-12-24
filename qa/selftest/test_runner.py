"""Self-tests of lib/runner.py with tiny fake suites in a temporary folder (no site, no database)."""

from __future__ import annotations

import json
import os
import sys
import time
import types
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import lib  # noqa: E402
from lib import runner as runner_module  # noqa: E402
from lib.runner import Runner, judge, suites  # noqa: E402

PASSING = "def test_ok():\n    assert True\n"
SLEEPING = "import time\ndef test_slow():\n    time.sleep(60)\n"


def fake_parse_pytest(path: Path, cwd: str) -> list[dict]:
    """A minimal JUnit reader, so that these tests do not depend on lib/parsers.py."""
    tests = []
    for case in ET.parse(path).iter("testcase"):
        kinds = {child.tag for child in case}
        status = "failed" if kinds & {"failure", "error"} else "skipped" if "skipped" in kinds else "passed"
        tests.append({"id": case.get("name"), "status": status})
    return tests


def fake_counts(tests: list[dict]) -> dict:
    states = [t["status"] for t in tests]
    return {"total": len(states), **{s: states.count(s) for s in ("passed", "failed", "skipped")}}


@pytest.fixture(autouse=True)
def parsers(monkeypatch):
    fake = types.ModuleType("lib.parsers")
    fake.parse_pytest, fake.counts = fake_parse_pytest, fake_counts
    monkeypatch.setitem(sys.modules, "lib.parsers", fake)
    monkeypatch.setattr(lib, "parsers", fake, raising=False)


@pytest.fixture
def make(tmp_path):
    """make({"id": source}, **suite fields) -> Runner whose suites are single test files."""
    runners = []

    def _make(files: dict[str, str], locks: dict | None = None, needs_site: bool = False, **options) -> Runner:
        entries = []
        for suite_id, source in files.items():
            (tmp_path / f"test_{suite_id}.py").write_text(source)
            entries.append({"id": suite_id, "cwd": ".", "kind": "pytest", "args": [f"test_{suite_id}.py"],
                            "lock": (locks or {}).get(suite_id), "needs_site": needs_site})
        runners.append(Runner(entries, repo=tmp_path, out=tmp_path / "out", **options))
        return runners[-1]

    yield _make
    for r in runners:
        r.shutdown()


def wait(check, seconds: float = 20) -> None:
    deadline = time.monotonic() + seconds
    while not check():
        assert time.monotonic() < deadline, "timed out"
        time.sleep(0.03)


def finish(r: Runner) -> dict:
    wait(lambda: not r.state()["active"])
    return r.results()


def test_pass_writes_result_log_and_history(make):
    r = make({"good": PASSING})
    assert r.start(["good"]) == ["good"]
    result = finish(r)["good"]
    assert (result["status"], result["exit_code"], result["error"]) == ("passed", 0, None)
    assert result["counts"] == {"total": 1, "passed": 1, "failed": 0, "skipped": 0}
    log = r.log("good")
    assert "1 passed" in log["text"]
    assert r.log("good", log["offset"]) == {"text": "", "offset": log["offset"]}
    entry = r.history()[0]
    assert entry["failed_tests"] == [] and "tests" not in entry


def test_fail_is_failed_and_history_is_newest_first(make):
    r = make({"good": PASSING, "bad": "def test_no():\n    assert False\n"})
    r.start(["good"])
    finish(r)
    r.start(["bad"])
    assert finish(r)["bad"]["status"] == "failed"
    assert [(h["suite"], h["failed_tests"]) for h in r.history()] == [("bad", ["test_no"]), ("good", [])]
    assert len(r.history(limit=1)) == 1


def test_no_report_is_an_error_even_with_a_stale_report(make, tmp_path):
    r = make({"crash": "import os\nos._exit(0)\n"})
    stale = tmp_path / "out" / "raw" / "crash.xml"
    stale.write_text('<testsuite><testcase name="old"/></testsuite>')
    r.start(["crash"])
    result = finish(r)["crash"]
    assert result["status"] == "error" and "no report" in result["error"]
    assert not stale.exists()


def test_no_tests_is_an_error(make):
    r = make({"empty": "x = 1\n"})
    r.start(["empty"])
    assert finish(r)["empty"]["status"] == "error"


@pytest.mark.parametrize(("code", "passed", "failed", "skipped", "status"), [
    (0, 2, 0, 1, "passed"), (1, 2, 1, 0, "failed"), (1, 2, 0, 0, "error"), (0, 0, 0, 0, "error"),
    (0, 0, 0, 3, "error")])
def test_judge(code, passed, failed, skipped, status):
    counts = {"total": passed + failed + skipped, "passed": passed, "failed": failed, "skipped": skipped}
    assert judge(code, counts)[0] == status


def alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False


def test_cancel_stops_the_whole_group_even_if_term_is_ignored(make, tmp_path, monkeypatch):
    monkeypatch.setattr(runner_module, "KILL_AFTER_S", 0.5)
    r = make({"slow": "import pathlib, signal, subprocess, time\n"
                      "def test_slow():\n"
                      "    signal.signal(signal.SIGTERM, signal.SIG_IGN)\n"
                      "    child = subprocess.Popen(['sleep', '60'])\n"
                      "    pathlib.Path('pid.tmp').write_text(str(child.pid))\n"
                      "    pathlib.Path('pid.tmp').rename('pid')\n"
                      "    time.sleep(60)\n"})
    r.start(["slow"])
    assert r.start(["slow"]) == []  # already running
    wait((tmp_path / "pid").exists)
    assert r.state()["suites"]["slow"]["state"] == "running"
    r.cancel(["slow"])
    result = finish(r)["slow"]
    assert (result["status"], result["tests"]) == ("cancelled", [])
    wait(lambda: not alive(int((tmp_path / "pid").read_text())))


def test_at_most_three_run_and_queued_suites_can_be_cancelled(make):
    r = make({name: SLEEPING for name in "abcde"})
    r.start(list("abcde"))
    assert [s["state"] for s in r.state()["suites"].values()] == ["running"] * 3 + ["queued"] * 2
    r.cancel(["d", "e"])
    assert r.state()["suites"]["d"] == {"state": "idle", "started_at": None}
    r.cancel()
    assert {i: x["status"] for i, x in finish(r).items()} == dict.fromkeys("abc", "cancelled")


def test_suites_with_the_same_lock_never_overlap(make, tmp_path):
    source = ("import pathlib, time\ndef test_alone():\n    p = pathlib.Path('busy')\n"
              "    p.touch(exist_ok=False)\n    time.sleep(0.4)\n    p.unlink()\n")
    r = make({"a": source, "b": source, "free": PASSING}, locks={"a": "db", "b": "db"})
    r.start(["a", "b", "free"])
    states = r.state()["suites"]
    assert states["b"]["state"] == "queued" and states["free"]["state"] != "queued"
    assert {x["status"] for x in finish(r).values()} == {"passed"}


def test_timeout_is_an_error(make):
    r = make({"slow": SLEEPING}, timeout_s=0.5)
    r.start(["slow"])
    result = finish(r)["slow"]
    assert result["status"] == "error" and "longer than" in result["error"]


def test_site_is_started_once_for_a_batch(make, tmp_path):
    command = [sys.executable, "-c", "open('starts', 'a').write('x')"]
    r = make({"a": PASSING, "b": PASSING}, needs_site=True, site_command=command)
    r.start(["a", "b"])
    assert {x["status"] for x in finish(r).values()} == {"passed"}
    assert (tmp_path / "starts").read_text() == "x"


def test_site_failure_is_an_error_with_a_reason(make):
    r = make({"a": PASSING}, needs_site=True, site_command=[sys.executable, "-c", "raise SystemExit('no database')"])
    r.start(["a"])
    result = finish(r)["a"]
    assert result["status"] == "error" and "QA site did not start" in result["error"]
    assert "no database" in r.log("a")["text"]


def test_unknown_id_is_refused_and_queues_nothing(make):
    r = make({"a": PASSING})
    for call in (lambda: r.start(["a", "../x"]), lambda: r.cancel(["nope"]), lambda: r.log("nope")):
        with pytest.raises(ValueError, match="unknown suite"):
            call()
    assert not r.state()["active"]


def test_log_does_not_split_a_character(make, tmp_path):
    r = make({"a": PASSING})
    path = tmp_path / "out" / "logs" / "a.log"
    path.write_bytes("é".encode()[:1])
    assert r.log("a") == {"text": "", "offset": 0}
    path.write_bytes("é".encode())
    assert r.log("a") == {"text": "é", "offset": 2}
    assert r.log("a", 99)["text"] == "é"  # a new, shorter log


def test_shutdown_refuses_new_runs(make):
    r = make({"a": SLEEPING})
    r.start(["a"])
    r.shutdown()
    assert not r.state()["active"]
    with pytest.raises(RuntimeError):
        r.start(["a"])


def test_real_suite_list_gives_valid_commands(tmp_path):
    r = Runner(out=tmp_path)
    for suite in suites():
        command = r._command(suite)
        assert json.dumps(command)
        assert command[-len(suite["args"]):] == suite["args"] or not suite["args"]
