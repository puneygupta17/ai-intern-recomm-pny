# 00 — Project Plan

**Project:** AI-Based Internship Recommendation System
**Author:** Puney (solo developer)
**Plan date:** 8 December 2026
**Duration:** 14 weeks (8 Dec 2026 to 14 Mar 2027)
**Document status:** v1.0, Phase 0

---

## 1. Background and problem statement

Students looking for internships search many listings by hand. Many apply to roles they are not eligible for (wrong branch, year or CGPA) or not suited to, and they rarely find out which skills they are missing. Recruiters then get many poorly matched applications and spend a lot of time screening them.

This project builds a web application that:

1. builds a structured student profile from a form and an uploaded PDF resume;
2. recommends the top-N internships using a **hybrid recommendation engine** (content-based semantic similarity, skill overlap, preference matching and collaborative signals);
3. **explains** each recommendation using the actual score components;
4. shows the student's **skill gap** for each internship;
5. gives recruiters a ranked list of applicants and gives admins moderation and analytics.

## 2. Objectives

Each objective is measurable, so the final report can say whether it was met.

| ID | Objective | Measure of success | Verified in |
|---|---|---|---|
| O1 | Build a working three-role web app (Student, Recruiter, Admin) with secure authentication | Every functional requirement is implemented and traced to a passing test | Phase 7 traceability matrix |
| O2 | Extract skills from PDF resumes | Precision and recall of extracted skills, measured on a small hand-checked set of resumes | Phase 4/7 |
| O3 | Build a hybrid recommender and compare it fairly with baselines | Precision@5, Recall@5, NDCG@10, MAP and coverage for random, popularity, TF-IDF, embedding, collaborative and hybrid models, from real reproducible runs on a held-out test set | `docs/04_evaluation.md` |
| O4 | Make recommendations explainable | Every recommendation shows matched skills, missing skills, matched preferences and per-component contributions computed from the real scores | Phase 6 UI and Phase 7 tests |
| O5 | Meet performance targets on an ordinary laptop | Top-N recommendations for one student over 1,000 internships in **< 2 s** on CPU, with no paid API and no GPU | Phase 7 performance test |
| O6 | Keep ranking fair and data private | Gender, religion, caste, name and photo are never ranking inputs; students can delete their account and resume | Code review and Phase 7 security tests |
| O7 | Make the project reproducible | A clean clone starts with one command (`docker compose up`) by following the README | Phase 8 |

## 3. Scope

### 3.1 In scope

- **Student:** register and log in; manage profile (education, CGPA, skills, interests, location, work mode, stipend expectation); upload a PDF resume and confirm the extracted skills; get recommendations with a match score and reasons; see the skill gap; search and filter; save, apply and dismiss; track application status; delete account and resume.
- **Recruiter:** register (approved by an admin); post, edit and close internships; view applicants ranked by match; update application status.
- **Admin:** approve recruiters and postings; manage users and the skill dictionary; view basic analytics.
- **ML:** a seeded **synthetic** data generator, skill normalisation, four recommendation models plus two baselines, offline evaluation, an ablation study, and a human-labelling sheet.
- **Engineering:** REST API with OpenAPI docs, automated tests, Docker Compose deployment, and full SDLC documentation.

### 3.2 Out of scope

Payments, chat or messaging, video interviews, a native mobile app, and scraping job portals. The UI is responsive, so it works in a mobile browser, but there is no app.

### 3.3 Assumptions and constraints

- **Solo developer**, about 15–20 hours a week next to other commitments.
- **Free, open-source tools only.** No paid APIs and no GPU. Everything runs on a laptop CPU.
- The embedding model (`all-MiniLM-L6-v2`, about 90 MB) is downloaded once; after that the system works offline.
- **No real internship dataset is available,** so ML development and offline evaluation use **synthetic data**. Real data enters through (a) the human-labelling sheet and (b) UAT with real users. Every result will say which kind of data it came from.
- Development runs natively on macOS (Python 3.11, PostgreSQL 15). Docker is added in Phase 8.

## 4. SDLC model: Agile (iterative and incremental)

### 4.1 Choice

The project follows an **Agile, iterative-incremental** model, adapted for a single developer. It uses fixed time-boxes (sprints) that line up with the phases below, a prioritised backlog built from the SRS requirement IDs, a working demo at the end of every implementation sprint, and a short review/retrospective note in `CLAUDE.md` after each phase.

Phases 0–3 are mostly documentation and run in order, which looks like Waterfall. That is deliberate: a recommender cannot be built well before the data model and the scoring design are settled. From Phase 4 onward the work is truly incremental. Each feature is built as a vertical slice (DB → API → UI → tests) in the order *auth → profile → internships → recommendations → applications → recruiter → admin*, so there is always something to demo.

### 4.2 Why Agile and not the alternatives

| Model | Fit for this project | Decision |
|---|---|---|
| **Waterfall** | Needs fixed, complete requirements up front. Here the recommender weights and features will change after evaluation (Phase 4), and the UI will change after user feedback. Late changes in Waterfall are expensive. | Rejected |
| **V-Model** | Pairs each stage with a test level, which is good for rigour, but it is just as rigid as Waterfall about changing requirements. | Rejected, though its idea of **planning tests per requirement** is kept in the traceability matrix |
| **Spiral** | Built around risk analysis, which suits ML uncertainty, but its heavy per-cycle risk process is overkill for a one-person, 14-week project. | Rejected, though its **risk register** (Section 7) is kept |
| **Agile (chosen)** | Short iterations take in evaluation results and feedback; working software every sprint lowers the risk of having nothing to demo; the overhead is small enough for one person. | **Chosen** |

### 4.3 How Agile works for one person

Formal Scrum assumes a team (Product Owner, Scrum Master, developers). For a solo project the roles are merged, and the ceremonies become lightweight artefacts:

| Scrum element | Solo equivalent |
|---|---|
| Product backlog | Requirement IDs from the SRS (`FR-*`, `NFR-*`), prioritised with MoSCoW |
| Sprint planning | The phase's goals, written into `CLAUDE.md` at the start of the phase |
| Daily stand-up | Small Git commits: the commit history is the progress log |
| Sprint review | End-of-phase summary and demo of what runs |
| Retrospective | "Key decisions" and "what changed" notes at the end of each phase |
| Definition of done | Code runs, tests pass, docs updated, committed |

### 4.4 MoSCoW prioritisation (first pass, refined in Phase 1)

| Priority | Features |
|---|---|
| **Must** | Auth and roles; student profile; resume upload and skill extraction; internship CRUD; eligibility filter; hybrid scoring; explanations; skill gap; apply and track; recruiter ranked applicants; admin approval; offline evaluation |
| **Should** | Collaborative signal; diversification; search and filter; save and dismiss; admin analytics; account deletion |
| **Could** | Weight tuning UI for admin; email-style notifications in the app; exporting evaluation charts |
| **Won't (this release)** | Payments, chat, video interviews, mobile app, portal scraping |

## 5. Work breakdown and schedule

### 5.1 Phases

| Phase | Weeks | Dates | Main deliverables |
|---|---|---|---|
| 0 Setup and planning | 1 | 8 Dec – 14 Dec 2026 | Repo, folder structure, `CLAUDE.md`, this plan |
| 1 Requirement gathering | 2 | 15 Dec – 21 Dec 2026 | `01_requirements.md`: personas, questionnaire, interview guide, existing-system study, IEEE 830 SRS |
| 2 System analysis | 3 | 22 Dec – 28 Dec 2026 | `02_analysis.md`: feasibility, use cases, DFD 0/1/2, activity diagrams, traceability matrix |
| 3 System design | 4–5 | 29 Dec 2026 – 11 Jan 2027 | `03_design.md`: architecture, UML, ER/3NF, API spec, wireframes, algorithm pseudocode |
| 4 Data and ML | 6–7 | 12 Jan – 25 Jan 2027 | Synthetic generator, models, evaluation, ablation, `04_evaluation.md` |
| 5 Backend | 8–9 | 26 Jan – 8 Feb 2027 | FastAPI app, migrations, auth, APIs, unit and API tests |
| 6 Frontend | 10–11 | 9 Feb – 22 Feb 2027 | React app: all pages, loading/empty/error states, component tests |
| 7 Testing | 12 | 23 Feb – 1 Mar 2027 | `05_testing.md`, coverage ≥ 70 % on the backend, UAT form |
| 8 Deployment and docs | 13–14 | 2 Mar – 14 Mar 2027 | Docker Compose, README, user manual, project report, slides, demo script, viva prep |

Testing is not left to Phase 7. Unit and API tests are written alongside the code in Phases 4–6; Phase 7 adds system, security, performance and UAT testing and pulls the results together.

### 5.2 Gantt chart

```mermaid
gantt
    title AI-Based Internship Recommendation System — 14-week plan
    dateFormat  YYYY-MM-DD
    axisFormat  %d %b

    section Planning
    Phase 0 Setup and planning        :done, p0, 2026-12-08, 7d
    Phase 1 Requirement gathering     :p1, after p0, 7d
    Conduct survey and interviews     :p1b, after p0, 14d
    Phase 2 System analysis           :p2, after p1, 7d

    section Design
    Phase 3 System design             :p3, after p2, 14d

    section Build
    Phase 4 Data and ML               :p4, after p3, 14d
    Human relevance labelling         :p4b, after p3, 21d
    Phase 5 Backend                   :p5, after p4, 14d
    Phase 6 Frontend                  :p6, after p5, 14d

    section Verify and deliver
    Phase 7 Testing                   :p7, after p6, 7d
    UAT with real users               :p7b, after p6, 10d
    Phase 8 Deployment and docs       :p8, after p7, 13d

    section Milestones
    M1 SRS signed off                 :milestone, m1, 2026-12-21, 0d
    M2 Design frozen                  :milestone, m2, 2027-01-11, 0d
    M3 ML evaluation complete         :milestone, m3, 2027-01-25, 0d
    M4 API feature-complete           :milestone, m4, 2027-02-08, 0d
    M5 End-to-end demo                :milestone, m5, 2027-02-22, 0d
    M6 Final submission               :milestone, m6, 2027-03-14, 0d
```

The three "real people" tasks (survey/interviews, human labelling, UAT) run **in parallel** with development and are deliberately longer than their phase, because they depend on other people's availability. They are the activities most likely to slip; see risk R4.

### 5.3 Milestones

| ID | Milestone | Date | Exit criterion |
|---|---|---|---|
| M1 | SRS signed off | 21 Dec 2026 | Every functional requirement has an ID and an acceptance criterion |
| M2 | Design frozen | 11 Jan 2027 | ER diagram, API spec and algorithm pseudocode reviewed; later changes are logged |
| M3 | ML evaluation complete | 25 Jan 2027 | All 6 models evaluated on the test split with real numbers in `04_evaluation.md` |
| M4 | API feature-complete | 8 Feb 2027 | Every endpoint in the API spec is implemented and tested; OpenAPI docs render |
| M5 | End-to-end demo | 22 Feb 2027 | A new user can register, upload a resume and see explained recommendations |
| M6 | Final submission | 14 Mar 2027 | Definition of done (PROJECT_PROMPT.md §6) met from a clean clone |

## 6. Resources and tools

All tools are free and open-source, so the software cost is ₹0. A detailed economic feasibility analysis is in Phase 2.

| Category | Tool |
|---|---|
| Hardware | Personal laptop (macOS, CPU only) |
| Languages | Python 3.11, JavaScript (ES2022) |
| Backend | FastAPI, Pydantic, SQLAlchemy, Alembic, PostgreSQL 15 |
| Frontend | React, Vite, Tailwind CSS, React Router, Axios |
| ML/NLP | scikit-learn, pandas, NumPy, sentence-transformers, pdfplumber |
| Testing | pytest, pytest-cov, Vitest, React Testing Library |
| DevOps | Git, Docker Compose |
| Documentation | Markdown, Mermaid diagrams |

## 7. Risk register

Likelihood (L) and impact (I) are rated 1 (low) to 3 (high). **Score = L × I.** Risks scoring 6 or more are reviewed at the end of every phase.

| ID | Risk | L | I | Score | Mitigation | Contingency |
|---|---|---|---|---|---|---|
| R1 | **Synthetic data does not reflect real behaviour**, so offline metrics overstate real quality | 3 | 3 | **9** | Generate interactions from a separate hidden preference model with noise (not from the recommender's formula); label all synthetic results clearly; collect human relevance labels | Report human-labelled results separately and discuss the gap honestly in the report |
| R2 | **Circular evaluation**: the hybrid "wins" because the data was generated from the same logic | 2 | 3 | 6 | Different features and noise in the generator; strict train/validation/test split; tune weights on validation only | State it as a limitation; lean on the human-labelled results |
| R3 | **Scope creep** (extra features, too much polish) eats the schedule | 3 | 2 | 6 | MoSCoW backlog; "Could" items only after M5; out-of-scope list is fixed | Drop "Could" items, then "Should" items, in reverse priority |
| R4 | **Not enough real participants** for the survey, labelling or UAT | 2 | 2 | 4 | Start recruiting in Phase 1; keep forms short; run them in parallel with development | Report the smaller sample size honestly; never invent responses |
| R5 | **Resume parsing is inaccurate** (multi-column layouts, scanned PDFs, unusual skill names) | 3 | 2 | 6 | Curated skill dictionary with aliases; the student always confirms extracted skills; reject scanned PDFs that have no text layer, with a clear message | Fall back to manual skill entry on the profile form |
| R6 | **Library version conflicts** (PyTorch / sentence-transformers / Python / macOS) | 2 | 2 | 4 | Use Python 3.11; pin all versions; install and smoke-test the ML stack first in Phase 4 | Swap to a TF-IDF-only content model (already built as the baseline) |
| R7 | **The 2 s latency target is missed** on CPU | 2 | 2 | 4 | Pre-compute and cache internship embeddings; vectorise scoring with NumPy; filter before scoring | Cache per-student results and recompute when the profile changes |
| R8 | **Solo bus factor / illness / exams** cause the schedule to slip | 2 | 3 | 6 | Small commits pushed to a remote; a demo exists after every build phase; holiday weeks (Phases 2–3) are documentation-heavy and easier to shift | Use the slack in Phase 8; cut "Should" features |
| R9 | **Privacy breach** of resumes or personal data | 1 | 3 | 3 | Hashed passwords; JWT with expiry; upload type and size limits; files stored outside the web root; account and resume deletion | Document an incident procedure in the user manual |
| R10 | **Unfair ranking** (bias from protected attributes) | 1 | 3 | 3 | Protected attributes are never collected as ranking features, and the recommender code never reads them; a test asserts this | Audit the feature list in the design review |
| R11 | **Docker is not installed** on the development machine | 3 | 1 | 3 | Develop natively; write and test Compose in Phase 8 after installing Docker Desktop | Document native setup in the README as a fallback |
| R12 | **Embedding model download fails** or there is no internet during the demo | 1 | 2 | 2 | Download once and cache it locally; the system runs offline afterwards; bundle the model in the Docker image | TF-IDF content model as an automatic fallback |

## 8. Quality and evaluation plan (summary)

| Area | How quality is measured |
|---|---|
| Recommender | Precision@5, Recall@5, NDCG@10, MAP, catalogue coverage and latency against random and popularity baselines, plus an ablation study. Synthetic and human-labelled results are reported separately. |
| Resume parser | Precision and recall of extracted skills on a small hand-checked resume set |
| Backend | Unit and API tests; ≥ 70 % line coverage |
| Frontend | Component tests for key flows; manual keyboard-accessibility check |
| System | End-to-end scenarios mapped to requirement IDs in the traceability matrix |
| Users | UAT feedback form given to real users (results reported only from real responses) |

## 9. Deliverables checklist

- [x] `CLAUDE.md`, folder structure, Git repository, `.env.example`
- [x] `docs/00_project_plan.md` (this document)
- [x] `docs/01_requirements.md`
- [x] `docs/02_analysis.md`
- [x] `docs/03_design.md`
- [x] `docs/04_evaluation.md` (human-labelled section pending real raters)
- [ ] `docs/05_testing.md`
- [ ] Working backend, frontend and ML modules with tests
- [ ] `docker-compose.yml`, `README.md`, `docs/user_manual.md`
- [ ] `docs/project_report.md`, presentation outline, demo script, viva questions
