# QA dashboard: how the parts fit together

`python qa/run.py` opens the dashboard at http://127.0.0.1:8090. It lists the suites of `suites.json`, runs them
on request, and shows live output, results, history and which of the 78 test cases (docs/05_testing.md) are automated.

| Part | Files |
|---|---|
| Suite list | `suites.json` |
| QA site (own port 8012, own database `intern_rec_qa`, synthetic data) | `env.py` |
| Fixtures | `tests/conftest.py` |
| Runner: starts suites, writes result files and history | `lib/runner.py` |
| Report parsers | `lib/parsers.py` |
| Test case map (TC → automated tests) | `lib/testcases.py` |
| Dashboard server | `server/app.py`, started by `run.py` |
| Dashboard page | `web/index.html`, `web/app.js`, `web/style.css` (no build step, no CDN) |

All output goes to `reports/qa/` (gitignored).

## Result file: `reports/qa/results/<suite id>.json` (latest run of each suite)

```json
{"suite": "e2e-student", "status": "passed", "started_at": "2026-12-24T10:00:00Z", "duration_s": 12.3,
 "exit_code": 0, "error": null,
 "counts": {"total": 9, "passed": 9, "failed": 0, "skipped": 0},
 "tests": [{"id": "tests/test_e2e_student.py::test_save", "file": "qa/tests/test_e2e_student.py", "name": "test_save",
            "status": "passed", "duration_ms": 812.0, "message": null, "tcs": ["TC-012"], "screenshot": null}]}
```

`status` of a suite: `passed`, `failed` (a test failed), `error` (it did not produce a report, or produced no tests),
`cancelled`. `status` of a test: `passed`, `failed`, `skipped`. `file` is relative to the repo root. `message` is the
failure text or skip reason. `screenshot` is a file name in `reports/qa/screenshots/` or null. No absolute paths.

`reports/qa/history.jsonl`: one line per finished suite run: the same object without `tests`, plus `"failed_tests": [ids]`.

## Python interfaces

```python
# lib/parsers.py
parse_pytest(xml_path: Path, cwd: str) -> list[dict]     # test dicts as above; tcs from JUnit properties named "tc"
parse_vitest(json_path: Path) -> list[dict]
counts(tests: list[dict]) -> dict
# lib/testcases.py
load() -> list[dict]    # from docs/05_testing.md: {"id","requirement","title","expected","documented_status","automated_by": [str]}
with_results(results: dict[str, dict]) -> list[dict]     # load() plus "tests": [{"suite","id","status"}] and
                                                         # "live_status": passed|failed|skipped|not_run|manual
# lib/runner.py
suites() -> list[dict]
class Runner:            # thread-safe; one per server
    start(ids: list[str]) -> list[str]   # queues known suites not already queued/running; ValueError on an unknown id
    cancel(ids: list[str] | None = None) -> None
    state() -> dict      # {"active": bool, "suites": {id: {"state": "idle|queued|running", "started_at": str|None}}}
    log(suite_id: str, offset: int = 0) -> dict          # {"text": str, "offset": int}
    results() -> dict[str, dict]                         # latest result file per suite
    history(limit: int = 200) -> list[dict]              # newest first
```

## HTTP API of the dashboard (JSON; 127.0.0.1 only)

| Request | Response |
|---|---|
| `GET /api/overview` | `{"suites": [suite + "result": result without tests or null], "state": state()}` |
| `GET /api/state` | `state()` |
| `GET /api/results/{suite}` | the full result file, 404 if none |
| `GET /api/logs/{suite}?offset=N` | `log()` |
| `GET /api/history` | `{"items": history()}` |
| `GET /api/testcases` | `{"items": with_results(results())}` |
| `GET /api/open-items` | `{"items": tests/open_items.json}` |
| `GET /api/screenshots/{name}` | PNG |
| `POST /api/run` `{"suites": ["ml"]}` (empty list = all) | 202 `state()` |
| `POST /api/cancel` `{"suites": []}` (empty = all) | 202 `state()` |

Errors are `{"error": {"code", "message"}}`. POST needs the header `X-QA-Dashboard: 1`, and every request needs a
`Host` of 127.0.0.1:8090 or localhost:8090, so another website cannot start tests.
