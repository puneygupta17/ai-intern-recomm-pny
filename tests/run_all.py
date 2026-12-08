"""Run every test suite with machine-readable reports, then build the test-automation dashboard's data.

    python tests/run_all.py               # run ML, backend and frontend suites, then build the data
    python tests/run_all.py --build-only  # rebuild the data from the reports of the last run

Run it from the repo root with the project venv active (the backend suite needs PostgreSQL running and
the ML suites read HF_HUB_OFFLINE=1, which this script sets). Everything goes to reports/ (gitignored):

    reports/raw/        ml.xml, ml-cov.json, backend.xml, backend-cov.json, frontend.json,
                        frontend-coverage/coverage-summary.json, started.txt
    reports/dashboard/  suites.json, tests.json, coverage.json, requirements.json, open_items.json

Each dashboard file is {rows, meta}; meta carries this script's source so a reader can see how every
value was produced. Nothing is estimated: every value is read from a report. Machine names and absolute
paths are left out. The dashboard is updated by attaching the new files to it (ask Claude to refresh it,
or replace each file in the dashboard's Sources panel).

The exit code is 0 only if every suite passed.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
RAW = REPO / "reports" / "raw"
OUT = REPO / "reports" / "dashboard"
OPEN_ITEMS = REPO / "tests" / "open_items.json"

ML, BACKEND, FRONTEND = "Recommender (ML)", "Backend API", "Frontend"


# ---------------------------------------------------------------- running the suites
def run_suites() -> bool:
    """Run the three suites; return True if all passed. Reports are written even when tests fail."""
    RAW.mkdir(parents=True, exist_ok=True)
    (RAW / "started.txt").write_text(datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
    env = {**os.environ, "HF_HUB_OFFLINE": "1"}
    pytest = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"]
    commands = [
        (ML, REPO / "ml", pytest + [f"--junitxml={RAW / 'ml.xml'}", "--cov=recsys", "--cov=datagen",
                                    "--cov=evaluation", f"--cov-report=json:{RAW / 'ml-cov.json'}"]),
        (BACKEND, REPO / "backend", pytest + [f"--junitxml={RAW / 'backend.xml'}", "--cov=app",
                                              f"--cov-report=json:{RAW / 'backend-cov.json'}"]),
        (FRONTEND, REPO / "frontend", ["npx", "vitest", "run", "--reporter=json",
                                       f"--outputFile={RAW / 'frontend.json'}", "--coverage",
                                       f"--coverage.reportsDirectory={RAW / 'frontend-coverage'}"]),
    ]
    all_passed = True
    for name, cwd, command in commands:
        print(f"== {name}: {' '.join(command[:4])} …", flush=True)
        result = subprocess.run(command, cwd=cwd, env=env, capture_output=True, text=True)
        tail = (result.stdout or result.stderr).strip().splitlines()[-1:] or ["(no output)"]
        print(f"   exit {result.returncode}: {tail[0]}")
        all_passed &= result.returncode == 0
    return all_passed


# ---------------------------------------------------------------- reading the reports
def pytest_tests(suite: str, xml_file: str, prefix: str) -> tuple[list[dict], float]:
    """Rows from a pytest JUnit XML report; classname is e.g. "tests.api.test_auth[.TestClass]"."""
    rows = []
    root = ET.parse(RAW / xml_file).getroot()
    for case in root.iter("testcase"):
        parts = case.get("classname", "").split(".")
        module_parts = [i for i, p in enumerate(parts) if p.startswith("test_")]
        end = module_parts[-1] if module_parts else len(parts) - 1
        start = 1 if parts[0] == "tests" else 0
        if case.find("failure") is not None or case.find("error") is not None:
            status = "failed"
        elif case.find("skipped") is not None:
            status = "skipped"
        else:
            status = "passed"
        rows.append({"suite": suite, "file": prefix + "/".join(parts[start:end + 1]) + ".py",
                     "group": ".".join(parts[end + 1:]), "name": case.get("name"), "status": status,
                     "duration_ms": round(float(case.get("time", 0)) * 1000, 1)})
    seconds = sum(float(s.get("time", 0)) for s in root.iter("testsuite"))
    return rows, seconds


def vitest_tests() -> tuple[list[dict], float]:
    """Rows from Vitest's JSON reporter (Jest-compatible format)."""
    report = json.loads((RAW / "frontend.json").read_text())
    rows = []
    for file in report["testResults"]:
        path = "frontend/src/test/" + Path(file["name"]).name
        for t in file["assertionResults"]:
            status = {"passed": "passed", "failed": "failed"}.get(t["status"], "skipped")
            rows.append({"suite": FRONTEND, "file": path, "group": " › ".join(t["ancestorTitles"]),
                         "name": t["title"], "status": status, "duration_ms": round(t.get("duration") or 0, 1)})
    ends = [f["endTime"] for f in report["testResults"]]
    seconds = (max(ends) - report["startTime"]) / 1000 if ends else 0.0
    return rows, seconds


def coverage(suite: str, cov_file: str, base: str) -> tuple[list[dict], dict]:
    """Per-module line coverage from coverage.py's JSON report, plus the suite total."""
    data = json.loads((RAW / cov_file).read_text())
    rows = []
    for path, info in sorted(data["files"].items()):
        s = info["summary"]
        rows.append({"suite": suite, "module": base + path, "statements": s["num_statements"],
                     "missed": s["missing_lines"], "covered_pct": round(s["percent_covered"], 1)})
    t = data["totals"]
    return rows, {"statements": t["num_statements"], "missed": t["missing_lines"],
                  "covered_pct": round(t["percent_covered"], 1)}


def frontend_coverage() -> dict | None:
    """Frontend line coverage from Vitest's json-summary report (V8 coverage), if the run produced one."""
    summary = RAW / "frontend-coverage" / "coverage-summary.json"
    if not summary.exists():
        return None
    lines = json.loads(summary.read_text())["total"]["lines"]
    return {"statements": lines["total"], "missed": lines["total"] - lines["covered"],
            "covered_pct": round(lines["pct"], 1)}


def requirement_map() -> list[dict]:
    """Requirement groups → test files, from docs/02_analysis.md §7.4 (backend), §7.5 (frontend), §7.6 (recommender)."""
    text = (REPO / "docs" / "02_analysis.md").read_text()
    rows = []
    for layer, heading, prefix in [("Backend", "### 7.4", "backend/tests/"), ("Frontend", "### 7.5", "frontend/src/test/"),
                                   ("Recommender", "### 7.6", "ml/tests/")]:
        if heading not in text:
            continue
        section = text.split(heading, 1)[1].split("\n### ", 1)[0]
        for line in section.splitlines():
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if len(cells) != 2 or cells[0] == "Requirements" or set(cells[0]) <= set("-"):
                continue
            files = re.findall(r"`([^`]+\.(?:py|jsx|js))`", cells[1])
            if files:
                rows.append({"layer": layer, "requirements": cells[0],
                             "test_files": ", ".join(prefix + f for f in files)})
    return rows


# ---------------------------------------------------------------- building the dashboard data
def build() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    code = Path(__file__).read_text()
    run_at = (RAW / "started.txt").read_text().strip()

    def write(name: str, rows: list[dict], inputs: str) -> None:
        meta = [{"label": "tests/run_all.py", "value": code, "type": "code", "lang": "python"},
                {"label": "Input", "value": inputs}, {"label": "Test run started (UTC)", "value": run_at}]
        (OUT / name).write_text(json.dumps({"rows": rows, "meta": meta}, ensure_ascii=False))
        print(f"   {name}: {len(rows)} rows")

    ml, ml_s = pytest_tests(ML, "ml.xml", "ml/tests/")
    backend, backend_s = pytest_tests(BACKEND, "backend.xml", "backend/tests/")
    frontend, frontend_s = vitest_tests()
    tests = ml + backend + frontend
    cov_ml, tot_ml = coverage(ML, "ml-cov.json", "ml/")
    cov_backend, tot_backend = coverage(BACKEND, "backend-cov.json", "backend/")

    suites = []
    for name, framework, rows, seconds, total in [
        (ML, "pytest", ml, ml_s, tot_ml),
        (BACKEND, "pytest + PostgreSQL", backend, backend_s, tot_backend),
        (FRONTEND, "Vitest + Testing Library", frontend, frontend_s, frontend_coverage()),
    ]:
        def count(status: str, rows: list[dict] = rows) -> int:
            return sum(1 for r in rows if r["status"] == status)
        suites.append({"suite": name, "framework": framework, "tests": len(rows), "passed": count("passed"),
                       "failed": count("failed"), "skipped": count("skipped"), "duration_s": round(seconds, 1),
                       "covered_pct": total["covered_pct"] if total else None,
                       "statements": total["statements"] if total else None,
                       "missed": total["missed"] if total else None, "run_at": run_at})

    print("== dashboard data →", OUT.relative_to(REPO))
    write("suites.json", suites, "reports/raw: ml.xml, backend.xml (pytest JUnit), frontend.json (Vitest), coverage JSON")
    write("tests.json", tests, "reports/raw: ml.xml, backend.xml (pytest JUnit), frontend.json (Vitest JSON)")
    write("coverage.json", cov_ml + cov_backend, "reports/raw: ml-cov.json, backend-cov.json (coverage.py, line coverage)")
    write("requirements.json", requirement_map(), "docs/02_analysis.md §7.4 to §7.6 (requirement → test file tables)")
    write("open_items.json", json.loads(OPEN_ITEMS.read_text()), "tests/open_items.json (checks automation does not cover yet)")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--build-only", action="store_true", help="skip the test runs; rebuild from reports/raw")
    args = parser.parse_args()
    passed = True if args.build_only else run_suites()
    build()
    if not passed:
        print("Some suites failed; the dashboard data shows which tests.")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
