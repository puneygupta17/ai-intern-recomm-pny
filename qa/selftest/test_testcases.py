"""Tests of lib/testcases.py, on the real docs/05_testing.md."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from lib import parsers, testcases  # noqa: E402

RAW = parsers.REPO / "reports" / "raw"


def row(file: str, name: str, status: str = "passed", tcs: tuple[str, ...] = ()) -> dict:
    return {"id": f"{file}::{name}", "file": file, "name": name, "status": status, "tcs": list(tcs)}


def live(tc_id: str, *tests: dict) -> tuple[str, int]:
    """Live status and number of matched tests of one case, given these result tests."""
    case = next(c for c in testcases.with_results({"s": {"tests": list(tests)}}) if c["id"] == tc_id)
    return case["live_status"], len(case["tests"])


def test_all_78_cases_are_read():
    cases = testcases.load()
    assert [c["id"] for c in cases] == [f"TC-{i:03d}" for i in range(1, 79)]
    assert all(c["requirement"] and c["title"] and c["expected"] and c["documented_status"] for c in cases)


def test_references():
    refs = {c["id"]: c["automated_by"] for c in testcases.load()}
    assert refs["TC-002"] == ["API test_wrong_password_and_unknown_email_get_the_same_generic_error",
                              "UI auth.test.jsx › Login", "UI authProvider.test.jsx"]
    assert "UI units › validatePosting" in refs["TC-021"]
    assert refs["TC-032"][-1] == "UI morePages › Admin skills"
    assert refs["TC-043"] == ["unit test_extract_*", "unit test_extract_text_from_pdf"]
    assert refs["TC-045"] == refs["TC-046"] == ["script perf_check.py"]
    assert refs["TC-075"] == refs["TC-007"]
    assert refs["TC-062"] == []


def test_escaped_pipe_and_missing_section(tmp_path, monkeypatch):
    doc = tmp_path / "doc.md"
    monkeypatch.setattr(testcases, "DOC", doc)
    doc.write_text("## 4. Test cases\n| TC-001 | R | Do a \\| b. (API `test_a`) | ok | - | **Pass** |\n## 5. Next\n")
    [case] = testcases.load()
    assert (case["title"], case["documented_status"], case["automated_by"]) == ("Do a | b", "Pass", ["API test_a"])
    doc.write_text("nothing")
    with pytest.raises(ValueError):
        testcases.load()


def test_status_rules():
    api = "backend/tests/api/test_x.py"
    name = "test_download_and_delete_resume"  # the only test of TC-016
    assert live("TC-016") == ("not_run", 0)
    assert live("TC-016", row(api, name)) == ("passed", 1)
    assert live("TC-016", row(api, name, "skipped")) == ("skipped", 1)
    assert live("TC-016", row(api, name), row("qa/tests/t.py", "t", "failed", ("TC-016",))) == ("failed", 2)
    assert live("TC-062") == ("manual", 0)
    assert live("TC-062", row("qa/tests/t.py", "t", tcs=("TC-062",))) == ("passed", 1)


def test_names_match_exactly():
    unit = "ml/tests/test_x.py"
    assert live("TC-016", row("backend/tests/api/t.py", "test_download_and_delete_resume_twice")) == ("not_run", 0)
    assert live("TC-016", row("qa/tests/t.py", "test_download_and_delete_resume")) == ("not_run", 0)  # other layer
    assert live("TC-043", row(unit, "test_extract_anything[a\nb]")) == ("passed", 1)
    assert live("TC-035", row("ml/tests/test_eligibility.py", "test_each_rule[1]")) == ("passed", 1)
    assert live("TC-052", row(unit, "test_corrupt_or_wrong_type_rejected[%PDF-1.7]")) == ("passed", 1)


def test_ui_groups_match_exactly():
    more, components = "frontend/src/test/morePages.test.jsx", "frontend/src/test/components.test.jsx"
    assert live("TC-012", row(more, "Saved (FR-S-12) › lists")) == ("passed", 1)
    assert live("TC-012", row(more, "Saved searches › lists")) == ("not_run", 0)
    assert live("TC-038", row(components, "Modal › closes")) == ("not_run", 0)


def test_partial_tests_do_not_pass_a_case_documented_as_not_run():
    keyboard = row("frontend/src/test/components.test.jsx", "SkillPicker › picks with the keyboard")
    assert live("TC-060", keyboard) == ("not_run", 1)
    assert live("TC-060", keyboard, row("qa/tests/test_a11y.py", "t", tcs=("TC-060",))) == ("passed", 2)


def test_real_reports_match_the_document():
    if not all((RAW / f).exists() for f in ("ml.xml", "backend.xml", "frontend.json")):
        pytest.skip("no reports: run python tests/run_all.py")
    tests = {"ml": parsers.parse_pytest(RAW / "ml.xml", "ml"), "backend": parsers.parse_pytest(RAW / "backend.xml", "backend"),
             "frontend": parsers.parse_vitest(RAW / "frontend.json")}
    cases = testcases.with_results({suite: {"tests": t} for suite, t in tests.items()})
    ids = {(s, t["id"]) for s, rows in tests.items() for t in rows}
    assert all((t["suite"], t["id"]) in ids for c in cases for t in c["tests"])
    matched = [c["id"] for c in cases if c["tests"]]
    assert len(matched) >= 60, matched
