"""Tests of lib/parsers.py, on small reports and on the real ones when they exist."""

import json
import os
import sys
from datetime import datetime
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from lib import parsers  # noqa: E402

RAW = parsers.REPO / "reports" / "raw"


def junit(tmp_path: Path, cases: str, timestamp: str = "2026-12-24T10:00:00+05:30") -> Path:
    path = tmp_path / "report.xml"
    path.write_text(f'<testsuites><testsuite timestamp="{timestamp}">{cases}</testsuite></testsuites>')
    return path


def test_statuses_ids_and_tcs(tmp_path):
    tests = parsers.parse_pytest(junit(tmp_path, """
        <testcase classname="tests.test_smoke" name="test_a[x.y/z]" time="0.0125">
          <properties><property name="tc" value="TC-001"/><property name="other" value="no"/></properties></testcase>
        <testcase classname="tests.test_smoke.TestOne" name="test_a" time="0"/>
        <testcase classname="tests.test_smoke.TestTwo" name="test_a" time="0"><skipped message="no DB">p:1: no DB</skipped></testcase>
        <testcase classname="tests.test_smoke" name="test_b" time="0"><error message="failed on setup">boom</error></testcase>
        """), "qa")
    assert [t["id"] for t in tests] == [
        "tests/test_smoke.py::test_a[x.y/z]", "tests/test_smoke.py::TestOne::test_a",
        "tests/test_smoke.py::TestTwo::test_a", "tests/test_smoke.py::test_b"]
    assert [t["status"] for t in tests] == ["passed", "passed", "skipped", "failed"]
    assert [t["message"] for t in tests] == [None, None, "no DB", "boom"]
    assert tests[0]["file"] == "qa/tests/test_smoke.py"
    assert tests[0]["duration_ms"] == 12.5 and tests[0]["tcs"] == ["TC-001"]
    assert parsers.counts(tests) == {"total": 4, "passed": 2, "failed": 1, "skipped": 1}


def test_failure_and_teardown_error_become_one_test(tmp_path):
    tests = parsers.parse_pytest(junit(tmp_path, """
        <testcase classname="tests.test_x" name="test_a" time="1"><failure message="m">first</failure></testcase>
        <testcase classname="tests.test_x" name="test_a" time="1"><error message="m">second</error></testcase>"""), "ml")
    assert len(tests) == 1
    assert tests[0]["message"] == "first\n\nsecond" and tests[0]["duration_ms"] == 2000


def test_file_that_cannot_be_imported(tmp_path):
    case = '<testcase classname="" name="tests.api.test_auth" time="0"><error message="collection failure">E</error></testcase>'
    [test] = parsers.parse_pytest(junit(tmp_path, case), "backend")
    assert test["file"] == "backend/tests/api/test_auth.py" and test["status"] == "failed"


def test_qa_file_is_found_when_the_run_starts_in_the_repo_root(tmp_path):
    [test] = parsers.parse_pytest(junit(tmp_path, '<testcase classname="tests.test_smoke" name="t"/>'), ".")
    assert test["file"] == "qa/tests/test_smoke.py"


def test_messages_have_no_machine_paths_or_colours():
    text = f"\x1b[31mfile://{parsers.REPO}/qa/a.py {parsers.REPO}/b.py {Path.home()}/c\x1b[0m"
    assert parsers.clean(text) == "qa/a.py b.py ~/c"


def test_screenshot_only_from_this_run(tmp_path, monkeypatch):
    monkeypatch.setattr(parsers, "SCREENSHOTS", tmp_path)
    shot = tmp_path / "test_a_360-_home_.png"
    shot.write_bytes(b"png")
    started = datetime.fromisoformat("2026-12-24T10:00:00+05:30").timestamp()
    report = junit(tmp_path, '<testcase classname="tests.test_smoke" name="test_a[360-/home]"><failure>x</failure></testcase>')
    os.utime(shot, (started + 5, started + 5))
    assert parsers.parse_pytest(report, "qa")[0]["screenshot"] == shot.name
    os.utime(shot, (started - 5, started - 5))
    assert parsers.parse_pytest(report, "qa")[0]["screenshot"] is None


def test_vitest_failures_duplicates_and_broken_file(tmp_path):
    def result(title: str, status: str) -> dict:
        return {"ancestorTitles": ["Login"], "title": title, "status": status, "duration": 1.26,
                "failureMessages": [f"Error at {parsers.REPO}/frontend/x.js"] if status == "failed" else []}
    src = f"{parsers.REPO}/frontend/src/test"
    path = tmp_path / "v.json"
    path.write_text(json.dumps({"testResults": [
        {"name": f"{src}/a.test.jsx", "status": "failed", "message": "",
         "assertionResults": [result("works", "passed"), result("works", "failed"), result("later", "pending")]},
        {"name": f"{src}/b.test.jsx", "status": "failed", "message": "SyntaxError", "assertionResults": []}]}))
    tests = parsers.parse_vitest(path)
    assert [t["status"] for t in tests] == ["passed", "failed", "skipped", "failed"]
    assert tests[0]["id"] == "src/test/a.test.jsx::Login › works" and tests[1]["id"].endswith("works (2)")
    assert tests[1]["message"] == "Error at frontend/x.js" and tests[3]["message"] == "SyntaxError"
    assert tests[0]["file"] == "frontend/src/test/a.test.jsx"


@pytest.mark.parametrize("content", [None, "", "<testsuites><testsuite>", "<html/>", '{"testResults": [', "[]", "{}"])
def test_missing_or_broken_report_is_a_value_error(tmp_path, content):
    path = tmp_path / "report"
    if content is not None:
        path.write_text(content)
    with pytest.raises(ValueError):
        parsers.parse_pytest(path, "ml")
    with pytest.raises(ValueError):
        parsers.parse_vitest(path)


@pytest.mark.parametrize("name", ["ml", "backend", "frontend"])
def test_real_reports(name):
    path = RAW / ("frontend.json" if name == "frontend" else f"{name}.xml")
    if not path.exists():
        pytest.skip("no report: run python tests/run_all.py")
    tests = parsers.parse_vitest(path) if name == "frontend" else parsers.parse_pytest(path, name)
    assert tests and len({t["id"] for t in tests}) == len(tests)
    assert all((parsers.REPO / t["file"]).is_file() for t in tests)
    assert str(parsers.REPO) not in json.dumps(tests)
