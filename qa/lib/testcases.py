"""The 78 test cases of docs/05_testing.md and the automated tests that cover each one.

The "Steps" column names the tests, e.g. (API `test_a`, `test_b_*`; UI `morePages` › Register). Each name becomes
one reference: "API test_a", "unit test_b_*", "UI morePages › Register" or "script perf_check.py". A reference that
cannot be matched exactly matches nothing, so the dashboard never claims coverage it does not have.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
DOC = REPO / "docs" / "05_testing.md"
LAYERS = {"API": ("backend/tests/api/",), "unit": ("backend/tests/unit/", "ml/tests/"), "UI": ("frontend/src/test/",)}
# The tests named in the document cover only a part of these cases; only a QA test tagged with the id can pass them.
NEEDS_QA_TEST = {"TC-060"}
# A layer word, or a `name` with the text after it (up to the next `, ; or bracket).
TOKEN = re.compile(r"\b(API|unit|UI|eval)\b|`([^`]+)`([^`;()]*)")


# ---------------------------------------------------------------- reading the document
def load() -> list[dict]:
    """The test cases in document order (see qa/CONTRACT.md for the fields)."""
    text = DOC.read_text(encoding="utf-8")
    section = re.search(r"^## 4\. .*?(?=^## 5\. )", text, re.M | re.S)
    if not section:
        raise ValueError("docs/05_testing.md has no section 4 (test cases)")
    cases: list[dict] = []
    by_id: dict[str, dict] = {}
    for line in section.group().splitlines():
        cells = [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", line.strip())[1:-1]]
        if len(cells) != 6 or not re.fullmatch(r"TC-\d+", cells[0]):
            continue
        tc_id, requirement, steps, expected, _actual, status = cells
        title = _plain(re.sub(r"\s*\((?:API|unit|UI)\b.*", "", steps)).rstrip(".")
        refs = _references(steps)
        see = re.match(r"See (TC-\d+)", steps)
        if see and see.group(1) in by_id:  # "See TC-007": the same tests cover this case
            title = by_id[see.group(1)]["title"]
            refs = by_id[see.group(1)]["automated_by"] + refs
        elif steps.startswith("Same run") and cases:  # measured by the script of the case above
            refs = cases[-1]["automated_by"] + refs
        case = {"id": tc_id, "requirement": requirement, "title": title, "expected": _plain(expected),
                "documented_status": _plain(status), "automated_by": list(dict.fromkeys(refs))}
        cases.append(case)
        by_id[tc_id] = case
    return cases


def _plain(markdown: str) -> str:
    return markdown.replace("**", "").replace("`", "")


def _references(steps: str) -> list[str]:
    """The automated tests and scripts named in a "Steps" cell."""
    refs, layer = [], ""
    for word, name, after in TOKEN.findall(steps):
        if word:
            layer = word
        elif layer in ("API", "unit") and name.startswith("test_"):
            refs.append(f"{layer} {name}")
        elif layer == "UI" and after.lstrip().startswith("›"):
            groups = [g.strip() for g in after.strip().removeprefix("›").split(",")]
            # A later item counts only if it starts like a group name; "added in Phase 8" is a remark.
            refs += [f"UI {name} › {g}" for i, g in enumerate(groups) if g and (i == 0 or g[0].isupper())]
        elif layer == "UI" and re.search(r"\.test\.jsx?$", name):
            refs.append(f"UI {name}")
        elif re.fullmatch(r"\w+\.py", name):
            refs.append(f"script {name}")
    return refs


# ---------------------------------------------------------------- matching with results
def _matcher(ref: str) -> Callable[[dict], bool]:
    """A function that says whether a result test is the one (or one of those) a reference names."""
    layer, name = ref.split(" ", 1)
    folders = LAYERS.get(layer, ())
    if not folders:  # a script: it is not one of the dashboard's suites
        return lambda test: False
    if layer == "UI":
        file, _, group = name.partition(" › ")
        file = re.sub(r"\.test\.jsx?$", "", file)
        return lambda test: (test["file"].startswith(folders)
                             and re.sub(r"\.test\.jsx?$", "", Path(test["file"]).name) == file
                             and _in_group(group, test["name"]))
    if name.endswith(".py"):
        return lambda test: test["file"].startswith(folders) and Path(test["file"]).name == name
    # "*" is the only wildcard; a plain name also covers its parametrised cases, test_a[1], test_a[2] …
    pattern = re.compile(re.escape(name).replace(r"\*", ".*") + r"(\[.*\])?", re.S)

    def matches(test: dict) -> bool:
        function, bracket, params = test["name"].partition("[")
        return test["file"].startswith(folders) and bool(
            pattern.fullmatch(function.split("::")[-1] + bracket + params))
    return matches


def _in_group(wanted: str, test_name: str) -> bool:
    """Whether `wanted` names this Vitest test: "Login" (whole group), or a group and words of the test's title,
    such as "SkillPicker keyboard" or 'Recommendations "offers a retry"'."""
    if not wanted:
        return True
    group, _, title = test_name.partition(" › ")
    group = re.sub(r"\s*\([^)]*\)$", "", group)  # "Saved (FR-S-12)" → "Saved"
    if wanted == group:
        return True
    if not wanted.startswith(group + " "):
        return False
    words = wanted[len(group):].strip().strip('"“”')
    return re.search(rf"\b{re.escape(words)}\b", title) is not None


def with_results(results: dict[str, dict]) -> list[dict]:
    """load() plus the matching result tests and a live status for each case."""
    tests = [(suite, test) for suite, result in results.items() for test in result.get("tests") or []]
    cases = load()
    for case in cases:
        matchers = [_matcher(ref) for ref in case["automated_by"]]
        tagged = [(s, t) for s, t in tests if case["id"] in (t.get("tcs") or [])]
        matched = [(s, t) for s, t in tests
                   if case["id"] in (t.get("tcs") or []) or any(match(t) for match in matchers)]
        case["tests"] = [{"suite": s, "id": t["id"], "status": t["status"]} for s, t in matched]
        case["live_status"] = _live_status(case, [t["status"] for _, t in matched], [t["status"] for _, t in tagged])
    return cases


def _live_status(case: dict, matched: list[str], tagged: list[str]) -> str:
    """failed > passed > skipped > not_run (automated, no result) > manual (no automation)."""
    if "failed" in matched:
        return "failed"
    # The same goes for a case that the document calls "Not run".
    partial = case["id"] in NEEDS_QA_TEST or case["documented_status"].startswith("Not run")
    counted = tagged if partial else matched
    if "passed" in counted:
        return "passed"
    if "skipped" in counted:
        return "skipped"
    return "not_run" if matched or case["automated_by"] else "manual"
