"""Turn pytest (JUnit XML) and Vitest (JSON) reports into the test dicts described in qa/CONTRACT.md."""

from __future__ import annotations

import json
import re
import tempfile
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SCREENSHOTS = REPO / "reports" / "qa" / "screenshots"
MAX_MESSAGE = 8000
ANSI_COLOUR = re.compile(r"(?:\x1b|#x1B)\[[0-9;]*m")  # pytest writes the escape character as "#x1B" in XML


# ---------------------------------------------------------------- shared helpers
def clean(text: str | None) -> str | None:
    """Remove colour codes and machine paths; keep the end of a very long message (where the error is)."""
    text = ANSI_COLOUR.sub("", text or "").strip()
    for path, short in [(f"file://{REPO}/", ""), (f"{REPO}/", ""), (str(REPO), "."),
                        (tempfile.gettempdir(), "<tmp>"), (str(Path.home()), "~")]:
        text = text.replace(path, short)
    if len(text) > MAX_MESSAGE:
        text = "…" + text[-MAX_MESSAGE:]
    return text or None


def counts(tests: list[dict]) -> dict:
    """Totals per status."""
    result = {"total": len(tests), "passed": 0, "failed": 0, "skipped": 0}
    for test in tests:
        result[test["status"]] += 1
    return result


# ---------------------------------------------------------------- pytest
def parse_pytest(xml_path: Path, cwd: str) -> list[dict]:
    """Test dicts from a JUnit XML report of a pytest run started in `cwd` (relative to the repo root)."""
    try:
        root = ET.parse(xml_path).getroot()
    except (OSError, ET.ParseError) as error:
        raise ValueError(f"No readable pytest report ({Path(xml_path).name}): {type(error).__name__}") from error
    if root.tag not in ("testsuites", "testsuite"):
        raise ValueError(f"{Path(xml_path).name} is not a JUnit report")

    tests: dict[str, dict] = {}
    for suite in root.iter("testsuite"):
        window = (_start_time(suite), Path(xml_path).stat().st_mtime + 1)
        for case in suite.iter("testcase"):
            test = _pytest_case(case, cwd)
            if test["status"] == "failed" and test["file"].startswith("qa/"):
                test["screenshot"] = _screenshot(test["name"].split("::")[-1], window)
            # pytest writes a second entry when a failed test also fails in its teardown: join the two.
            first = tests.get(test["id"])
            tests[test["id"]] = _joined(first, test) if first else test
    return list(tests.values())


def _pytest_case(case: ET.Element, cwd: str) -> dict:
    """One <testcase>. classname is e.g. "tests.api.test_auth" or "tests.api.test_auth.TestLogin"."""
    name = case.get("name", "")
    parts = (case.get("classname") or "").split(".")
    if parts == [""]:  # a file that could not be imported: pytest puts the module in the name
        parts, name = name.split("."), "(file failed to load)"
    modules = [i for i, part in enumerate(parts) if part.startswith("test_")]
    end = modules[-1] if modules else len(parts) - 1
    path = "/".join(parts[:end + 1]) + ".py"
    full_name = "::".join([*parts[end + 1:], name])

    problems = case.findall("failure") + case.findall("error")
    skipped = case.find("skipped")
    status, message = "passed", None
    if problems:
        status = "failed"
        message = clean("\n\n".join(p.text or p.get("message", "") for p in problems))
    elif skipped is not None:
        status, message = "skipped", clean(skipped.get("message") or skipped.text)
    tcs = [p.get("value", "") for p in case.iter("property") if p.get("name") == "tc"]
    return {"id": f"{path}::{full_name}", "file": _repo_file(path, cwd), "name": full_name, "status": status,
            "duration_ms": round(float(case.get("time") or 0) * 1000, 1), "message": message,
            "tcs": list(dict.fromkeys(tcs)), "screenshot": None}


def _repo_file(path: str, cwd: str) -> str:
    """Path from the repo root. pytest names files from the folder of its ini file, which for the QA tests is
    qa/ even when the run starts in the repo root."""
    for base in (cwd, "qa"):
        if (REPO / base / path).is_file():
            return (Path(base) / path).as_posix()
    return (Path(cwd) / path).as_posix()


def _joined(first: dict, second: dict) -> dict:
    """Two entries of the same test: failed wins, messages are kept, times are added."""
    messages = [t["message"] for t in (first, second) if t["message"]]
    return {**first, "status": "failed" if "failed" in (first["status"], second["status"]) else first["status"],
            "duration_ms": round(first["duration_ms"] + second["duration_ms"], 1),
            "message": "\n\n".join(messages) or None,
            "tcs": list(dict.fromkeys(first["tcs"] + second["tcs"])),
            "screenshot": first["screenshot"] or second["screenshot"]}


def _start_time(suite: ET.Element) -> float | None:
    """When the run started (seconds since 1970), or None if the report does not say."""
    try:
        return datetime.fromisoformat(suite.get("timestamp", "")).timestamp()
    except ValueError:
        return None


def _screenshot(test_name: str, window: tuple[float | None, float]) -> str | None:
    """File name of the screenshot conftest.py saved for this test during this run, if there is one."""
    start, end = window
    if start is None:
        return None
    safe = "".join(c if c.isalnum() or c in "-_" else "_" for c in test_name)[:120]  # same rule as conftest.py
    for file_name in [f"{safe}.png"] + [f"{safe}-{i}.png" for i in range(1, 5)]:
        file = SCREENSHOTS / file_name
        if file.is_file() and start <= file.stat().st_mtime <= end:
            return file_name
    return None


# ---------------------------------------------------------------- Vitest
def parse_vitest(json_path: Path) -> list[dict]:
    """Test dicts from Vitest's JSON reporter. The name is "describe title › test title"."""
    try:
        report = json.loads(Path(json_path).read_text(encoding="utf-8"))
        tests = [test for file in report["testResults"] for test in _vitest_file(file)]
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        raise ValueError(f"No readable Vitest report ({Path(json_path).name}): {type(error).__name__}") from error
    seen: dict[str, int] = {}
    for test in tests:  # Vitest allows two tests with the same title
        base = test["id"]
        seen[base] = seen.get(base, 0) + 1
        if seen[base] > 1:
            test["id"] = f"{base} ({seen[base]})"
    return tests


def _vitest_file(file: dict) -> list[dict]:
    """The tests of one test file; a file that failed to load counts as one failed test."""
    path = Path(file["name"])
    path = path.relative_to(REPO) if path.is_relative_to(REPO) else Path("frontend/src/test") / path.name
    short = path.as_posix().removeprefix("frontend/")

    def row(name: str, status: str, duration: float, message: str | None) -> dict:
        return {"id": f"{short}::{name}", "file": path.as_posix(), "name": name, "status": status,
                "duration_ms": round(duration, 1), "message": message, "tcs": [], "screenshot": None}

    rows = []
    for test in file["assertionResults"]:
        status = {"passed": "passed", "failed": "failed"}.get(test["status"], "skipped")
        message = clean("\n\n".join(test.get("failureMessages") or [])) if status == "failed" else None
        rows.append(row(" › ".join([*test["ancestorTitles"], test["title"]]), status, test.get("duration") or 0, message))
    if file.get("status") == "failed" and not any(r["status"] == "failed" for r in rows):
        rows.append(row("(file failed to load)", "failed", 0, clean(file.get("message"))))
    return rows
