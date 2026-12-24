# QA dashboard

One local page that runs all the automated tests of the project and shows live output, results, history and which
of the 78 test cases in `docs/05_testing.md` are automated. How the parts fit together is in [CONTRACT.md](CONTRACT.md).

## Install (once)

You need the normal development setup first: the venv with the backend and ML packages, `npm ci` in `frontend/`,
a local `.env`, and PostgreSQL running. Then, from the repo root with the venv active:

```bash
python -m pip install -r qa/requirements.txt
python -m playwright install chromium-headless-shell
```

## Use

```bash
python qa/run.py                      # dashboard at http://127.0.0.1:8090 (Ctrl-C stops it)
python qa/run.py --port 8091 --no-open
python qa/run.py --all                # no dashboard: run everything and print a table
python qa/run.py --suites ml,smoke    # the same for some suites
```

Without the dashboard, the exit code is 0 only if every suite passed.

## Suites

| Id | What it covers |
|---|---|
| `ml` | Recommender unit tests (`ml/`) |
| `backend` | Backend API tests (`backend/`, database `intern_rec_test`: do not run them twice at the same time) |
| `frontend` | React component tests (`frontend/`, Vitest) |
| `lint` | Code quality checks |
| `smoke` | The site starts and its main pages open |
| `e2e-public` | Public pages and sign-in, in a real browser |
| `e2e-student` | Student journeys |
| `e2e-staff` | Recruiter and admin journeys |
| `layout` | Pages at 360, 768 and 1440 px |
| `a11y` | Accessibility rules (axe) and keyboard use |
| `security` | Security of the running API |
| `rules` | Business rules and data integrity |

From `smoke` down, the suites test the **QA site**: a separate copy on port 8012 with its own database
`intern_rec_qa` and **synthetic** data. The development database and the live site are not used. To control it by
hand: `python qa/env.py start | stop | status`, and `prepare` to rebuild it from nothing.

## Output

Everything goes to `reports/qa/` (gitignored): `results/<suite>.json` (latest run), `history.jsonl`, `screenshots/`
of failed browser tests, `outbox/` (e-mails of the QA site) and `server.log` (log of the QA site).

## Add a suite

1. Write `qa/tests/test_<name>.py`, using the fixtures of `qa/tests/conftest.py`.
2. Add an entry to `qa/suites.json`: `cwd` is where it runs, `args` are the test files, `needs_site` says whether it
   needs the QA site, and suites with the same `lock` never run together.
3. Restart the dashboard.

## Tests of the dashboard itself

```bash
python -m pytest -c qa/pytest.ini qa/selftest
```
