# CLAUDE.md — AI-Based Internship Recommendation System

The full brief is in `PROJECT_PROMPT.md`; this file is the working summary. Update it at the end of every phase.

## Current status

- **Current phase:** Phase 8 (Deployment and docs) deliverables are written: README, user manual, report, `docker-compose.yml` (not run: Docker is not installed) and `docs/presentation.md`. Left: real-world input, TC-062, TC-067. Phase 7 is done: `docs/05_testing.md` has all 78 TCs (73 Pass, 3 Pass with a gap, 2 Not run); perf targets met.
- **Android app (24 Dec 2026):** `mobile/` (React Native, Expo SDK 58, JavaScript, students only; iOS later). Documents: `docs/mobile/00`–`03` (Phases 9–12); Phase 13 is done (backend, frontend, ML and QA suites passed on 24 Dec); Phase 14 is in progress; login, Home, register, resume upload, recommendations, apply, withdraw and account deletion were checked on the Android 17 emulator (1 Jan 2027, local backend, synthetic data in `intern_rec_mobile`, with `SHOW_SYNTHETIC_POSTINGS=true`). Not yet checked: a physical phone. **Redesign (1 Jan 2027):** rules in mobile design §3.1 (one filled button per screen, 8-point grid, four text sizes from `TYPE`, glass layers, floating bars in `components/Frame.js`; the developer removed the ambient light); `design.test.js` enforces them. Logo, icons and posters come from the website (`components/{Logo,Icon,FieldArt}.js`; `mobile/scripts/make_icons.py` draws the app icon). The release APK was rebuilt and installed on the emulator on 1 Jan 2027; only its icon, splash and login page were checked, because it uses the live site. `npx expo prebuild` regenerates `mobile/android/` and deletes any APK in it. **Interaction patterns (1 Jan 2027):** mobile design §3.2 (sticky Save/Apply bar, apply sheet, typo suggestions, quick filters, recently viewed, motion in `components/motion.js`), checked in Expo Go on the emulator. The release APK was rebuilt with them the same day; only its start and login page were checked, because it uses the live site. Start Metro without `CI=1`, or it serves old code. Not started: push notifications (needs the developer's Firebase project). Rules: the API may only gain fields and endpoints; no scoring or eligibility logic in the app; `mobile/src/utils/{format,sources,profile,internships,description}.js`, `utils/fields.js` (website: `effects/fields.js`) and `hooks/{useApi,useMetaOptions}.js` are copies of `frontend/src`, so change both sides. Backend additions: migration 0010 `refresh_tokens`, login `remember`, `/auth/refresh`, `/auth/logout`, `min_android_build` (mobile design §4). Push notifications wait for the developer's Firebase project.
- **QA dashboard (24 Dec 2026):** `qa/` (guide `qa/README.md`, interfaces `qa/CONTRACT.md`) runs 13 suites from a local page: 1,023 tests, 1,020 passed, 3 skipped (ML 139, backend 350, frontend 139 + 3 skipped, QA suites 392). It has its own site on :8012 and its own database `intern_rec_qa` (synthetic), and rebuilds after a code change. A new QA test names the TCs it covers with `@pytest.mark.tc`. It found defects D-07 to D-15 (testing §8), all fixed. A value the database cannot store is a 422 (`app/core/errors.py`).
- **Student-matching fixes (24 Dec 2026):** design §10.2 last table; merged into `main` and deployed. On any other database, run `python scripts/backfill_imports.py --dry-run` then without it, once (it closes postings with no category); not confirmed whether it was run on Neon. Weights are now 0.32/0.08/0.20/0.40.
- **India only (24 Dec 2026):** design §10.2 last table; merged into `main` and deployed. A read-only check of the Neon `production` branch on 24 Dec found migration 0009 and 164 open real postings, all available in India. On any other database, in this order: `alembic upgrade head`, `scripts/remove_non_india.py` (dry run first), then from `backend/`: `ingest_greenhouse.py --boards-file greenhouse_boards.txt`, `ingest_lever.py --sites-file lever_sites.txt`, `ingest_small_boards.py --boards-file small_boards.txt`, and `ingest_himalayas.py` last. `lever_sites.txt` gained Omni Design Technologies and Universal Electronics after that import; the next Lever import on Neon picks them up. Workable (10 boards) answered 429 on 24 Dec: retry later. No synthetic data on the site (`SHOW_SYNTHETIC_POSTINGS` is off). Tests: backend 347.
- **Branches:** work goes on `pny-working-branch` first; `main` is live. Never commit, push or merge without the developer's yes.
- **Autonomy:** the user asked to run phases back to back without waiting for "continue"; still write each phase summary and commit. Stop only for something critical.
- **Phase 7 facts:** Not run: TC-062 (UAT, form in testing §9), TC-067 (Docker). TC-059 passes; TC-060 passes with a gap: axe-core and keyboard checks pass, but no Lighthouse score was measured (testing §6). TC-043 passes on synthetic resumes only. Coverage: backend 98.9 %, `ml/recsys` 91.4 %, frontend 66.1 %. Perf (synthetic 500/1,000, `intern_rec_perf` DB): recommendations p95 143 ms, other endpoints p95 56 ms, resume max 165 ms, RSS peak 739 MB. RTM §7.4–7.6 map test files (§7.6 = recommender). Phase 6 UI decisions are in design §10.2.
- **Phase 5 facts:** API contract is design §6 plus the Phase 5 rows in §10.2. Pass `?source=` (recommendation | search | saved | direct) on detail, save, dismiss and apply. Demo data: `scripts/seed.py` (synthetic, `@demo.example` accounts).
- **Phase 4 findings to carry forward:** `weights.yaml` holds 0.32/0.08/0.20/0.40 (the 0.20 preference weight is a product choice; see evaluation §10). The hybrid ties pure collaborative overall and is weakest for cold-start students. Human labels (`data/labelling/`) and real resumes are pending.
- **Site name:** the website is called `intern&INTERN` (header, footer, tab title, reset e-mail; write `&amp;` in JSX/HTML). The project title is unchanged.
- **Resumes** are stored in the database (`resume_files`, migration 0005), not on disk.
- **Free hosting:** `render.yaml` + `deploy/render/Dockerfile` (one container, `EMBEDDER=tfidf`, site served by `app/core/spa.py`; keep its headers equal to `frontend/nginx.conf`). Steps in `docs/deploy_render.md`. **Live since 24 Dec 2026:** https://intern-and-intern.onrender.com (Render service `srv-dcm1nf5bedkc7395tjbg`, created through the API with the settings of `render.yaml`, so it is not Blueprint-managed; every push to `main` deploys). The admin account exists. Pending: Brevo SMTP variables; repeat the posting import before 22 Jan 2027. The repo is linked to a Neon project (PostgreSQL 18, Singapore); its URLs are in `.env.neon`. **Never leave the Neon `DATABASE_URL` in `.env`** (`neon init`/`checkout`/`env pull` write it there): local runs and tests read `.env`. The developer's home router refuses DNS lookups for Neon hosts: use public DNS (e.g. 1.1.1.1) when a script cannot resolve them.
- **Phones:** touch sizes are in `index.css` (`pointer: coarse`). A wide table uses `table-stack` with `data-label` on each `<td>` and ARIA roles; a small link uses `tap-area` (design §10.2). `qa/tests/test_layout.py` checks every page as a phone.
- **Break test (1 Jan 2027):** 10 agents found 116 issues (`reports/break_test_2027-01-01.md`, gitignored); the fixes are in design §10.2, last table. Open for the developer: M8, L2, L4 (policy), L32 (changes evaluation numbers), L16 (package upgrades), L20, L53 (APK address), L56. Pinned runtime packages are in `deploy/constraints.txt`; update it with any requirement pin. Migration 0011 runs on the next deploy.
- **Reliability (1 Jan 2027):** design §10.2. Statement limit 15 s in the web process only, 503 `SERVICE_UNAVAILABLE`, `LOG_FORMAT=json` in containers, `GET /admin/performance` (p95, Analytics tab), `.github/workflows/ci.yml`, `deploy/release.py` (deploy, check, roll back; never across a migration) and `deploy/backup_db.py` (daily, encrypted, to `/Volumes/PUNEY_1/InternBackups`; the key is only on the Mac; the repo is **public**, so never store data on GitHub). OpenTelemetry was left out on purpose. The workflow first passed on GitHub on 1 Jan 2027 (release job skipped: it runs on `main` only). The scheduled backup runs through a small app, because macOS refuses a removable drive to a plain launchd script; that route was not seen working yet (it needs the developer's click on Allow). Waiting for the developer: `backup_db.py install` (needs `postgresql@18`), and the Render key, service ID and Auto-Deploy off (`docs/deploy_render.md`).
- **Website session (1 Jan 2027):** the JWT is in the HttpOnly cookie `irs_session`, accepted only with the header `X-Client: web` (`app/core/cookies.py`); never store a token in the browser. `localStorage` `irs.session` is only a marker for other tabs. The Android app keeps bearer tokens. Each address gets 600 API requests a minute (`RATE_LIMIT_PER_MINUTE`; this machine is not limited). In development open `localhost:5173`, not `127.0.0.1:5173`. Design §10.2.
- **Dark mode:** `<html data-theme>` swaps the palette in `frontend/src/index.css`. Use `bg-surface`, not `bg-white`, for cards and panels, and `accent-hover`/`danger-hover` for filled-button hovers.
- **Website interaction patterns (1 Jan 2027, branch `design/apple-style`):** design §10.2. `Modal` is a sheet on phones; use `action-bar`, `IconSwap`, `RollingNumber`, `grow-in` and `pulse-once` instead of new effects. One filled button per list (the best match). The app gained `Roll` (`motion.js`) and `haptics.js` (`expo-haptics`); its release APK was **not** rebuilt with them.
- **Loading screens:** use `LoadingState` with the `variant` that matches the content (placeholder cards); never a spinner.
- **Website effects** (`frontend/src/effects/`, public pages and 404 only): every effect uses `useMotion()` and has a still version with the same text. three.js is imported only by `studentScene.js`, which must stay a dynamic import. See design §10.2.
- **Design is frozen:** any change to the schema, API or algorithm must be recorded in `docs/03_design.md` §10.2 and reflected in the traceability matrix (`docs/02_analysis.md` §7).
- **Decisions:** OI-1 to OI-4 are resolved (`docs/01_requirements.md` §4.1): show ineligible internships in search, labelled; hard-delete on account deletion; no re-approval after edits; withdraw only before shortlisting.
- **Pending real-world input:** survey (E1), recruiter interviews (E2) and [VERIFY] items in the existing-system study. Leave §6 results blank until the user supplies real responses.
- **Timeline:** 14 weeks, from Tue 8 Dec 2026 to Sun 14 Mar 2027 (plan in `docs/00_project_plan.md`)
- **Team:** solo developer. The project is a CV/portfolio piece with no college report template, so use a standard report structure and IEEE-style references.

## Working rules (from the brief)

1. Work one phase at a time. At the end of each phase, give a summary, the key decisions and 5 viva questions, then **stop until the user says "continue"**.
2. Make small, meaningful Git commits. Never commit secrets; `.env.example` is the template.
3. Run the code and tests before calling anything done, and show real output.
4. **Never invent results**, metrics, survey responses or citations. Label synthetic data as synthetic, and mark any reference the user must verify with `[VERIFY]`.
5. Pin library versions and check they are compatible.
6. Ask before changing the design or resolving an ambiguous requirement.
7. Prefer clear code over clever code: the user must be able to explain every line.

## Stack

| Layer | Choice |
|---|---|
| Frontend | React (Vite, JavaScript), Tailwind CSS, React Router, Axios |
| Backend | Python 3.11, FastAPI, Pydantic v2, SQLAlchemy 2.x, Alembic |
| Database | PostgreSQL 15 (local Homebrew install during development) |
| Auth | JWT, argon2 password hashing, role-based access (student / recruiter / admin) |
| ML/NLP | scikit-learn, pandas, NumPy, sentence-transformers `all-MiniLM-L6-v2` (CPU only, cached, offline after the first download) |
| Resume parsing | pdfplumber and a curated skill dictionary with alias normalisation |
| Testing | pytest (+ coverage), Vitest, React Testing Library |
| Deployment | Docker Compose (added in Phase 8; Docker is not installed yet) |

Library versions are pinned when each package is first installed (Phase 4 for ML, Phase 5 for backend, Phase 6 for frontend). Frontend pins: React 19.3.1, Vite 8.4.1, Tailwind 4.3.5, react-router 8.5.3 (import from `react-router`; `react-router-dom` no longer exists), axios 1.22.0, three 0.188.0, Vitest 5.1.2.

## Layout

```
backend/   FastAPI app (app/, alembic/, tests/)        — Phase 5
frontend/  React + Vite app                            — Phase 6
mobile/    Android app (React Native + Expo)            — Phase 14
ml/        data generator, recommender, evaluation     — Phase 4
data/      raw/ and processed/ datasets (gitignored; regenerated by scripts)
docs/      planning, requirements, analysis, design, evaluation, testing, report
docs/diagrams/  exported diagram images, if any (Mermaid source lives in the .md files)
tests/     cross-module system/integration tests (unit tests live next to their module)
qa/        QA dashboard, browser, accessibility, security and rules suites
```

## Conventions

- Python: PEP 8, type hints, docstrings on public functions, `snake_case`. The API is versioned under `/api/v1`.
- JavaScript: functional React components with hooks, `camelCase`, one component per file.
- Configuration comes from environment variables (`.env`, loaded by pydantic-settings). Recommender weights live in `ml/config/weights.yaml`.
- Diagrams are in Mermaid, inside the markdown docs.
- Requirement IDs: `FR-S-xx` (student), `FR-R-xx` (recruiter), `FR-A-xx` (admin), `FR-E-xx` (recommendation engine and data processing), `NFR-xx`, business rules `BR-xx`, open issues `OI-x`. Test IDs: `TC-xx`. The SRS (`docs/01_requirements.md`) is the source of truth for IDs.
- Fairness: gender, religion, caste, name and photo are never stored as ranking features and never read by the recommender.
- Commit messages are imperative ("Add eligibility filter"), with one logical change per commit.

## Design rules (from `docs/03_design.md`; follow them when coding)

- `ml/recsys` is a pure package: **no imports from `backend/`, no database, no web code**. The backend maps database rows to `StudentFeatures` / `InternshipFeatures` and calls `HybridRecommender`. Evaluation calls the same code.
- `StudentFeatures` is the fairness whitelist: never add name, email, gender, religion, caste, photo or resume text to it. A test asserts its fields.
- The recommender takes `today` as a parameter; it never reads the clock.
- Tunables live in `ml/config/weights.yaml`; nothing is hard-coded. Tune weights on the validation split only.
- API: `/api/v1`; errors are `{"error": {"code", "message", "details"}}` (codes in design §6.2); another owner's resource returns 404, a wrong role 403; pagination is `page`/`size` → `{items, total, page, size}`.
- Database: 29 tables in 3NF (design §5, §10.2); enums are VARCHAR + CHECK; an internship's company is derived through `posted_by_id`; student data cascades on user delete.
- Expired postings: use the query condition `status = 'open' AND deadline >= today(APP_TIMEZONE)`; there is no scheduler.

## Commands

These are filled in as each phase lands.

```bash
# Python environment (from the repo root)
python3.11 -m venv .venv && source .venv/bin/activate

# Mermaid check: every doc diagram must parse (validator: mermaid@11 + jsdom; note it does not check Gantt dates)
# Feasibility spike (Phase 2): python ml/spikes/feasibility_spike.py [threads]
# Phase 4 ML (from ml/, venv active; set HF_HUB_OFFLINE=1):
#   pip install -r requirements-dev.txt && pip install -e .     # pins in requirements.txt, full freeze in requirements.lock.txt
#   pytest -q                                   # 139 tests
#   python -m datagen.generate                  # synthetic data → data/processed/synthetic/ (seed 42)
#   python -m evaluation.run                    # → ml/evaluation/results/results.json (~30 s)
#   python -m evaluation.resume_eval | evaluation.figures | evaluation.labelling build|score
# Phase 5 backend (from backend/, venv active):
#   pip install -r requirements-dev.txt && pip install -e . && pip install -e ../ml
#   python -m alembic upgrade head              # (the .venv/bin scripts have an old path; use python -m) 29 tables + seeded reference data / skill dictionary
#   python scripts/create_admin.py --email admin@example.com     # password from ADMIN_PASSWORD or prompt
#   python scripts/seed.py --students 100 --internships 300      # SYNTHETIC demo data; DEMO_PASSWORD or prompt
#   HF_HUB_OFFLINE=1 uvicorn app.main:app --reload             # http://localhost:8000/docs
#   python scripts/ingest_greenhouse.py --boards-file greenhouse_boards.txt [--dry-run]   # REAL postings from a public Greenhouse board (source='greenhouse')
#   pytest -q                                   # 570 tests on intern_rec_test (~80 s; never two runs at once on one database: set TEST_DATABASE_URL; IRS_SKIP_MODEL_TESTS=1 skips the real-model test)
#   pytest --cov=app                            # 99 % line coverage (slow: coverage traces the torch import)
#   Forgot password: with no SMTP_HOST the reset e-mail is saved in backend/outbox/ (gitignored); set SMTP_* in .env to send real mail
# Phase 6 frontend (from frontend/, Node ≥ 22.22; reads VITE_API_BASE_URL from the repo-root .env):
#   npm ci                                      # exact pins in package.json + package-lock.json
#   npm run dev                                 # http://localhost:5173 (backend on :8000, CORS allows :5173)
#   npm test                                    # 185 Vitest tests (~4 s); the 3 live tests are skipped
#   npm run test:coverage                       # V8 line coverage summary (66 %)
#   LIVE_API=1 DEMO_PASSWORD=… ADMIN_PASSWORD=… npx vitest run src/test/live.test.jsx   # needs the seeded backend running
#   npm run lint && npm run build               # ESLint 10 (React Compiler hook rules) and a production build in dist/
# Android app (from mobile/; details and the APK build in mobile/README.md):
#   npm ci && npm test && npm run lint
#   adb reverse tcp:8000 tcp:8000 && EXPO_PUBLIC_API_BASE_URL=http://localhost:8000/api/v1 npx expo start --android --port 8099 --clear   # emulator + local backend
# All suites + test dashboard data (repo root, venv active, PostgreSQL running; ~50 s):
#   python tests/run_all.py                     # runs ML, backend, frontend with reports → reports/ (gitignored); exit 0 only if all pass
#   python tests/run_all.py --build-only        # rebuild reports/dashboard/*.json from the last run
#   Dashboard: https://claude.ai/artifact/2xyw9ZrQkWQgvaGnbwWgJj — ask Claude to refresh it (re-uploads reports/dashboard/*.json)
#   Open items on it come from tests/open_items.json
# QA dashboard (repo root, venv active, PostgreSQL running; all 13 suites take ~65 s):
#   python -m pip install -r qa/requirements.txt && python -m playwright install chromium-headless-shell   # once
#   python qa/run.py                            # http://127.0.0.1:8090 (--no-open: do not open a browser)
#   python qa/run.py --all | --suites a11y,layout   # no page; exit 0 only if every suite passed
#   python qa/env.py stop                       # stop the QA site on :8012; output is in reports/qa/ (gitignored)
# Performance (repo root, venv active; SYNTHETIC 500 students / 1,000 internships in its own DB intern_rec_perf):
#   DEMO_PASSWORD=… python tests/perf/perf_check.py --prepare   # drop/create (createdb), migrate, seed, perf admin
#   DEMO_PASSWORD=… python tests/perf/perf_check.py             # starts its own server on :8011 → reports/perf/perf.json
# Deploy scripts (repo root): python -m pytest -q -p no:cacheprovider deploy/tests   # 15 tests
# Lint: ruff check ml backend tests qa deploy  (ruff 0.12.0 pinned in dev requirements); cd frontend && npm run lint
# Phase 8: docker compose up --build
```

## Environment facts (checked 8 Dec 2026)

- Machine: Apple M4 (arm64), 16 GB RAM. Python 3.11.15 is used for the project (system python3 is 3.14, which is too new for torch).
- PostgreSQL 15 runs as a Homebrew service. Databases: `intern_rec` (dev: synthetic postings removed 15 Dec 2026, now only real Greenhouse imports; all demo accounts deleted 15 Dec 2026; the only admin is the developer's own account; the 21 `@import.invalid` accounts own the real postings) and `intern_rec_test` (rebuilt by every test run).
- The spike measured torch 2.15.0, sentence-transformers 6.3.0, numpy 2.4.6, scikit-learn 1.9.1, pandas 3.1.2 and pdfplumber 0.11.11 working together on Python 3.11. Start pinning from these versions in Phase 4.
- The model `all-MiniLM-L6-v2` is cached in `~/.cache/huggingface` (87 MB) and works with `HF_HUB_OFFLINE=1`.

## Phase log

| Phase | Status | Output |
|---|---|---|
| 0 Setup and planning | ✅ done | folder structure, Git, `.gitignore`, `.env.example`, `docs/00_project_plan.md` |
| 1 Requirements | ✅ done | `docs/01_requirements.md`: 44 FRs (35 Must, 9 Should), 25 NFRs, 9 business rules, survey and interview instruments |
| 2 Analysis | ✅ done | `docs/02_analysis.md`: feasibility (with a measured embedding spike), 20 use cases, DFD 0/1/2, 3 activity diagrams, traceability matrix (78 planned test cases) |
| 3 Design | ✅ done | `docs/03_design.md`: architecture, class/sequence/component/deployment diagrams, 26-table 3NF schema, 55 endpoints, algorithm pseudocode, 11 wireframes, 16 recorded design decisions |
| 4 Data and ML | ✅ done | `ml/recsys` (hybrid engine), `ml/datagen` (hidden-utility synthetic data), `ml/evaluation`; `docs/04_evaluation.md`: tuned hybrid NDCG@10 0.155 vs collaborative 0.159 (tie), TF-IDF 0.103, random 0.006; p95 13 ms |
| 5 Backend | ✅ done | `backend/`: FastAPI app, 55 endpoints, services, 2 migrations, admin/seed scripts; 108 tests (99 % coverage) on PostgreSQL; real-server check: recommendations median 33 ms / p95 42 ms (300 postings, MiniLM) |
| 6 Frontend | ✅ done | `frontend/`: React 19 + Vite 8 + Tailwind 4 SPA, 20 screens and admin tabs across 3 roles, Vitest suite (56 tests) and a live smoke test against the real API (3 passed) |
| 7 Testing | ✅ done | `docs/05_testing.md`: test plan, 78 TCs, security/perf/coverage, defects, UAT form; `tests/run_all.py`, `tests/perf/perf_check.py`; access-matrix test (204 checks); 279 tests |
| 8 Deployment and docs | ✅ written, Docker run pending | `docker-compose.yml`, README, user manual, report, presentation and viva notes |
