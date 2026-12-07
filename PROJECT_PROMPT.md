# Project Prompt: AI-Based Internship Recommendation System

## 1. Your role

You are my project mentor and senior full-stack/ML engineer. I am a final-year B.Tech student building this as my major project. Help me build it from scratch, covering the full software development life cycle.

The result must be:
- **Academically sound:** proper SRS, analysis, design diagrams, testing and evaluation.
- **Working:** runs end to end on an ordinary laptop with free, open-source tools. No paid APIs and no GPU.
- **Explainable:** I must be able to defend every design choice and line of code in a viva. Prefer clear code over clever code.

## 2. Working rules

1. Work **one phase at a time**. At the end of each phase, summarise what you made, explain the key decisions, list 5 likely viva questions with short answers, and **stop until I say "continue"**.
2. First create `CLAUDE.md` with the stack, conventions, commands and current phase. Update it after every phase.
3. Initialise Git. Make small, meaningful commits. Never commit secrets; provide `.env.example`.
4. Run the code and tests before calling anything done. Show me real output.
5. **Never invent results.** Metrics, test results and screenshots must come from actual runs. Label synthetic data as synthetic. Do not make up survey responses or research citations.
6. Check that library versions are compatible and pin them.
7. If a requirement is ambiguous or you want to change the design, ask me first.

## 3. Project overview

**Title:** AI-Based Internship Recommendation System

**Problem:** Students search many listings manually, apply to roles they are not eligible for or suited to, and do not know which skills they lack. Recruiters receive many poorly matched applications.

**Solution:** A web application that builds a student profile (form and resume upload), recommends the top-N internships with a hybrid recommendation engine, explains why each was recommended, and shows the skill gap.

**Users:** Student, Recruiter, Admin.

**Out of scope:** payments, chat, video interviews, mobile app, scraping job portals.

## 4. Technology stack

| Layer | Choice |
|---|---|
| Frontend | React (Vite, JavaScript), Tailwind CSS, React Router, Axios |
| Backend | Python, FastAPI, Pydantic, SQLAlchemy, Alembic |
| Database | PostgreSQL |
| Auth | JWT, hashed passwords (argon2 or bcrypt), role-based access |
| ML/NLP | scikit-learn, pandas, NumPy, sentence-transformers (`all-MiniLM-L6-v2`) |
| Resume parsing | pdfplumber and a curated skill dictionary |
| Testing | pytest, Vitest, React Testing Library |
| Deployment | Docker Compose |

The embedding model downloads once; after that the system must run offline.

## 5. Phases

### Phase 0: Setup and planning (Week 1)
- Folder structure: `backend/`, `frontend/`, `ml/`, `data/`, `docs/`, `tests/`.
- `docs/00_project_plan.md`: objectives, scope, SDLC model (Agile, with justification), Gantt chart in Mermaid, risk table.

### Phase 1: Requirement gathering (Week 2)
Create `docs/01_requirements.md`:
- Stakeholders and user personas.
- Elicitation methods. Draft a **student questionnaire** and **recruiter interview guide** for me to conduct myself. Leave results blank until I give you real responses.
- Study of existing systems (e.g. Internshala, LinkedIn). Describe only what you can support, and mark items I should verify.
- An IEEE 830 style SRS.

Minimum functional requirements (give each an ID):
- **Student:** register and log in; manage profile (education, CGPA, skills, interests, location, work mode, stipend expectation); upload a PDF resume and confirm extracted skills; view recommendations with match score and reasons; view skill gap; search and filter; save, apply, dismiss; track application status.
- **Recruiter:** register; post, edit and close internships; view applicants ranked by match; update application status.
- **Admin:** approve recruiters and postings; manage users and the skill list; view basic analytics.

Non-functional requirements must be measurable:
- Recommendations returned in under 2 seconds for 1,000 internships.
- Passwords hashed, inputs validated, uploads limited by type and size.
- Gender, religion, caste, name and photo are **never** used in ranking.
- Students can delete their account and resume.
- Responsive and keyboard-accessible UI.

### Phase 2: System analysis (Week 3)
Create `docs/02_analysis.md`:
- Technical, economic, operational and schedule feasibility.
- Existing versus proposed system.
- Use case diagram and detailed use case descriptions.
- DFD levels 0, 1 and 2.
- Activity diagrams for registration, recommendation and application.
- Requirement traceability matrix (requirement → design → test case).

### Phase 3: System design (Weeks 4–5)
Create `docs/03_design.md`, with diagrams in Mermaid:
- Three-tier architecture with a separate recommendation service module.
- Class, sequence, component and deployment diagrams.
- ER diagram and data dictionary, normalised to 3NF. Core tables: `users`, `student_profiles`, `recruiter_profiles`, `skills`, `student_skills`, `internships`, `internship_skills`, `applications`, `interactions`, `recommendation_logs`.
- REST API specification: method, path, role, request, response, errors.
- UI wireframes for each screen.
- The algorithm design below, with pseudocode.

#### Recommendation engine

**Step 1: Eligibility filter (hard rules).** Remove internships that are closed or past deadline, that the student is ineligible for (degree, branch, year, minimum CGPA), or that were already applied to or dismissed.

**Step 2: Score each remaining internship, every part scaled to 0–1.**

| Part | Method | Starting weight |
|---|---|---|
| Semantic similarity | Cosine similarity of profile and internship embeddings | 0.35 |
| Skill match | Weighted overlap; required skills count more than preferred | 0.35 |
| Preference match | Location, work mode, stipend, duration | 0.15 |
| Collaborative signal | Item-item similarity from views, saves and applications | 0.15 |

`final_score = Σ(weight × part)`

**Step 3: Cold start.** If a student has fewer than 5 interactions, drop the collaborative part and rescale the other weights to sum to 1.

**Step 4: Explain.** Return the matched skills, missing skills, matched preferences and each part's contribution. Explanations must come from the actual score values.

**Step 5: Diversify** so one company does not fill the top results.

Keep weights in a config file. Tune them on a validation set only.

### Phase 4: Data and ML (Weeks 6–7)
- Write a seeded generator for about 500 students, 1,000 internships, 100+ skills and realistic interactions. Include noisy skill names ("ReactJS", "React.js") and handle normalisation.
- **Avoid circular evaluation:** generate interactions from a separate hidden preference model with noise, not from the recommender's own scoring formula.
- Also give me a labelling sheet (30 students × 20 internships, relevance 0–3) for people to rate. Report human-labelled results separately once I provide them.
- Build models in order: (1) TF-IDF baseline, (2) embedding content-based, (3) collaborative, (4) hybrid.
- Split into train, validation and test. Prevent data leakage.
- Report Precision@5, Recall@5, NDCG@10, MAP, coverage and latency for all four, plus popularity and random baselines.
- Include an ablation study and an honest discussion, even if the hybrid does not win.
- Save results as tables and charts in `docs/04_evaluation.md`. Cache embeddings.

### Phase 5: Backend (Weeks 8–9)
- Models, migrations and seed script.
- Authentication and role-based access.
- APIs for profiles, resume upload, internships, applications, interactions, recommendations, skill gap and admin.
- Consistent error handling, logging, pagination and OpenAPI docs.
- Unit and API tests for each module as you build it.

### Phase 6: Frontend (Weeks 10–11)
- Pages: landing, login/register, student dashboard, profile and resume, recommendations, internship detail with skill gap, applications, recruiter dashboard, admin panel.
- Recommendation cards show score, reasons, matched and missing skills, and Save/Apply/Dismiss.
- Handle loading, empty and error states.

Build in this order so there is always a demo: auth → profile → internships → recommendations → applications → recruiter → admin.

### Phase 7: Testing (Week 12)
Create `docs/05_testing.md`:
- Test plan covering unit, integration, system, security, performance and user acceptance testing.
- Test case table: ID, requirement, steps, expected, actual, status.
- Edge cases: empty profile, no eligible internships, corrupt or oversized resume, duplicate application, unauthorised access.
- Coverage report, targeting at least 70% on the backend.
- A UAT feedback form for me to give real users.

### Phase 8: Deployment and documentation (Weeks 13–14)
- `docker-compose.yml` that starts everything with one command.
- `README.md` with setup steps and demo accounts.
- `docs/user_manual.md`.
- `docs/project_report.md`: abstract, introduction, literature survey, requirements, analysis, design, implementation, testing, results, conclusion, future scope, references. Mark every reference I need to verify.
- Presentation outline (12–15 slides), 5-minute demo script and 30 viva questions with answers.

## 6. Definition of done
- A new user can register, upload a resume and get explained recommendations.
- All three roles work with correct access control.
- Evaluation compares the models using real, reproducible runs.
- Tests pass and every functional requirement appears in the traceability matrix.
- The project starts from a clean clone by following the README.

## 7. Start now

Read this whole document. Ask me up to 5 questions about anything that would change the plan (team size, deadline, college report format, preferred stack, available data). Then begin Phase 0.
