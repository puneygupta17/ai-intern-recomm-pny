# 03 — System Design

**Project:** AI-Based Internship Recommendation System (IRS)
**Phase:** 3 (System design), 29 Dec 2026 – 11 Jan 2027
**Inputs:** SRS v1.1 (`01_requirements.md`), analysis (`02_analysis.md`)
**Document status:** v1.0. This is the design freeze (milestone M2). Later changes are recorded in §10.2.

Contents: 1. Design goals · 2. Architecture · 3. Class diagrams · 4. Sequence diagrams · 5. Database design · 6. REST API specification · 7. Recommendation engine design · 8. UI wireframes · 9. Cross-cutting design · 10. Design decisions and traceability

---

## 1. Design goals

| Goal | How the design meets it | Requirements |
|---|---|---|
| **One scoring code path** | The recommender is a separate Python package (`recsys`) with **no database or web code**. The API and the offline evaluation (Phase 4) call the same functions, so the numbers reported in evaluation describe the code that actually runs. | FR-E-*, NFR-24 |
| Explainability | Every score is a weighted sum of named components; explanations are built only from those values. | FR-E-04 |
| Fairness by construction | The recommender's input types (`StudentFeatures`) contain no field for name, gender, religion, caste or photo, so they cannot be used. | NFR-11 |
| Simplicity | A modular monolith: one backend process, one database, no message queues or microservices. | C6 (solo, 14 weeks) |
| Performance | Internship embeddings are pre-computed and held in memory; the hard filter runs before scoring; scoring is vectorised with NumPy. | NFR-01 |
| Privacy | Data minimisation, cascade deletes, and resume text that is never stored. | NFR-11 to NFR-14 |

---

## 2. Architecture

### 2.1 Three-tier architecture

```mermaid
flowchart TB
    subgraph T1["Tier 1: Presentation"]
        SPA["React SPA<br/>(Vite, Tailwind, React Router, Axios)"]
    end
    subgraph T2["Tier 2: Application"]
        API["FastAPI REST API (/api/v1)<br/>routers → services"]
        REC["Recommendation service module<br/>recsys package (pure Python)"]
        PARSE["Resume parser<br/>(pdfplumber + skill matcher)"]
        API --> REC
        API --> PARSE
    end
    subgraph T3["Tier 3: Data"]
        DB[("PostgreSQL 15")]
        FS[("Resume file store<br/>(volume, not web-served)")]
        MC[("Embedding model cache<br/>all-MiniLM-L6-v2")]
    end
    SPA -->|"HTTPS / JSON + JWT"| API
    API -->|"SQLAlchemy"| DB
    API --> FS
    REC --> MC
```

- **Presentation tier:** a single-page app. It holds no business rules apart from convenience validation; the server re-validates everything.
- **Application tier:** FastAPI with a layered structure: **routers** (HTTP) → **services** (business rules, transactions) → **models** (SQLAlchemy ORM). The recommendation module is a separate package that services call through a narrow interface.
- **Data tier:** PostgreSQL for all structured data, a private file volume for resumes, and the local model cache.

**Why a module rather than a separate recommendation microservice?** A separate service would add a network hop, a second deployable unit and an API contract, which brings no benefit at this scale. The same separation of concerns comes from a package boundary: `recsys` cannot import backend code, and it does no I/O except loading the model. It could be moved behind its own HTTP API later without changing its code.

### 2.2 Component diagram

```mermaid
flowchart LR
    subgraph FE["Frontend (React)"]
        PAGES["Pages<br/>(student / recruiter / admin)"]
        COMP["Shared components<br/>RecommendationCard, ScoreBreakdown,<br/>SkillChips, StatusBadge, states"]
        AUTHC["AuthContext +<br/>ProtectedRoute"]
        APIC["api/client.js<br/>(Axios + JWT interceptor)"]
        PAGES --> COMP
        PAGES --> AUTHC
        PAGES --> APIC
    end

    subgraph BE["Backend (FastAPI)"]
        RT["Routers<br/>auth, meta, students, internships,<br/>applications, recruiter, admin, health"]
        SC["Schemas (Pydantic)"]
        SV["Services<br/>auth, profile, resume, internship,<br/>application, recommendation, skill,<br/>analytics, account"]
        MD["ORM models (SQLAlchemy)"]
        CORE["Core<br/>config, security (JWT, argon2),<br/>deps (role/ownership), errors, logging"]
        RT --> SC
        RT --> SV
        RT --> CORE
        SV --> MD
    end

    subgraph RECSYS["recsys package (recommendation service module)"]
        CFG["config<br/>(weights.yaml)"]
        FEAT["features<br/>StudentFeatures, InternshipFeatures"]
        SKN["skills<br/>normalise, SkillMatcher"]
        ELI["eligibility"]
        SCO["scorers<br/>semantic, skill, preference,<br/>collaborative"]
        EMB["embedders<br/>MiniLM, TF-IDF fallback"]
        HYB["HybridRecommender"]
        DIV["diversify"]
        EXP["explain"]
        HYB --> ELI
        HYB --> SCO
        HYB --> DIV
        HYB --> EXP
        HYB --> CFG
        SCO --> EMB
        SCO --> FEAT
    end

    DB[("PostgreSQL")]
    MODEL[("Model cache")]

    APIC -->|"REST /api/v1"| RT
    SV -->|"recommend(), rank_applicants()"| HYB
    SV -->|"extract_skills()"| SKN
    MD --> DB
    EMB --> MODEL
```

**Dependency rule:** arrows point one way only. Frontend → backend → recsys. `recsys` never imports from the backend. This keeps it testable on its own and reusable by the Phase 4 evaluation scripts.

### 2.3 Deployment diagram

**Target (Phase 8): Docker Compose on one host**

```mermaid
flowchart TB
    subgraph CLIENT["Client device"]
        BR["Web browser"]
    end
    subgraph HOST["Host machine (Docker Engine)"]
        subgraph NET["Compose network: irs_net"]
            FEC["frontend container<br/>nginx:alpine<br/>serves built SPA,<br/>proxies /api → backend:8000<br/>port 80 published"]
            BEC["backend container<br/>python:3.11-slim<br/>uvicorn app.main:app<br/>model baked into image<br/>port 8000 (internal)"]
            DBC["db container<br/>postgres:15<br/>port 5432 (internal)"]
        end
        V1[("volume: pgdata")]
        V2[("volume: outbox")]
    end
    BR -->|"HTTP :80"| FEC
    FEC -->|"HTTP /api/*"| BEC
    BEC -->|"TCP 5432"| DBC
    DBC --- V1
    BEC --- V2
```

- Only the frontend port is published. The backend and database are reachable only inside the Compose network.
- nginx proxies `/api` to the backend, so the browser sees **one origin** and no CORS configuration is needed in deployment.
- The embedding model is downloaded **while the backend image is built**, so the running system needs no internet (NFR-23, constraint C3).

**Development (Phases 4–7): native**

| Component | Runs as | Address |
|---|---|---|
| Frontend | `npm run dev` (Vite dev server) | http://localhost:5173 |
| Backend | `uvicorn app.main:app --reload` in the Python 3.11 venv | http://localhost:8000 (OpenAPI at `/docs`) |
| Database | Homebrew PostgreSQL 15 service | localhost:5432 |
| CORS | Allowed origin `http://localhost:5173` in development only | — |

### 2.4 Source layout

```
ml/                              # recommendation service module + ML work
  pyproject.toml                 # makes `recsys` installable: pip install -e ml/
  config/weights.yaml            # weights, N, k, thresholds (FR-E-06)
  recsys/
    config.py                    # load + validate weights.yaml → RecommenderConfig
    features.py                  # StudentFeatures, InternshipFeatures, text builders (fairness whitelist)
    skills.py                    # normalise(), SkillMatcher (resume extraction, alias resolution)
    eligibility.py               # hard filter rules
    embedders.py                 # Embedder protocol, MiniLMEmbedder, TfidfEmbedder
    scorers.py                   # semantic, skill, preference, collaborative scorers
    collaborative.py             # item-item similarity model
    hybrid.py                    # HybridRecommender: recommend(), rank_applicants()
    diversify.py
    explain.py
  data_gen/                      # Phase 4: seeded synthetic generator
  evaluation/                    # Phase 4: metrics, experiments, ablation
  spikes/

backend/
  app/
    main.py                      # app factory, routers, exception handlers, startup (load model + embeddings)
    core/      config.py  security.py  deps.py  errors.py  logging.py
    db/        session.py  base.py
    models/    user.py  reference.py  student.py  recruiter.py  skill.py
               internship.py  application.py  interaction.py  recommendation.py
    schemas/   one module per router
    routers/   auth.py  meta.py  students.py  internships.py  applications.py
               recruiter.py  admin.py  health.py
    services/  auth_service.py  profile_service.py  resume_service.py
               internship_service.py  application_service.py
               recommendation_service.py  skill_service.py
               analytics_service.py  account_service.py
  alembic/                       # migrations
  scripts/   seed.py  create_admin.py
  tests/     unit/  api/

frontend/src/
  api/client.js   context/AuthContext.jsx   routes/ProtectedRoute.jsx
  pages/  (Landing, Login, Register, student/*, recruiter/*, admin/*)
  components/  (RecommendationCard, ScoreBreakdown, SkillChips, StatusBadge,
                Pagination, LoadingState, EmptyState, ErrorState, ...)
```

---

## 3. Class diagrams

### 3.1 Domain model (persistent entities)

This shows the main ORM classes, their key attributes and the domain methods that enforce business rules. Lookup and junction tables appear in the ER diagram (§5) and are left out here to keep the diagram readable.

```mermaid
classDiagram
    class User {
        +int id
        +str email
        +str password_hash
        +str full_name
        +Role role
        +bool is_active
        +datetime created_at
        +verify_password(plain) bool
    }
    class StudentProfile {
        +int user_id
        +str institution
        +int degree_id
        +int branch_id
        +int year_of_study
        +int graduation_year
        +Decimal cgpa
        +WorkMode work_mode
        +int min_stipend
        +int preferred_duration_months
        +date available_from
        +is_scorable() bool
    }
    class RecruiterProfile {
        +int user_id
        +int company_id
        +ApprovalStatus approval_status
        +str rejection_reason
        +can_post() bool
    }
    class Company {
        +int id
        +str name
        +str website
        +str description
    }
    class Skill {
        +int id
        +str name
        +str name_normalised
        +str skill_type
        +bool is_active
    }
    class SkillAlias {
        +int id
        +int skill_id
        +str alias
        +str alias_normalised
    }
    class Resume {
        +int id
        +int student_id
        +str original_filename
        +int size_bytes
    }
    class Internship {
        +int id
        +int posted_by_id
        +str title
        +str description
        +WorkMode work_mode
        +int stipend_monthly
        +int duration_months
        +date deadline
        +Decimal min_cgpa
        +PostingStatus status
        +is_accepting_applications(today) bool
    }
    class InternshipSkill {
        +int internship_id
        +int skill_id
        +Importance importance
    }
    class Application {
        +int id
        +int student_id
        +int internship_id
        +ApplicationStatus status
        +str cover_note
        +transition_to(new_status, actor) void
    }
    class ApplicationStatusHistory {
        +int id
        +ApplicationStatus from_status
        +ApplicationStatus to_status
        +int changed_by_id
        +datetime changed_at
    }
    class Interaction {
        +int id
        +int student_id
        +int internship_id
        +InteractionType type
        +str source
        +datetime created_at
    }
    class RecommendationLog {
        +int id
        +int student_id
        +str model_version
        +bool cold_start
        +int latency_ms
    }
    class RecommendationLogItem {
        +int log_id
        +int rank
        +int internship_id
        +Decimal final_score
        +Decimal semantic
        +Decimal skill
        +Decimal preference
        +Decimal collaborative
    }

    User "1" -- "0..1" StudentProfile
    User "1" -- "0..1" RecruiterProfile
    RecruiterProfile "*" --> "1" Company : works for
    StudentProfile "1" -- "0..1" Resume
    StudentProfile "*" -- "*" Skill : has
    Skill "1" *-- "*" SkillAlias
    RecruiterProfile "1" --> "*" Internship : posts
    Internship "1" *-- "*" InternshipSkill
    InternshipSkill "*" --> "1" Skill
    StudentProfile "1" --> "*" Application
    Internship "1" --> "*" Application
    Application "1" *-- "*" ApplicationStatusHistory
    StudentProfile "1" --> "*" Interaction
    StudentProfile "1" --> "*" RecommendationLog
    RecommendationLog "1" *-- "1..*" RecommendationLogItem
```

### 3.2 Recommendation module (`recsys`)

```mermaid
classDiagram
    class RecommenderConfig {
        +dict weights
        +float required_skill_weight
        +float preferred_skill_weight
        +int cold_start_threshold
        +int top_n
        +int max_per_company
        +dict interaction_weights
        +int cf_neighbours
        +from_yaml(path) RecommenderConfig
        +version_hash() str
    }
    class StudentFeatures {
        +int student_id
        +int degree_id
        +int branch_id
        +int year_of_study
        +float cgpa
        +frozenset skill_ids
        +frozenset interest_category_ids
        +frozenset preferred_city_ids
        +str work_mode
        +int min_stipend
        +int preferred_duration_months
        +frozenset applied_ids
        +frozenset dismissed_ids
        +dict history_weights
    }
    class InternshipFeatures {
        +int internship_id
        +int company_id
        +str title
        +int category_id
        +frozenset required_skill_ids
        +frozenset preferred_skill_ids
        +str work_mode
        +int city_id
        +int stipend_monthly
        +int duration_months
        +date deadline
        +bool is_open
        +frozenset eligible_degree_ids
        +frozenset eligible_branch_ids
        +frozenset eligible_years
        +float min_cgpa
    }
    class Embedder {
        <<interface>>
        +name str
        +encode(texts) ndarray
    }
    class MiniLMEmbedder
    class TfidfEmbedder
    class EligibilityFilter {
        +check(student, internship, today) list~str~
        +filter(student, internships, today) list
    }
    class SemanticScorer {
        +score(profile_vec, internship_matrix) ndarray
    }
    class SkillScorer {
        +score(student, internship) SkillMatch
    }
    class PreferenceScorer {
        +score(student, internship) PreferenceMatch
    }
    class CollaborativeModel {
        +fit(interactions) void
        +score(history_weights, candidate_ids) ndarray
        +built_at datetime
    }
    class HybridRecommender {
        +recommend(student, internships, today) RecommendationResult
        +rank_applicants(internship, students) list
        -effective_weights(student) dict
    }
    class Diversifier {
        +apply(ranked, n, k) list
    }
    class ExplanationBuilder {
        +build(components, weights, skill_match, pref_match) Explanation
    }
    class ScoredInternship {
        +int internship_id
        +float final_score
        +dict components
        +dict contributions
        +Explanation explanation
    }
    class RecommendationResult {
        +list items
        +str reason
        +bool cold_start
        +str model_version
    }

    Embedder <|.. MiniLMEmbedder
    Embedder <|.. TfidfEmbedder
    SemanticScorer --> Embedder
    HybridRecommender --> RecommenderConfig
    HybridRecommender --> EligibilityFilter
    HybridRecommender --> SemanticScorer
    HybridRecommender --> SkillScorer
    HybridRecommender --> PreferenceScorer
    HybridRecommender --> CollaborativeModel
    HybridRecommender --> Diversifier
    HybridRecommender --> ExplanationBuilder
    HybridRecommender ..> StudentFeatures : uses
    HybridRecommender ..> InternshipFeatures : uses
    HybridRecommender ..> RecommendationResult : returns
    RecommendationResult o-- ScoredInternship
```

`StudentFeatures` is the **fairness whitelist**: it is the only student data the recommender ever receives, and it has no field for name, gender, religion, caste or photo. A unit test asserts its exact field list (NFR-11). Profile text for embedding is built only from skills, interests, degree and branch (§7.2), never from free text such as the resume, which could contain a name.

---

## 4. Sequence diagrams

### 4.1 Log in

```mermaid
sequenceDiagram
    actor U as User
    participant FE as React SPA
    participant R as auth router
    participant S as AuthService
    participant L as LoginLimiter
    participant DB as PostgreSQL

    U->>FE: enter email + password
    FE->>R: POST /auth/login
    R->>S: login(email, password)
    S->>L: check(email)
    alt 5 or more failures in 15 min
        L-->>S: blocked
        S-->>R: RateLimited
        R-->>FE: 429 RATE_LIMITED
    else allowed
        S->>DB: SELECT user by email
        DB-->>S: user or none
        alt not found or wrong password
            S->>L: record_failure(email)
            S-->>R: InvalidCredentials
            R-->>FE: 401 INVALID_CREDENTIALS
        else account deactivated
            S-->>R: AccountDeactivated
            R-->>FE: 403 ACCOUNT_DEACTIVATED
        else OK
            S->>L: reset(email)
            S->>S: create JWT (sub, role, exp = now + 60 min)
            S-->>R: token + user
            R-->>FE: 200 access_token, user
            FE->>FE: store token, route to role dashboard
        end
    end
```

When the user is not found, the service still runs a dummy argon2 verification, so the response time does not reveal whether an email is registered.

### 4.2 Upload resume and confirm skills

```mermaid
sequenceDiagram
    actor S as Student
    participant FE as React SPA
    participant R as students router
    participant RS as ResumeService
    participant SM as recsys SkillMatcher
    participant DB as PostgreSQL

    S->>FE: choose PDF
    FE->>R: POST /students/me/resume (multipart)
    R->>RS: upload(student, file)
    RS->>RS: check size ≤ 5 MB, extension, MIME, %PDF header
    alt invalid
        RS-->>R: error
        R-->>FE: 413 / 415
    else valid
        RS->>RS: extract text (pdfplumber)
        alt no text layer or corrupt
            RS-->>R: UnreadablePdf
            R-->>FE: 422 UNREADABLE_PDF
        else text extracted
            RS->>SM: extract_skills(text)
            SM-->>RS: candidate skill ids
            RS->>DB: upsert resumes row and its resume_files row (one transaction)
            RS-->>R: resume metadata + candidate skills
            R-->>FE: 201 resume, extracted_skills
            Note over RS: Text is discarded and never stored or logged (NFR-14)
            FE->>S: editable chip list
            S->>FE: remove / add, then Confirm
            FE->>R: POST /students/me/resume/confirm {skill_ids}
            R->>DB: insert student_skills (source = resume), skip existing
            R-->>FE: 200 updated skills
        end
    end
```

### 4.3 Get recommendations

```mermaid
sequenceDiagram
    actor S as Student
    participant FE as React SPA
    participant R as students router
    participant RS as RecommendationService
    participant DB as PostgreSQL
    participant H as recsys HybridRecommender
    participant E as Embedder
    participant C as Internship vector cache (in memory)

    S->>FE: open Recommendations
    FE->>R: GET /students/me/recommendations?n=10
    R->>RS: recommend(student_id, n)
    RS->>DB: load profile, skills, interests, cities, applied, dismissed, interaction history
    RS->>DB: load open, approved internships with skills and eligibility
    RS->>RS: map rows to StudentFeatures and InternshipFeatures
    RS->>H: recommend(student, internships, today)
    H->>H: profile incomplete? → reason PROFILE_INCOMPLETE
    H->>H: eligibility filter
    H->>E: encode(profile_text)
    E-->>H: 384-d vector
    H->>C: vectors for eligible ids
    C-->>H: matrix
    H->>H: semantic, skill, preference, collaborative scores
    H->>H: effective weights (cold start / not applicable), final score, sort
    H->>H: diversify top N, build explanations
    H-->>RS: RecommendationResult
    RS->>DB: insert recommendation_logs + items
    RS-->>R: result
    R-->>FE: 200 items, reason, cold_start, model_version
    FE->>S: cards with score, reasons, skills, actions
```

### 4.4 Apply, then recruiter updates status

```mermaid
sequenceDiagram
    actor S as Student
    actor RC as Recruiter
    participant API as FastAPI
    participant AS as ApplicationService
    participant DB as PostgreSQL

    S->>API: POST /internships/{id}/applications {cover_note}
    API->>AS: apply(student, internship_id, note)
    AS->>DB: load internship + eligibility rules
    alt closed or past deadline
        AS-->>API: 409 INTERNSHIP_CLOSED
    else ineligible
        AS-->>API: 403 NOT_ELIGIBLE (reasons)
    else
        AS->>DB: INSERT application (status applied) + history + interaction(apply)
        alt unique (student, internship) violated
            DB-->>AS: IntegrityError
            AS-->>API: 409 ALREADY_APPLIED
        else
            AS-->>API: 201 application
        end
    end

    RC->>API: PATCH /recruiter/applications/{id}/status {shortlisted}
    API->>AS: change_status(recruiter, app_id, shortlisted)
    AS->>DB: load application JOIN internship
    alt internship not posted by this recruiter
        AS-->>API: 404 NOT_FOUND
    else transition not allowed
        AS-->>API: 409 INVALID_TRANSITION (allowed list)
    else
        AS->>DB: UPDATE status + INSERT history (one transaction)
        AS-->>API: 200 application
    end
    S->>API: GET /students/me/applications
    API-->>S: status shortlisted, with history
```

The database unique constraint on (student_id, internship_id) is the final guard against duplicates. It also covers a race where two Apply clicks arrive at the same moment, which an application-level check alone would miss.

### 4.5 Posting creation and approval

```mermaid
sequenceDiagram
    actor RC as Recruiter
    actor AD as Admin
    participant API as FastAPI
    participant IS as InternshipService
    participant RS as RecommendationService
    participant DB as PostgreSQL

    RC->>API: POST /recruiter/internships {...}
    API->>API: require role recruiter + approval_status approved
    API->>IS: create(recruiter, data)
    IS->>DB: INSERT internship (pending_approval) + skills + eligibility
    API-->>RC: 201 posting (pending_approval)

    AD->>API: POST /admin/internships/{id}/approve
    API->>IS: approve(admin, id)
    IS->>DB: UPDATE status open, approved_by, approved_at
    IS->>RS: on_internship_changed(id)
    RS->>RS: build text, encode, update in-memory matrix
    RS->>DB: upsert internship_embeddings (text_hash, vector)
    API-->>AD: 200 posting (open)
```

---

## 5. Database design

### 5.1 Table overview

The brief names ten core tables. Normalising them to 3NF (§5.4) needs **16 supporting tables**: lookups, junction tables for multi-valued attributes, and children of the core tables. There are 26 tables in total.

| Group | Tables |
|---|---|
| **Core (from the brief)** | `users`, `student_profiles`, `recruiter_profiles`, `skills`, `student_skills`, `internships`, `internship_skills`, `applications`, `interactions`, `recommendation_logs` |
| Lookup (reference data) | `degrees`, `branches`, `categories`, `cities` |
| Junction (multi-valued attributes) | `student_interests`, `student_preferred_cities`, `internship_eligible_degrees`, `internship_eligible_branches`, `internship_eligible_years` |
| Child / supporting | `companies`, `skill_aliases`, `resumes`, `resume_files`, `internship_embeddings`, `application_status_history`, `saved_internships`, `recommendation_log_items` |

### 5.2 ER diagram

```mermaid
erDiagram
    users ||--o| student_profiles : "is a"
    users ||--o| recruiter_profiles : "is a"
    companies ||--o{ recruiter_profiles : employs
    recruiter_profiles ||--o{ internships : posts

    degrees ||--o{ student_profiles : "studies"
    branches ||--o{ student_profiles : "in"
    student_profiles ||--o{ student_interests : has
    categories ||--o{ student_interests : "chosen as"
    student_profiles ||--o{ student_preferred_cities : prefers
    cities ||--o{ student_preferred_cities : "preferred in"
    student_profiles ||--o| resumes : uploads
    resumes ||--o| resume_files : "stored as"
    student_profiles ||--o{ student_skills : has
    skills ||--o{ student_skills : "held by"
    skills ||--o{ skill_aliases : "known as"

    categories ||--o{ internships : classifies
    cities ||--o{ internships : "located in"
    internships ||--o{ internship_skills : needs
    skills ||--o{ internship_skills : "needed by"
    internships ||--o{ internship_eligible_degrees : allows
    degrees ||--o{ internship_eligible_degrees : "allowed in"
    internships ||--o{ internship_eligible_branches : allows
    branches ||--o{ internship_eligible_branches : "allowed in"
    internships ||--o{ internship_eligible_years : allows
    internships ||--o| internship_embeddings : "embedded as"

    student_profiles ||--o{ applications : submits
    internships ||--o{ applications : receives
    applications ||--|{ application_status_history : records
    student_profiles ||--o{ saved_internships : saves
    internships ||--o{ saved_internships : "saved in"
    student_profiles ||--o{ interactions : performs
    internships ||--o{ interactions : "target of"
    student_profiles ||--o{ recommendation_logs : receives
    recommendation_logs ||--|{ recommendation_log_items : contains
    internships ||--o{ recommendation_log_items : "shown in"

    users {
        bigint id PK
        varchar email UK
        varchar password_hash
        varchar full_name
        varchar role
        boolean is_active
        timestamptz created_at
    }
    student_profiles {
        bigint user_id PK, FK
        varchar institution
        smallint degree_id FK
        smallint branch_id FK
        smallint year_of_study
        smallint graduation_year
        numeric cgpa
        varchar work_mode
        integer min_stipend
        smallint preferred_duration_months
        date available_from
    }
    recruiter_profiles {
        bigint user_id PK, FK
        bigint company_id FK
        varchar job_title
        varchar approval_status
        varchar rejection_reason
        bigint reviewed_by FK
        timestamptz reviewed_at
    }
    companies {
        bigint id PK
        varchar name UK
        varchar website
        text description
    }
    skills {
        bigint id PK
        varchar name UK
        varchar name_normalised UK
        varchar skill_type
        boolean is_active
    }
    skill_aliases {
        bigint id PK
        bigint skill_id FK
        varchar alias
        varchar alias_normalised UK
    }
    student_skills {
        bigint student_id PK, FK
        bigint skill_id PK, FK
        varchar proficiency
        varchar source
    }
    resumes {
        bigint id PK
        bigint student_id FK, UK
        varchar original_filename
        integer size_bytes
        smallint page_count
    }
    resume_files {
        bigint resume_id PK, FK
        bytea content
    }
    degrees {
        smallint id PK
        varchar name UK
    }
    branches {
        smallint id PK
        varchar name UK
    }
    categories {
        smallint id PK
        varchar name UK
    }
    cities {
        integer id PK
        varchar name
        varchar state
    }
    student_interests {
        bigint student_id PK, FK
        smallint category_id PK, FK
    }
    student_preferred_cities {
        bigint student_id PK, FK
        integer city_id PK, FK
    }
    internships {
        bigint id PK
        bigint posted_by_id FK
        varchar title
        text description
        smallint category_id FK
        varchar work_mode
        integer city_id FK
        integer stipend_monthly
        smallint duration_months
        smallint openings
        date start_date
        date deadline
        numeric min_cgpa
        varchar status
        varchar rejection_reason
        bigint approved_by FK
        timestamptz approved_at
    }
    internship_skills {
        bigint internship_id PK, FK
        bigint skill_id PK, FK
        varchar importance
    }
    internship_eligible_degrees {
        bigint internship_id PK, FK
        smallint degree_id PK, FK
    }
    internship_eligible_branches {
        bigint internship_id PK, FK
        smallint branch_id PK, FK
    }
    internship_eligible_years {
        bigint internship_id PK, FK
        smallint year PK
    }
    internship_embeddings {
        bigint internship_id PK, FK
        varchar model_name
        char text_hash
        bytea vector
    }
    applications {
        bigint id PK
        bigint student_id FK
        bigint internship_id FK
        varchar status
        varchar cover_note
        timestamptz applied_at
    }
    application_status_history {
        bigint id PK
        bigint application_id FK
        varchar from_status
        varchar to_status
        bigint changed_by FK
        varchar note
        timestamptz changed_at
    }
    saved_internships {
        bigint student_id PK, FK
        bigint internship_id PK, FK
        timestamptz saved_at
    }
    interactions {
        bigint id PK
        bigint student_id FK
        bigint internship_id FK
        varchar type
        varchar source
        timestamptz created_at
    }
    recommendation_logs {
        bigint id PK
        bigint student_id FK
        varchar model_version
        boolean cold_start
        integer candidate_count
        integer latency_ms
        varchar reason
        timestamptz created_at
    }
    recommendation_log_items {
        bigint log_id PK, FK
        smallint rank PK
        bigint internship_id FK
        numeric final_score
        numeric semantic
        numeric skill
        numeric preference
        numeric collaborative
    }
```

### 5.3 Data dictionary

Conventions: every table has `created_at TIMESTAMPTZ NOT NULL DEFAULT now()`, and mutable tables also have `updated_at TIMESTAMPTZ`. These are not repeated below unless they carry meaning. Enumerations are `VARCHAR` with a `CHECK` constraint rather than PostgreSQL `ENUM` types, because adding a value to a check constraint is a simple Alembic migration. "Cascade" means `ON DELETE CASCADE`.

#### users
| Column | Type | Constraints | Description |
|---|---|---|---|
| id | BIGSERIAL | PK | |
| email | VARCHAR(255) | NOT NULL, UNIQUE | Stored lower-cased |
| password_hash | VARCHAR(255) | NOT NULL | argon2id encoded hash (NFR-04) |
| full_name | VARCHAR(100) | NOT NULL | Display only; never a ranking input (NFR-11) |
| role | VARCHAR(10) | NOT NULL, CHECK IN ('student','recruiter','admin') | |
| is_active | BOOLEAN | NOT NULL DEFAULT TRUE | FALSE = deactivated by an admin (FR-A-04) |

#### degrees · branches · categories
| Column | Type | Constraints | Description |
|---|---|---|---|
| id | SMALLSERIAL | PK | |
| name | VARCHAR(80) | NOT NULL, UNIQUE | e.g. "B.Tech" · "Computer Science" · "Web Development" |

Seeded by migration; changed only through migrations (assumption A5).

#### cities
| Column | Type | Constraints | Description |
|---|---|---|---|
| id | SERIAL | PK | |
| name | VARCHAR(80) | NOT NULL | e.g. "Pune" |
| state | VARCHAR(60) | NOT NULL | e.g. "Maharashtra"; UNIQUE(name, state) |

#### student_profiles
| Column | Type | Constraints | Description |
|---|---|---|---|
| user_id | BIGINT | PK, FK → users.id, cascade | One-to-one with a student user; created at registration |
| institution | VARCHAR(150) | NULL | |
| degree_id | SMALLINT | NULL, FK → degrees.id | |
| branch_id | SMALLINT | NULL, FK → branches.id | |
| year_of_study | SMALLINT | NULL, CHECK 1–5 | |
| graduation_year | SMALLINT | NULL, CHECK 2000–2100 | |
| cgpa | NUMERIC(4,2) | NULL, CHECK 0.00–10.00 | BR-08 |
| work_mode | VARCHAR(8) | NOT NULL DEFAULT 'any', CHECK IN ('onsite','remote','hybrid','any') | Preference |
| min_stipend | INTEGER | NULL, CHECK ≥ 0 | ₹ per month; NULL = no preference |
| preferred_duration_months | SMALLINT | NULL, CHECK 1–12 | NULL = no preference |
| available_from | DATE | NULL | Earliest start date |

#### student_interests · student_preferred_cities
| Column | Type | Constraints | Description |
|---|---|---|---|
| student_id | BIGINT | PK (composite), FK → student_profiles.user_id, cascade | |
| category_id / city_id | SMALLINT / INTEGER | PK (composite), FK → categories / cities | |

#### student_skills
| Column | Type | Constraints | Description |
|---|---|---|---|
| student_id | BIGINT | PK (composite), FK → student_profiles.user_id, cascade | |
| skill_id | BIGINT | PK (composite), FK → skills.id, restrict | Merges re-point rows before a skill is removed |
| proficiency | VARCHAR(12) | NULL, CHECK IN ('beginner','intermediate','advanced') | Optional; **not used in scoring in v1** |
| source | VARCHAR(6) | NOT NULL, CHECK IN ('manual','resume') | Provenance, for parser evaluation |

#### resumes
| Column | Type | Constraints | Description |
|---|---|---|---|
| id | BIGSERIAL | PK | |
| student_id | BIGINT | NOT NULL, UNIQUE, FK → student_profiles.user_id, cascade | One current resume per student |
| original_filename | VARCHAR(255) | NOT NULL | Shown to the user; sanitised |
| size_bytes | INTEGER | NOT NULL, CHECK 1 – 5,242,880 | NFR-08 |
| page_count | SMALLINT | NOT NULL | |

Resume **text is not stored** (data minimisation, NFR-14).

#### resume_files
| Column | Type | Constraints | Description |
|---|---|---|---|
| resume_id | BIGINT | PK, FK → resumes.id, cascade | One file per resume; separate from `resumes` so that reading a profile never loads the PDF |
| content | BYTEA | NOT NULL, CHECK 1 – 5,242,880 bytes | The PDF as uploaded |

#### companies
| Column | Type | Constraints | Description |
|---|---|---|---|
| id | BIGSERIAL | PK | |
| name | VARCHAR(150) | NOT NULL, UNIQUE | |
| website | VARCHAR(255) | NULL | Validated URL |
| description | TEXT | NULL | ≤ 2,000 characters (schema-enforced) |

#### recruiter_profiles
| Column | Type | Constraints | Description |
|---|---|---|---|
| user_id | BIGINT | PK, FK → users.id, cascade | |
| company_id | BIGINT | NOT NULL, FK → companies.id, restrict | |
| job_title | VARCHAR(100) | NULL | |
| approval_status | VARCHAR(8) | NOT NULL DEFAULT 'pending', CHECK IN ('pending','approved','rejected') | The "deactivated" state in SRS §3.6 is `users.is_active = FALSE` |
| rejection_reason | VARCHAR(500) | NULL | |
| reviewed_by | BIGINT | NULL, FK → users.id, set null | Admin who decided |
| reviewed_at | TIMESTAMPTZ | NULL | |

#### skills
| Column | Type | Constraints | Description |
|---|---|---|---|
| id | BIGSERIAL | PK | |
| name | VARCHAR(80) | NOT NULL, UNIQUE | Canonical display name, e.g. "React" |
| name_normalised | VARCHAR(80) | NOT NULL, UNIQUE | `normalise(name)` (§7.7), e.g. "react" |
| skill_type | VARCHAR(20) | NOT NULL, CHECK IN ('language','framework','library','tool','platform','concept','soft') | Used for grouping in the UI |
| case_sensitive | BOOLEAN | NOT NULL DEFAULT FALSE | Match case-sensitively in resume text ("C", "R", "Go"; §7.7). Added in Phase 5 |
| is_active | BOOLEAN | NOT NULL DEFAULT TRUE | Inactive skills cannot be newly added but remain on existing records |

#### skill_aliases
| Column | Type | Constraints | Description |
|---|---|---|---|
| id | BIGSERIAL | PK | |
| skill_id | BIGINT | NOT NULL, FK → skills.id, cascade | |
| alias | VARCHAR(80) | NOT NULL | e.g. "ReactJS" |
| alias | (index) | UNIQUE on `lower(alias)` | Phase 5: case-insensitive uniqueness of the surface form |
| alias_normalised | VARCHAR(80) | NOT NULL, indexed | Spacing variants of the same skill may share a key; the service rejects a key that belongs to a **different** skill (§10.2) |

#### internships
| Column | Type | Constraints | Description |
|---|---|---|---|
| id | BIGSERIAL | PK | |
| posted_by_id | BIGINT | NOT NULL, FK → recruiter_profiles.user_id, restrict | Owner; the company is derived through the recruiter (§5.4) |
| title | VARCHAR(150) | NOT NULL | |
| description | TEXT | NOT NULL | 50–5,000 characters (schema-enforced) |
| category_id | SMALLINT | NOT NULL, FK → categories.id | |
| work_mode | VARCHAR(8) | NOT NULL, CHECK IN ('onsite','remote','hybrid') | |
| city_id | INTEGER | NULL, FK → cities.id; CHECK (work_mode = 'remote' OR city_id IS NOT NULL) | |
| stipend_monthly | INTEGER | NOT NULL, CHECK ≥ 0 | ₹; 0 = unpaid |
| duration_months | SMALLINT | NOT NULL, CHECK 1–12 | |
| openings | SMALLINT | NOT NULL DEFAULT 1, CHECK ≥ 1 | |
| start_date | DATE | NOT NULL | |
| deadline | DATE | NOT NULL | Must be in the future on create (service check) |
| min_cgpa | NUMERIC(4,2) | NULL, CHECK 0.00–10.00 | NULL = no minimum |
| status | VARCHAR(16) | NOT NULL DEFAULT 'pending_approval', CHECK IN ('pending_approval','open','rejected','closed') | Past-deadline postings are treated as closed by every query (§9.5) |
| rejection_reason | VARCHAR(500) | NULL | |
| approved_by | BIGINT | NULL, FK → users.id, set null | |
| approved_at | TIMESTAMPTZ | NULL | |

#### internship_skills
| Column | Type | Constraints | Description |
|---|---|---|---|
| internship_id | BIGINT | PK (composite), FK → internships.id, cascade | |
| skill_id | BIGINT | PK (composite), FK → skills.id, restrict | |
| importance | VARCHAR(9) | NOT NULL, CHECK IN ('required','preferred') | At least one 'required' row per internship (service check) |

#### internship_eligible_degrees · internship_eligible_branches · internship_eligible_years
| Column | Type | Constraints | Description |
|---|---|---|---|
| internship_id | BIGINT | PK (composite), FK → internships.id, cascade | |
| degree_id / branch_id / year | SMALLINT | PK (composite); FK → degrees / branches; year CHECK 1–5 | **No rows = no restriction** on that criterion |

#### internship_embeddings
| Column | Type | Constraints | Description |
|---|---|---|---|
| internship_id | BIGINT | PK, FK → internships.id, cascade | |
| model_name | VARCHAR(100) | NOT NULL | e.g. `all-MiniLM-L6-v2` |
| text_hash | CHAR(64) | NOT NULL | SHA-256 of the embedded text; recompute when it changes |
| vector | BYTEA | NOT NULL | 384 × float32 = 1,536 bytes |

This is a persistent cache. It can always be rebuilt from `internships`.

#### applications
| Column | Type | Constraints | Description |
|---|---|---|---|
| id | BIGSERIAL | PK | |
| student_id | BIGINT | NOT NULL, FK → student_profiles.user_id, cascade | Cascade implements OI-2 |
| internship_id | BIGINT | NOT NULL, FK → internships.id, restrict | |
| status | VARCHAR(12) | NOT NULL DEFAULT 'applied', CHECK IN ('applied','under_review','shortlisted','selected','rejected','withdrawn') | Transitions are enforced in the service (§9.4) |
| cover_note | VARCHAR(1000) | NULL | |
| applied_at | TIMESTAMPTZ | NOT NULL DEFAULT now() | |
| — | — | UNIQUE (student_id, internship_id) | BR-01 |

#### application_status_history
| Column | Type | Constraints | Description |
|---|---|---|---|
| id | BIGSERIAL | PK | |
| application_id | BIGINT | NOT NULL, FK → applications.id, cascade | |
| from_status | VARCHAR(12) | NULL | NULL for the first entry |
| to_status | VARCHAR(12) | NOT NULL | |
| changed_by | BIGINT | NULL, FK → users.id, set null | Student or recruiter |
| note | VARCHAR(500) | NULL | |
| changed_at | TIMESTAMPTZ | NOT NULL DEFAULT now() | |

#### saved_internships
| Column | Type | Constraints | Description |
|---|---|---|---|
| student_id | BIGINT | PK (composite), FK → student_profiles.user_id, cascade | |
| internship_id | BIGINT | PK (composite), FK → internships.id, cascade | The composite key makes saving idempotent (FR-S-12) |
| saved_at | TIMESTAMPTZ | NOT NULL DEFAULT now() | |

#### interactions
| Column | Type | Constraints | Description |
|---|---|---|---|
| id | BIGSERIAL | PK | |
| student_id | BIGINT | NOT NULL, FK → student_profiles.user_id, cascade | |
| internship_id | BIGINT | NOT NULL, FK → internships.id, cascade | |
| type | VARCHAR(8) | NOT NULL, CHECK IN ('view','save','apply','dismiss') | |
| source | VARCHAR(16) | NOT NULL DEFAULT 'direct', CHECK IN ('recommendation','search','saved','direct') | Where the action started; used for conversion analytics |
| created_at | TIMESTAMPTZ | NOT NULL DEFAULT now() | |

An append-only event log. Saved **state** lives in `saved_internships`; this table records **events**. A dismissal is permanent in v1, so "dismissed" is `EXISTS (interaction type = 'dismiss')`.

#### recommendation_logs
| Column | Type | Constraints | Description |
|---|---|---|---|
| id | BIGSERIAL | PK | |
| student_id | BIGINT | NOT NULL, FK → student_profiles.user_id, cascade | |
| model_version | VARCHAR(100) | NOT NULL | e.g. `hybrid-1.0/minilm/w:3fa2c1` (§7.9) |
| cold_start | BOOLEAN | NOT NULL | |
| candidate_count | INTEGER | NOT NULL | Internships left after filtering |
| latency_ms | INTEGER | NOT NULL | Server-side time; evidence for NFR-01 |
| reason | VARCHAR(32) | NULL | Empty-result reason code |

#### recommendation_log_items
| Column | Type | Constraints | Description |
|---|---|---|---|
| log_id | BIGINT | PK (composite), FK → recommendation_logs.id, cascade | |
| rank | SMALLINT | PK (composite), CHECK ≥ 1 | |
| internship_id | BIGINT | NOT NULL, FK → internships.id, cascade | |
| final_score | NUMERIC(5,4) | NOT NULL, CHECK 0–1 | |
| semantic, skill, preference | NUMERIC(5,4) | NULL, CHECK 0–1 | NULL = component not applicable |
| collaborative | NUMERIC(5,4) | NULL, CHECK 0–1 | NULL when cold start |

### 5.4 Normalisation to 3NF

| Normal form | Rule | How this schema satisfies it |
|---|---|---|
| **1NF** | Atomic values; no repeating groups | Every multi-valued attribute has its own table: a student's skills, interests and preferred cities; an internship's skills and eligible degrees, branches and years; a skill's aliases; a log's items. No arrays, comma-separated lists or JSON columns are used for queried data. |
| **2NF** | 1NF + no non-key attribute depends on only *part* of a composite key | The composite-key tables carry only attributes that depend on the **whole** key: `student_skills.proficiency` (this student, this skill), `internship_skills.importance` (this internship, this skill), `saved_internships.saved_at`. The other junction tables have no non-key attributes. |
| **3NF** | 2NF + no transitive dependency (non-key → non-key) | (1) **Company** details depend on the company, not on the recruiter, so they move from `recruiter_profiles` to `companies`, and several recruiters can share one company without duplicated data. (2) An **internship's company** is *derived* through `posted_by_id → recruiter_profiles.company_id` instead of being stored on the internship, because storing it would be a transitive dependency. (3) **City → state** is held in `cities`, not repeated per row. (4) Degree, branch and category names are held once in lookup tables. |

**Deliberate exceptions** (justified, not accidental):

| Where | What | Why it's acceptable |
|---|---|---|
| `recommendation_log_items.final_score` | Derivable from the components × weights | Logs are **historical snapshots**: weights change between versions, so recomputing later would give different numbers. An audit log should record what the user actually saw. |
| `internship_embeddings` | Derived from internship text | A **cache**: it can be rebuilt, and `text_hash` detects stale rows. |
| `interactions` rows of type `apply` | Overlap with `applications` | Different facts: an event (with source and time, for the collaborative model) versus a business object with a lifecycle. |

### 5.5 Indexes

Primary keys and unique constraints create indexes automatically. These extra indexes support the main query paths (NFR-02):

| Index | Supports |
|---|---|
| `internships (status, deadline)` | Candidate loading for recommendations and search |
| `internships (posted_by_id)` | Recruiter's postings |
| `internships (category_id)`, `internships (city_id)` | Search filters |
| `internship_skills (skill_id)` | Search by skill; skill merge |
| `student_skills (skill_id)` | Skill merge; demand analytics |
| `applications (internship_id, status)` | Applicant lists and counts |
| `interactions (student_id, created_at)` | Student history, cold-start count |
| `interactions (internship_id)` | Collaborative model build |
| `interactions (student_id, internship_id, type, created_at)` | View rate-limit check (FR-E-08) |
| `recommendation_logs (student_id, created_at)` | Analytics |

At 1,000 internships, keyword search uses `ILIKE` on title and description. PostgreSQL full-text search (a `tsvector` with a GIN index) is noted as future scope.

### 5.6 Deletion behaviour (NFR-12)

Deleting a `users` row of a student cascades to `student_profiles` → `student_skills`, `student_interests`, `student_preferred_cities`, `resumes` (→ `resume_files`), `applications` (→ `application_status_history`), `saved_internships`, `interactions`, `recommendation_logs` (→ items). This cascade is the database-level guarantee behind OI-2; an API test asserts that no rows remain.

---

## 6. REST API specification

### 6.1 Conventions

| Topic | Rule |
|---|---|
| Base path | `/api/v1`; all paths below are relative to it |
| Format | JSON request and response bodies (UTF-8); resume upload uses `multipart/form-data` |
| Auth | `Authorization: Bearer <JWT>`. The JWT carries `sub` (user ID), `role` and `exp`. Every request re-reads the user, so a deactivated user is rejected immediately (FR-A-04). |
| Roles | **Public** = no token; **Any** = any authenticated user; **Student**, **Recruiter** (★ = must also be approved), **Admin** |
| Ownership | A resource owned by someone else returns **404**, not 403, so its existence isn't revealed (NFR-06). A wrong role returns **403**. |
| Pagination | Query `page` (≥ 1, default 1) and `size` (1–100, default 20). Response: `{"items": [...], "total": n, "page": p, "size": s}`, written as `Page[T]` below |
| Timestamps | ISO 8601 in UTC, e.g. `2027-01-20T10:15:00Z`; dates as `YYYY-MM-DD` |
| Money | Integer rupees per month |
| Errors | Always `{"error": {"code": "...", "message": "...", "details": ...}}` (NFR-20) |
| Docs | OpenAPI generated by FastAPI at `/docs` and `/openapi.json` |

### 6.2 Error codes

| HTTP | Code | When |
|---|---|---|
| 401 | `UNAUTHENTICATED` | Missing, expired or tampered token |
| 401 | `INVALID_CREDENTIALS` | Wrong email or password (one generic message) |
| 403 | `FORBIDDEN` | Wrong role |
| 403 | `ACCOUNT_DEACTIVATED` | Login or request by a deactivated user |
| 403 | `RECRUITER_NOT_APPROVED` | A pending or rejected recruiter calls a ★ endpoint |
| 403 | `NOT_ELIGIBLE` | Apply when ineligible; `details` lists the failing rules |
| 404 | `NOT_FOUND` | Missing resource, or someone else's |
| 409 | `EMAIL_EXISTS` | Registration with a used email |
| 409 | `ALREADY_APPLIED` | BR-01 |
| 409 | `INTERNSHIP_CLOSED` | Apply to a closed or past-deadline posting |
| 409 | `EXTERNAL_POSTING` | Apply, on this site, to an imported posting (apply on the company's site instead) |
| 409 | `INVALID_TRANSITION` | Status change not allowed; `details.allowed` lists the valid targets |
| 409 | `SKILL_CONFLICT` | Alias or name already used, or merge into self |
| 413 | `FILE_TOO_LARGE` | Upload > 5 MB |
| 415 | `UNSUPPORTED_MEDIA_TYPE` | Not a PDF (extension, MIME or magic bytes) |
| 400 | `INVALID_RESET_TOKEN` | Password-reset link unknown, expired or already used (one message for all three) |
| 422 | `VALIDATION_ERROR` | Schema validation failed; `details` lists the field errors |
| 422 | `UNREADABLE_PDF` | Corrupt PDF or no text layer |
| 503 | `SERVICE_UNAVAILABLE` | The database is unreachable or too slow; the client may try again (§10.2) |
| 429 | `RATE_LIMITED` | Login throttling (NFR-09) |
| 500 | `INTERNAL_ERROR` | Unexpected error; no stack trace in the response; logged with a request ID |

### 6.3 Shared schemas

```text
UserOut            { id, email, full_name, role, is_active, approval_status? }    # approval_status for recruiters only
SkillOut           { id, name, skill_type }
RefItem            { id, name }                                                    # degree / branch / category
CityOut            { id, name, state }
ProfileOut         { institution, degree: RefItem?, branch: RefItem?, year_of_study, graduation_year, cgpa,
                     skills: [ { skill: SkillOut, proficiency, source } ],
                     interests: [RefItem], preferred_cities: [CityOut],
                     work_mode, min_stipend, preferred_duration_months, available_from,
                     resume: ResumeOut?, completeness: { has_skills, has_interests, has_education } }
ResumeOut          { original_filename, size_bytes, page_count, uploaded_at }
InternshipSummary  { id, title, company: { id, name }, category: RefItem, work_mode, city: CityOut?,
                     stipend_monthly, duration_months, deadline, required_skills: [SkillOut] }
InternshipDetail   InternshipSummary + { description, preferred_skills: [SkillOut], openings, start_date,
                     min_cgpa, eligible_degrees: [RefItem], eligible_branches: [RefItem], eligible_years: [int] }
Eligibility        { eligible: bool, reasons: [ { rule, message } ] }      # rule ∈ DEGREE, BRANCH, YEAR, CGPA, CLOSED, DEADLINE, APPLIED, DISMISSED
StudentListing     InternshipSummary + { eligibility: Eligibility, saved: bool, applied: bool }
SkillGap           { matched_required: [SkillOut], missing_required: [SkillOut],
                     matched_preferred: [SkillOut], missing_preferred: [SkillOut] }
Explanation        { reasons: [ { component, text, value } ],          # sorted by contribution, highest first
                     matched_skills: [SkillOut], missing_skills: [SkillOut],
                     matched_preferences: [ { type, text } ],          # type ∈ CITY, WORK_MODE, STIPEND, DURATION
                     components: { semantic, skill, preference, collaborative },     # each 0–1 or null
                     weights:    { semantic, skill, preference, collaborative },     # effective weights used
                     contributions: { semantic, skill, preference, collaborative } } # weight × component
RecommendationOut  { rank, score, score_percent, internship: InternshipSummary, explanation: Explanation, saved }
ApplicationOut     { id, internship: InternshipSummary, status, cover_note, applied_at,
                     history: [ { from_status, to_status, changed_at, note } ] }
ApplicantOut       { application_id, status, applied_at, student: { id, full_name, email, institution, degree,
                     branch, year_of_study, cgpa }, match: { score, score_percent, components, contributions,
                     matched_skills, missing_skills } }
```

The applicant's name and email are shown to the recruiter **for contact purposes only**. They are never passed to the scoring code (NFR-11).

### 6.4 Endpoints

#### Health and reference data
| Method | Path | Role | Request | Response | Errors |
|---|---|---|---|---|---|
| GET | `/health` | Public | — | 200 `{status, db, model, version}` (`model` = `minilm` or `tfidf-fallback`) | — |
| GET | `/meta/options` | Public | — | 200 `{degrees: [RefItem], branches: [RefItem], categories: [RefItem], cities: [CityOut], work_modes: [str]}` | — |
| GET | `/skills` | Any | `?q=` (matches names **and** aliases), `page`, `size` | 200 `Page[SkillOut]`; only active skills | 422 |

#### Authentication
| Method | Path | Role | Request | Response | Errors |
|---|---|---|---|---|---|
| POST | `/auth/register` | Public | `{role: "student" \| "recruiter", full_name, email, password (8–128), company?: {name, website?, description?}, job_title?}`; `company` is required when role = recruiter | 201 `UserOut` | 409 `EMAIL_EXISTS`, 422 (includes role = admin, BR-07) |
| POST | `/auth/login` | Public | `{email, password}` | 200 `{access_token, token_type: "bearer", expires_in, user: UserOut}` | 401 `INVALID_CREDENTIALS`, 403 `ACCOUNT_DEACTIVATED`, 429 |
| POST | `/auth/forgot-password` | Public | `{email}` | 202 `{message}` (same text whether or not the account exists) | 422 |
| POST | `/auth/reset-password` | Public | `{token, password (8–128)}` | 200 `{message}` | 400 `INVALID_RESET_TOKEN`, 422 |
| GET | `/auth/me` | Any | — | 200 `UserOut` | 401 |

Logout is client-side: the SPA discards the token. JWTs are stateless and short-lived (60 minutes).

#### Student profile and resume
| Method | Path | Role | Request | Response | Errors |
|---|---|---|---|---|---|
| GET | `/students/me/profile` | Student | — | 200 `ProfileOut` | 401, 403 |
| PUT | `/students/me/profile` | Student | `{institution?, degree_id?, branch_id?, year_of_study?, graduation_year?, cgpa?}` | 200 `ProfileOut` | 422 |
| PUT | `/students/me/skills` | Student | `{skills: [{skill_id, proficiency?}]}`, which **replaces** the set | 200 `ProfileOut` | 422 (unknown or inactive skill, duplicates) |
| PUT | `/students/me/preferences` | Student | `{interest_category_ids: [], preferred_city_ids: [], work_mode, min_stipend?, preferred_duration_months?, available_from?}` | 200 `ProfileOut` | 422 |
| POST | `/students/me/resume` | Student | multipart `file` | 201 `{resume: ResumeOut, extracted_skills: [SkillOut]}`; skills are **not** saved yet (BR-06) | 413, 415, 422 `UNREADABLE_PDF` |
| GET | `/students/me/resume` | Student | — | 200 `ResumeOut` | 404 |
| GET | `/students/me/resume/file` | Student | — | 200 `application/pdf` (attachment) | 404 |
| POST | `/students/me/resume/confirm` | Student | `{skill_ids: []}` | 200 `ProfileOut`; confirmed skills are **added** with source = resume, and existing skills are kept | 422 |
| DELETE | `/students/me/resume` | Student | — | 204 | 404 |
| POST | `/students/me/delete-account` | Student | `{password}` | 204 | 401 `INVALID_CREDENTIALS` |

`delete-account` is a POST with a body, not a DELETE, because it needs the password as confirmation and some HTTP clients drop DELETE bodies.

#### Recommendations and skill gap
| Method | Path | Role | Request | Response | Errors |
|---|---|---|---|---|---|
| GET | `/students/me/recommendations` | Student | `?n=` (1–50, default from config = 10) | 200 `{items: [RecommendationOut], reason: null \| "PROFILE_INCOMPLETE" \| "NO_ELIGIBLE_INTERNSHIPS", cold_start, model_version, generated_at}` | 422 |
| GET | `/students/me/skill-gap` | Student | `?n=` (default 10) | 200 `{based_on: n, skills: [{skill: SkillOut, needed_by: int, required_in: int}]}`, sorted by `needed_by` | 422 |

#### Internships (student view)
| Method | Path | Role | Request | Response | Errors |
|---|---|---|---|---|---|
| GET | `/internships` | Student | `?q, category_id, city_id, work_mode, min_stipend, max_duration, skill_id, eligible_only (default false), sort (newest \| deadline \| stipend), page, size` | 200 `Page[StudentListing]`; only approved, open, before-deadline postings | 422 |
| GET | `/internships/{id}` | Student | `?source=` (recommendation \| search \| saved \| direct) | 200 `InternshipDetail + {eligibility, saved, applied, application_id?, explanation?}`; records a `view` interaction (≤ 1 per hour) | 404 |
| GET | `/internships/{id}/skill-gap` | Student | — | 200 `SkillGap` | 404 |
| PUT | `/internships/{id}/save` | Student | `?source=` | 204 (idempotent); records a `save` interaction the first time | 404 |
| DELETE | `/internships/{id}/save` | Student | — | 204 (idempotent) | 404 |
| GET | `/students/me/saved` | Student | `page, size` | 200 `Page[StudentListing]` | — |
| POST | `/internships/{id}/dismiss` | Student | `{reason?}`, `?source=` | 204; records a `dismiss` interaction | 404 |

#### Applications (student)
| Method | Path | Role | Request | Response | Errors |
|---|---|---|---|---|---|
| POST | `/internships/{id}/applications` | Student | `{cover_note? (≤ 1000)}`, `?source=` | 201 `ApplicationOut` | 403 `NOT_ELIGIBLE`, 404, 409 `ALREADY_APPLIED`, 409 `INTERNSHIP_CLOSED`, 422 |
| GET | `/students/me/applications` | Student | `?status, page, size` | 200 `Page[ApplicationOut]` | — |
| POST | `/applications/{id}/withdraw` | Student (owner) | — | 200 `ApplicationOut` | 404, 409 `INVALID_TRANSITION` |

#### Recruiter
| Method | Path | Role | Request | Response | Errors |
|---|---|---|---|---|---|
| GET | `/recruiters/me` | Recruiter | — | 200 `{user: UserOut, company: {id, name, website, description}, job_title, approval_status, rejection_reason}` | — |
| PUT | `/recruiters/me` | Recruiter | `{job_title?, company: {website?, description?}}`; the company **name** can only be changed by an admin | 200 as above | 422 |
| GET | `/recruiter/internships` | Recruiter ★ | `?status, page, size` | 200 `Page[InternshipSummary + {status, rejection_reason, applicant_counts: {total, by_status}}]` | 403 |
| POST | `/recruiter/internships` | Recruiter ★ | `InternshipCreate {title, description, category_id, work_mode, city_id?, stipend_monthly, duration_months, openings, start_date, deadline, min_cgpa?, required_skill_ids: [≥1], preferred_skill_ids: [], eligible_degree_ids: [], eligible_branch_ids: [], eligible_years: []}` | 201 `InternshipDetail + {status: "pending_approval"}` | 403, 422 |
| GET | `/recruiter/internships/{id}` | Recruiter ★ (owner) | — | 200 `InternshipDetail + {status, rejection_reason}` | 404 |
| PATCH | `/recruiter/internships/{id}` | Recruiter ★ (owner) | Any subset of `InternshipCreate`. On a *rejected* posting this resubmits it → `pending_approval`; an *open* posting stays open (OI-3) | 200 as above | 404, 409 (closed posting), 422 |
| POST | `/recruiter/internships/{id}/close` | Recruiter ★ (owner) | — | 200 `{status: "closed"}` | 404, 409 (already closed) |
| GET | `/recruiter/internships/{id}/applicants` | Recruiter ★ (owner) | `?status, sort (match \| applied_at, default match), page, size` | 200 `Page[ApplicantOut]` | 404 |
| GET | `/recruiter/applications/{id}` | Recruiter ★ (owner) | — | 200 `ApplicantOut + {cover_note, skills: [SkillOut], history}` | 404 |
| GET | `/recruiter/applications/{id}/resume` | Recruiter ★ (owner) | — | 200 `application/pdf` | 404 (also when the student has no resume) |
| PATCH | `/recruiter/applications/{id}/status` | Recruiter ★ (owner) | `{status, note?}` | 200 `ApplicantOut` | 404, 409 `INVALID_TRANSITION`, 422 |

#### Admin
| Method | Path | Role | Request | Response | Errors |
|---|---|---|---|---|---|
| GET | `/admin/recruiters` | Admin | `?status (default pending), page, size` | 200 `Page[{user: UserOut, company, job_title, approval_status, created_at}]` | — |
| POST | `/admin/recruiters/{id}/approve` | Admin | — | 200 recruiter | 404, 409 (not pending) |
| POST | `/admin/recruiters/{id}/reject` | Admin | `{reason?}` | 200 recruiter | 404, 409 |
| GET | `/admin/internships` | Admin | `?status (default pending_approval), page, size` | 200 `Page[InternshipDetail + {status, company, posted_by}]` | — |
| POST | `/admin/internships/{id}/approve` | Admin | — | 200 `{status: "open"}`; triggers embedding (§4.5) | 404, 409 (not pending) |
| POST | `/admin/internships/{id}/reject` | Admin | `{reason}` (required) | 200 `{status: "rejected"}` | 404, 409, 422 |
| POST | `/admin/internships/{id}/unpublish` | Admin | `{reason?}` | 200 `{status: "closed"}` | 404, 409 (not open) |
| GET | `/admin/users` | Admin | `?role, is_active, q (name/email), page, size` | 200 `Page[UserOut + {created_at}]` | — |
| PATCH | `/admin/users/{id}` | Admin | `{is_active}` | 200 `UserOut` | 404; 409 if an admin deactivates themselves |
| GET | `/admin/skills` | Admin | `?q, is_active, page, size` | 200 `Page[SkillOut + {aliases: [{id, alias}], is_active, usage: {students, internships}}]` | — |
| POST | `/admin/skills` | Admin | `{name, skill_type, aliases: []}` | 201 skill | 409 `SKILL_CONFLICT`, 422 |
| PATCH | `/admin/skills/{id}` | Admin | `{name?, skill_type?, is_active?}` | 200 skill | 404, 409 |
| POST | `/admin/skills/{id}/aliases` | Admin | `{alias}` | 201 `{id, alias}` | 404, 409 |
| DELETE | `/admin/skills/{id}/aliases/{alias_id}` | Admin | — | 204 | 404 |
| POST | `/admin/skills/{id}/merge` | Admin | `{into_skill_id}`: `{id}` is merged **into** the target, then removed | 200 target skill | 404, 409 (into self) |
| GET | `/admin/performance` | Admin | — | 200 `{since, samples_per_route, min_samples, routes: [{method, route, requests, server_errors, p50_ms, p95_ms, target_ms, within_target}]}` (added 1 Jan 2027, §10.2) | — |
| GET | `/admin/analytics` | Admin | — | 200 `{users: {by_role, by_status}, internships: {by_status}, applications: {by_status}, top_demanded_skills: [{skill, internships}], recommendations: {lists_served, items_shown, applications_from_recommendations, conversion_rate}}` | — |

**Endpoint count:** 3 health/reference + 3 auth + 10 profile/resume + 2 recommendation + 7 internship + 3 application + 11 recruiter + 16 admin = **55**.

---

## 7. Recommendation engine design

### 7.1 Overview

```text
recommend(student, internships, today):
    1. completeness check          → PROFILE_INCOMPLETE
    2. eligibility filter (hard)   → NO_ELIGIBLE_INTERNSHIPS
    3. four component scores in [0, 1] per candidate
    4. effective weights            (cold start; components that don't apply are dropped)
    5. final = Σ wᵢ·cᵢ, sort by final score
    6. diversify top N              (≤ k per company)
    7. explain from the computed values
```

Every tunable number lives in `ml/config/weights.yaml` (FR-E-06). The values below are the **starting** values from the brief. Phase 4 tunes the weights on the **validation split only**.

```yaml
# ml/config/weights.yaml
version: 1
weights:               # must sum to 1.0 (checked when loaded)
  semantic: 0.35
  skill: 0.35
  preference: 0.15
  collaborative: 0.15
skill_match:
  required_weight: 2.0
  preferred_weight: 1.0
preference:
  hybrid_partial_credit: 0.5   # hybrid internship vs onsite/remote preference
  duration_penalty_per_month: 0.25
cold_start_threshold: 5        # fewer distinct interacted internships than this → cold start
top_n: 10
max_per_company: 2
collaborative:
  interaction_weights: { view: 1.0, save: 3.0, apply: 5.0 }
  neighbours: 50               # keep top-k similar items per internship
  rebuild_after_seconds: 900   # lazy rebuild interval
embedding:
  model: sentence-transformers/all-MiniLM-L6-v2
  fallback: tfidf
```

### 7.2 Text representations (input to the semantic component)

Built only from whitelisted structured fields, so no name, email or free resume text can leak into the embedding (NFR-11):

```text
profile_text(s)    = "Skills: {skill names, sorted}. Interests: {category names}. "
                     "Studying {degree} in {branch}."                 # omit parts that are empty
internship_text(i) = "{title}. Category: {category}. Required skills: {names}. "
                     "Preferred skills: {names}. {description}"
```

Sorting skill names makes the text, and therefore the embedding, deterministic.

### 7.3 Step 1: completeness check and eligibility filter

```text
function is_scorable(s):
    return |s.skill_ids| > 0 or |s.interest_category_ids| > 0

function eligibility_failures(s, i, today):          # empty list ⇒ eligible
    f = []
    if not i.is_open:                                  f.append(CLOSED)      # status ≠ open (approved)
    if i.deadline < today:                             f.append(DEADLINE)
    if i.eligible_degree_ids  and s.degree_id  ∉ i.eligible_degree_ids:   f.append(DEGREE)
    if i.eligible_branch_ids  and s.branch_id  ∉ i.eligible_branch_ids:   f.append(BRANCH)
    if i.eligible_years       and s.year_of_study ∉ i.eligible_years:     f.append(YEAR)
    if i.min_cgpa is not None and (s.cgpa is None or s.cgpa < i.min_cgpa): f.append(CGPA)
    if i.id ∈ s.applied_ids:                           f.append(APPLIED)
    if i.id ∈ s.dismissed_ids:                         f.append(DISMISSED)
    return f
```

**Rule for missing student data:** if an internship restricts a criterion and the student hasn't filled that field (e.g. no CGPA), the student is treated as **not eligible** for it, and the reason tells them to complete their profile. Showing internships the student might be ineligible for would break the hard-filter guarantee. The same function produces the "Not eligible" labels in search (OI-1), so recommendations and search can never disagree.

### 7.4 Step 2: component scores

All components are in [0, 1]. *R* = required skill set, *P* = preferred skill set, *S* = the student's skill set.

**(a) Semantic similarity**

```text
p = embed(profile_text(s))                 # unit-normalised 384-d vector
M = cached unit vectors of the candidates  # m × 384
semantic = clip(M · p, 0, 1)               # cosine similarity; negatives → 0
```

Cosine similarity is in [−1, 1]. Clipping at 0 is chosen over the affine rescale (cos + 1)/2: for sentence embeddings, unrelated texts usually score around 0–0.2 rather than negative, so the affine version would squeeze all useful scores into about 0.5–0.9 and give irrelevant internships about 0.5 for free. Phase 4 checks that negative similarities are rare.

**(b) Skill match (weighted overlap)**

```text
w_r, w_p = config.required_weight, config.preferred_weight      # 2, 1
skill = (w_r·|S ∩ R| + w_p·|S ∩ P|) / (w_r·|R| + w_p·|P|)
```

The denominator is never 0, because every internship has at least one required skill (FR-R-04). Example: R = {Python, SQL, Pandas}, P = {Docker}, S = {Python, SQL, Docker} → (2·2 + 1·1)/(2·3 + 1·1) = 5/7 = 0.714.

**(c) Preference match** is the mean of the sub-scores that **apply**:

| Sub-score | Applies when | Value |
|---|---|---|
| City | Internship is not remote **and** the student listed preferred cities | 1 if `i.city_id ∈ s.preferred_city_ids`, else 0 |
| Work mode | Student's work mode ≠ `any` | 1 if equal; `hybrid_partial_credit` (0.5) if either side is hybrid; else 0 |
| Stipend | Student set `min_stipend > 0` | `min(1, i.stipend / s.min_stipend)` |
| Duration | Student set a preferred duration | `max(0, 1 − 0.25·|i.duration − s.preferred|)` |

```text
subs = [value for each sub-score that applies]
preference = mean(subs)  if subs  else  NOT_APPLICABLE
```

A remote internship skips the city sub-score: location doesn't matter for remote work, and counting it as a match would double-count with the work-mode sub-score.

**(d) Collaborative signal (item-item)**

*Model build* (lazy: rebuilt when older than `rebuild_after_seconds`; in evaluation, built from **training interactions only**):

```text
R[u, j] = max interaction weight of student u on internship j   # view 1, save 3, apply 5; dismiss excluded
normalise each column of R to unit length
Sim = Rᵀ · R                                   # item × item cosine, values in [0, 1] because R ≥ 0
set diagonal to 0; keep the top `neighbours` per row (sparse)
```

*Scoring for student u:*

```text
H = {(i, r_ui)} = the student's own interaction history (weights as above)
collab(j) = Σ_{(i, r) ∈ H} r · Sim[i, j]  /  Σ_{(i, r) ∈ H} r
```

This is a weighted average of similarities, so it stays in [0, 1]. Internships the student has already interacted with remain candidates; only applied and dismissed ones are filtered out in Step 1.

### 7.5 Step 3: effective weights (cold start and non-applicable components)

One rule covers both cases: **drop components that cannot be computed meaningfully and rescale the rest to sum to 1.**

```text
function effective_weights(s, components_available):
    w = copy(config.weights)
    if distinct_interacted_internships(s) < config.cold_start_threshold:    # FR-E-03
        w.collaborative = 0
    if preference is NOT_APPLICABLE (student set no preferences):
        w.preference = 0
    total = Σ w
    return {k: v / total for k, v in w}
```

Example with the starting weights and a cold-start student: semantic 0.35/0.85 = 0.412, skill 0.412, preference 0.15/0.85 = 0.176, collaborative 0.

*"Interactions"* counts **distinct internships** the student has viewed, saved or applied to. Raw event counts would let five views of one listing end the cold start.

### 7.6 Steps 4–6: combine, diversify, explain

```text
function recommend(s, internships, today):
    if not is_scorable(s):
        return Result(items = [], reason = PROFILE_INCOMPLETE)
    C = [i for i in internships if eligibility_failures(s, i, today) == []]
    if C is empty:
        return Result(items = [], reason = NO_ELIGIBLE_INTERNSHIPS)

    sem   = semantic_scores(s, C)                 # vector, one matrix–vector product
    skl   = [skill_match(s, i) for i in C]        # each returns value + matched/missing sets
    pref  = [preference_match(s, i) for i in C]   # each returns value or NOT_APPLICABLE + matched list
    w     = effective_weights(s, …)
    col   = collaborative_scores(s, C) if w.collaborative > 0 else nulls

    for each candidate i:
        comps[i]   = {semantic: sem[i], skill: skl[i].value, preference: pref[i].value, collaborative: col[i]}
        contrib[i] = {k: w[k] · comps[i][k] for k where w[k] > 0}
        final[i]   = Σ contrib[i]                           # ∈ [0, 1] because Σ w = 1 and each comp ∈ [0, 1]

    ranked = sort C by (final desc, deadline asc, id asc)   # deterministic tie-break
    top    = diversify(ranked, n = config.top_n, k = config.max_per_company)
    return Result(items = [explain(i, comps[i], w, contrib[i], skl[i], pref[i]) for i in top],
                  cold_start = (w.collaborative == 0 and config.weights.collaborative > 0),
                  model_version = version_string())

function diversify(ranked, n, k):                           # FR-E-05, greedy
    chosen, overflow, per_company = [], [], {}
    for i in ranked:
        if len(chosen) == n: break
        if per_company.get(i.company_id, 0) < k:
            chosen.append(i); per_company[i.company_id] += 1
        else:
            overflow.append(i)
    for i in overflow:                                      # relax the cap only if needed to reach n
        if len(chosen) == n: break
        chosen.append(i)
    return sort chosen by final desc                        # keep score order for display
```

**Explanation builder (FR-E-04).** Every sentence is a template filled with computed values; nothing is written that the numbers don't support.

| Component | Reason template (only when that component's contribution > 0) |
|---|---|
| Skill | "You have {a} of {b} required skills ({names})" + ", and {c} of {d} preferred" when P ≠ ∅ |
| Semantic | "Your skills and interests closely match this role's description" if semantic ≥ 0.5; "partly match" if ≥ 0.3; otherwise no sentence |
| Preference | One item per matched sub-score: "Remote, as you prefer" · "In Pune, one of your preferred cities" · "Stipend ₹15,000 meets your minimum of ₹10,000" · "3 months matches your preferred duration" |
| Collaborative | "Similar to '{title}', which you {saved / applied to}", using the history item with the largest r · Sim[i, j] |

Reasons are sorted by contribution, highest first. The UI shows the top 3 and a "Why this score?" breakdown bar of all the contributions, which sum to the displayed score (FR-E-04 acceptance criterion: ±0.001). `score_percent = round(100 × final)`.

The 0.5 / 0.3 thresholds for the semantic wording only change the **text**, never the score. They are provisional and will be checked against the Phase 4 similarity distribution.

### 7.7 Skill normalisation and resume extraction (FR-E-09)

```text
function normalise(text):
    t = lowercase(trim(text))
    t = replace runs of whitespace, "_" and "-" with a single space
    t = remove "." unless it is part of a version like "3.10"     # "react.js" → "reactjs", "node.js" → "nodejs"
    t = remove spaces                                             # "machine learning" ≡ "machinelearning"
    return t                                                      # "+", "#" are kept: "c++", "c#"

lookup = {normalise(s.name): s.id for s in active skills}
       ∪ {a.alias_normalised: a.skill_id for a in aliases}       # aliases seeded: "reactjs" → React, "js" → JavaScript, …

function resolve(user_text):            # manual entry and autocomplete
    return lookup.get(normalise(user_text))

function extract_skills(resume_text):   # one regex per surface form, compiled once
    found = set()
    for each surface form f (skill names and aliases):
        pattern = (?<![a-z0-9+#]) escape(lower(f)) with "[\s._-]?" between word parts (?![a-z0-9+#])
        if pattern matches lowercase(resume_text): found.add(skill_id(f))
    return found
```

**Ambiguous short names.** Skills such as "C", "R" and "Go" collide with ordinary words and initials. They are matched only by **case-sensitive whole-token** patterns, plus aliases such as "C language", "R programming" and "Golang". The student confirms every extracted skill anyway (BR-06). Extraction precision and recall are measured on a hand-checked set in Phase 4; no target is set beforehand.

### 7.8 Applicant ranking for recruiters (FR-R-08)

```text
function rank_applicants(internship, applicants):
    w = config.weights with collaborative = 0, rescaled          # recruiter view uses no behaviour data
    for each applicant s:
        comps = {semantic, skill, preference} computed exactly as in §7.4
        if preference NOT_APPLICABLE: drop it and rescale for this applicant
        score = Σ w·comps
    sort by (score desc, applied_at asc)
```

Eligibility is not re-applied here: the applicant was eligible when they applied (BR-02). Collaborative data is excluded because it reflects the student's **browsing** behaviour, which has nothing to do with suitability and would be unfair to rank on.

### 7.9 Skill gap (FR-S-09, FR-S-10)

```text
skill_gap(s, i)     = { matched_required: S ∩ R, missing_required: R − S,
                        matched_preferred: S ∩ P, missing_preferred: P − S }

aggregate_gap(s, n) = for the student's current top-n recommendations:
                        count, per missing skill, how many internships need it (and how many as required)
                        sort by (needed_by desc, required_in desc, name asc)
```

### 7.10 Model versioning and caching

- `model_version = "hybrid-{code_version}/{embedder}/w:{first 6 hex chars of sha256(weights.yaml)}"`. It is stored with every recommendation log, so any served list can be traced to the exact configuration that produced it.
- **Internship vectors:** loaded into a NumPy matrix at start-up from `internship_embeddings` (missing or stale rows are recomputed), and updated whenever a posting is approved or edited.
- **Profile vector:** computed per request; about 3 ms was measured in the Phase 2 spike, so it isn't worth caching.
- **Fallback (NFR-19):** if the model fails to load, a `TfidfEmbedder` fitted on the internship texts replaces it, `/health` reports `tfidf-fallback`, and the version string records it.

### 7.11 Complexity

With *m* eligible candidates, *d* = 384, *k* = skills per internship and *h* = the student's history size: semantic O(m·d), skill O(m·k), preference O(m), collaborative O(m·h) with sparse lookups, sort O(m log m). For m ≤ 1,000 this is a few milliseconds of computation. The latency budget is dominated by **database loading**, which is why candidate loading uses a small number of set-based queries (no per-internship queries).

### 7.12 Baselines and evaluation hooks (used in Phase 4)

The same `recsys` package provides the comparison models, so all six are evaluated through one interface, `score(student, candidates) → scores`:

| Model | Definition |
|---|---|
| Random | Uniform random scores (seeded) |
| Popularity | Number of training interactions per internship (weighted as in §7.4d) |
| TF-IDF content | Cosine of TF-IDF vectors of profile_text and internship_text |
| Embedding content | The semantic component alone |
| Collaborative | The collaborative component alone (falls back to popularity for cold-start students) |
| Hybrid | The full §7.6 pipeline |

All models get the same eligibility filter, so the comparison measures **ranking quality only**.

---

## 8. UI wireframes

Low-fidelity wireframes that fix layout and content, not visual style. The desktop layout is shown; on screens narrower than 768 px, columns stack and the top navigation becomes a menu button (NFR-15).

### 8.1 Route map

| Route | Screen | Access |
|---|---|---|
| `/` | Landing | Public |
| `/login`, `/register` | Login, Register | Public |
| `/student` | Student dashboard | Student |
| `/student/profile` | Profile and resume | Student |
| `/student/recommendations` | Recommendations | Student |
| `/student/internships` | Search | Student |
| `/student/internships/:id` | Internship detail and skill gap | Student |
| `/student/saved` | Saved internships | Student |
| `/student/applications` | My applications | Student |
| `/recruiter` | Recruiter dashboard (postings) | Recruiter (pending → status page) |
| `/recruiter/internships/new`, `/recruiter/internships/:id/edit` | Posting form | Recruiter ★ |
| `/recruiter/internships/:id/applicants` | Ranked applicants | Recruiter ★ |
| `/recruiter/profile` | Company profile | Recruiter |
| `/admin` | Admin panel (tabs: Recruiters, Postings, Users, Skills, Analytics) | Admin |

`ProtectedRoute` redirects to `/login` with no token, and to the user's own dashboard on a role mismatch. This is a convenience only; the server enforces access (NFR-06).

### 8.2 Landing
```text
┌──────────────────────────────────────────────────────────────────────┐
│ [IRS]  intern&INTERN                              [Log in] [Sign up] │
├──────────────────────────────────────────────────────────────────────┤
│   Find internships you're eligible for, and see why they fit.        │
│   [ Get started as a student ]   [ I'm hiring ]                      │
│                                                                      │
│   ┌──────────────┐  ┌──────────────┐  ┌──────────────┐               │
│   │ 1 Build your │  │ 2 Get ranked │  │ 3 See your   │               │
│   │ profile or   │  │ matches with │  │ skill gap    │               │
│   │ upload a CV  │  │ reasons      │  │ and apply    │               │
│   └──────────────┘  └──────────────┘  └──────────────┘               │
│   How matching works (weights, fairness statement)                   │
└──────────────────────────────────────────────────────────────────────┘
```

### 8.3 Login and Register
```text
┌───────────── Log in ─────────────┐   ┌──────────── Sign up ─────────────┐
│ Email     [__________________]   │   │ I am a  (•) Student ( ) Recruiter│
│ Password  [__________________]   │   │ Full name [_____________________]│
│ [!] Invalid email or password    │   │ Email     [_____________________]│
│           [   Log in   ]         │   │ Password  [_____________________]│
│ No account? Sign up              │   │ ── recruiter only ──             │
└──────────────────────────────────┘   │ Company   [______] Website [____]│
                                       │ About     [_____________________]│
                                       │           [  Create account  ]   │
                                       └──────────────────────────────────┘
```

### 8.4 Student dashboard
```text
┌──────────────────────────────────────────────────────────────────────┐
│ [IRS] Dashboard  Recommendations  Search  Saved  Applications  [Me ▾]│
├──────────────────────────────────────────────────────────────────────┤
│ Profile completeness  ███████░░░ 70%   → Add a CGPA to unlock 12 more│
├───────────────────────────────────────┬──────────────────────────────┤
│ Top matches                           │ Skills to learn next         │
│  • Data Analyst Intern — Acme   82%   │  1. Docker   (needed by 6/10)│
│  • Backend Intern — Zeta        78%   │  2. AWS      (needed by 4/10)│
│  • ML Intern — Nova             74%   │  3. Pandas   (needed by 3/10)│
│  [ See all recommendations ]          │                              │
├───────────────────────────────────────┴──────────────────────────────┤
│ My applications   Applied 3 · Under review 1 · Shortlisted 1         │
└──────────────────────────────────────────────────────────────────────┘
```

### 8.5 Profile and resume
```text
┌──────────────────────────────────────────────────────────────────────┐
│ Education                                                            │
│  Institution [____________]  Degree [B.Tech ▾]  Branch [CSE ▾]       │
│  Year [3 ▾]  Graduation [2028]  CGPA [8.10]                [Save]    │
├──────────────────────────────────────────────────────────────────────┤
│ Skills   [Python ×] [SQL ×] [React ×]   Add: [reac|      ]           │
│                                              ┌ React         ┐       │
│                                              └ React Native  ┘       │
├──────────────────────────────────────────────────────────────────────┤
│ Preferences                                                          │
│  Interests [Web Dev ×][Data ×]  Cities [Pune ×][Remote OK]           │
│  Work mode (•)Any ( )Remote ( )Onsite ( )Hybrid                      │
│  Min stipend [10000]  Duration [3 ▾] months  From [2027-05-01]       │
├──────────────────────────────────────────────────────────────────────┤
│ Resume   resume.pdf · 182 KB · 2 pages   [Replace] [Download] [Delete]│
│  ┌ We found these skills — confirm before adding: ─────────────────┐ │
│  │ [✓ Python] [✓ Pandas] [✓ Docker] [✗ Go]  + add                   │ │
│  │                                        [Cancel] [Add 3 skills]   │ │
│  └──────────────────────────────────────────────────────────────────┘ │
├──────────────────────────────────────────────────────────────────────┤
│ Danger zone   [ Delete my account ]                                  │
└──────────────────────────────────────────────────────────────────────┘
```

### 8.6 Recommendations
```text
┌──────────────────────────────────────────────────────────────────────┐
│ Recommended for you (10)        ⓘ New here: based on your profile    │
│                                   until you've interacted with 5     │
├──────────────────────────────────────────────────────────────────────┤
│ ┌──────────────────────────────────────────────────────────────────┐ │
│ │ Data Analyst Intern · Acme Corp            ( 82% match )         │ │
│ │ Pune · Hybrid · ₹15,000/mo · 3 months · apply by 20 Feb          │ │
│ │ Why:                                                             │ │
│ │  • You have 3 of 4 required skills (Python, SQL, Excel)          │ │
│ │  • Your skills and interests closely match this role             │ │
│ │  • In Pune, one of your preferred cities                         │ │
│ │ Have: [Python][SQL][Excel]   Missing: [Tableau]                  │ │
│ │ Score: ▓▓▓▓▓▓skill▓▓▓▓▓semantic▓▓pref  [Why this score?]         │ │
│ │                        [☆ Save]  [Not interested]  [ Apply → ]   │ │
│ └──────────────────────────────────────────────────────────────────┘ │
│ ┌──────────────── next card … ─────────────────────────────────────┐ │
├──────────────────────────────────────────────────────────────────────┤
│ Empty: "Complete your profile to get recommendations" [Go to profile]│
│ Empty: "No open internships match your eligibility right now"        │
│ Error: "Couldn't load recommendations." [Retry]                      │
└──────────────────────────────────────────────────────────────────────┘
```

### 8.7 Internship detail and skill gap
```text
┌──────────────────────────────────────────────────────────────────────┐
│ ← Back   Data Analyst Intern — Acme Corp              82% match      │
│ Pune · Hybrid · ₹15,000/mo · 3 months · starts 1 May · 2 openings    │
│ Eligibility: ✓ B.Tech  ✓ CSE  ✓ Year 3  ✓ CGPA ≥ 7.0                 │
│  (or) ✗ Not eligible: requires CGPA ≥ 8.5 (yours 8.1) — Apply disabled│
├──────────────────────────────────────┬───────────────────────────────┤
│ About the role                       │ Your skill gap                │
│ lorem …                              │ Required  ✓ Python ✓ SQL      │
│                                      │           ✓ Excel ✗ Tableau   │
│                                      │ Preferred ✗ Power BI          │
│                                      │ Score breakdown               │
│                                      │  skill        0.26            │
│                                      │  semantic     0.24            │
│                                      │  preference   0.15            │
│                                      │  collaborative 0.17           │
│                                      │  total        0.82            │
├──────────────────────────────────────┴───────────────────────────────┤
│ Cover note (optional) [______________________________] 0/1000        │
│                                  [☆ Save]          [ Apply ]         │
└──────────────────────────────────────────────────────────────────────┘
```

### 8.8 Search
```text
┌──────────────────────────────────────────────────────────────────────┐
│ [ Search title or description…        ] [Search]                     │
├──────────────┬───────────────────────────────────────────────────────┤
│ Filters      │ 124 results            Sort: [Newest ▾]               │
│ Category [▾] │ ┌───────────────────────────────────────────────────┐ │
│ City     [▾] │ │ Backend Intern · Zeta · Remote · ₹12k · 6 mo       │ │
│ Work mode[▾] │ │ [Python][FastAPI]                    [☆] [View]    │ │
│ Stipend ≥ [] │ └───────────────────────────────────────────────────┘ │
│ Duration ≤[] │ ┌───────────────────────────────────────────────────┐ │
│ Skill    [▾] │ │ ML Intern · Nova · Bengaluru · ₹20k               │ │
│ [ ] Eligible │ │ ⚠ Not eligible: final-year students only [View]   │ │
│     only     │ └───────────────────────────────────────────────────┘ │
│ [Clear]      │           « 1 2 3 … 7 »                               │
└──────────────┴───────────────────────────────────────────────────────┘
```

### 8.9 My applications
```text
┌──────────────────────────────────────────────────────────────────────┐
│ My applications                 Filter: [All statuses ▾]             │
├───────────────────────────┬────────────┬──────────────┬──────────────┤
│ Internship                │ Applied    │ Status       │              │
├───────────────────────────┼────────────┼──────────────┼──────────────┤
│ Data Analyst — Acme       │ 12 Jan     │ (Shortlisted)│ [History ▾]  │
│ Backend Intern — Zeta     │ 10 Jan     │ (Applied)    │ [Withdraw]   │
│ ML Intern — Nova          │ 2 Jan      │ (Rejected)   │ [History ▾]  │
└───────────────────────────┴────────────┴──────────────┴──────────────┘
  History: Applied 10 Jan → Under review 11 Jan → Shortlisted 12 Jan
```

### 8.10 Recruiter dashboard and posting form
```text
┌──────────────────────────────────────────────────────────────────────┐
│ [IRS] My postings  Company profile                [+ New internship] │
├──────────────────────────────┬──────────┬────────────┬───────────────┤
│ Title                        │ Status   │ Applicants │               │
├──────────────────────────────┼──────────┼────────────┼───────────────┤
│ Data Analyst Intern          │ Open     │ 34 (5 new) │ [Applicants]  │
│ Backend Intern               │ Pending  │ —          │ [Edit]        │
│ UI Intern                    │ Rejected │ —          │ [Edit] reason │
└──────────────────────────────┴──────────┴────────────┴───────────────┘
 Pending recruiter sees instead: "Your account is awaiting admin approval."

┌──────────────────────── New internship ──────────────────────────────┐
│ Title [__________]  Category [▾]  Work mode [▾]  City [▾]            │
│ Stipend ₹[____]/mo  Duration [▾]  Openings [_]  Start [__] Deadline[]│
│ Description [______________________________________________]         │
│ Required skills  [Python ×][SQL ×] + add     (at least one)          │
│ Preferred skills [Docker ×] + add                                    │
│ Eligibility: Degrees [any ▾] Branches [any ▾] Years [3,4] Min CGPA[] │
│                                     [Cancel] [Submit for approval]   │
└──────────────────────────────────────────────────────────────────────┘
```

### 8.11 Ranked applicants
```text
┌──────────────────────────────────────────────────────────────────────┐
│ Applicants — Data Analyst Intern (34)   Sort: [Best match ▾] Status[▾]│
├────┬───────────────────┬───────┬─────────────────────┬───────────────┤
│ #  │ Applicant         │ Match │ Skills              │ Status        │
├────┼───────────────────┼───────┼─────────────────────┼───────────────┤
│ 1  │ A. Sharma · B.Tech│  88%  │ ✓4/4 req  ✗Power BI │ [Applied   ▾] │
│    │ CSE · Y3 · 8.4    │       │                     │ [View] [CV]   │
│ 2  │ R. Iyer · BCA ·Y3 │  71%  │ ✓3/4 req  ✗Tableau  │ [Review    ▾] │
└────┴───────────────────┴───────┴─────────────────────┴───────────────┘
 Note: ranking uses skills, education and profile similarity only.
```

### 8.12 Admin panel
```text
┌──────────────────────────────────────────────────────────────────────┐
│ [Recruiters (3)] [Postings (5)] [Users] [Skills] [Analytics]         │
├──────────────────────────────────────────────────────────────────────┤
│ Recruiters — pending                                                 │
│  Meera K · Acme Corp · acme.example · "HR lead"   [Approve] [Reject] │
│ ──────────────────────────────────────────────────────────────────── │
│ Skills   [search…]                                     [+ New skill] │
│  React  framework  aliases: ReactJS, React.js ×  + alias             │
│         used by 212 students, 48 internships   [Merge into…] [Off]   │
│ ──────────────────────────────────────────────────────────────────── │
│ Analytics                                                            │
│  Users: 500 students · 40 recruiters (3 pending) · 1 admin           │
│  Internships: 1,000 (open 812, closed 150, pending 38)               │
│  Applications by status: ▇▇▇▇ applied ▇▇ review ▇ shortlisted …      │
│  Top demanded skills: Python 312, SQL 280, React 190 …               │
│  Recommendation → application conversion: x.x %                      │
└──────────────────────────────────────────────────────────────────────┘
```

The numbers in the wireframes are illustrative placeholders, not results.

---

## 9. Cross-cutting design

### 9.1 Security

| Concern | Design |
|---|---|
| Password storage | argon2id through the `argon2-cffi` library with its default parameters (version pinned in Phase 5) |
| Tokens | HS256 JWT signed with `JWT_SECRET_KEY` from the environment; 60-minute expiry; claims `sub`, `role`, `exp`, `iat` (`iat` keeps fractions of a second, so a password reset ends every earlier session). No refresh tokens in v1: the user logs in again after expiry. |
| Token storage in the SPA (**replaced 1 Jan 2027 by an HttpOnly cookie, §10.2**) | `localStorage`, plus an Axios interceptor that adds the header and logs out on 401. **Trade-off:** readable by injected scripts (XSS). Mitigations: React escapes output by default; no `dangerouslySetInnerHTML`; short expiry; Content-Security-Policy header from nginx. An httpOnly cookie would resist XSS but needs CSRF protection; that is noted as future work. |
| Authorisation | FastAPI dependencies `require_role(...)`, `require_approved_recruiter`, plus ownership checks inside services (queries are scoped by owner ID) |
| Login throttling | An in-memory sliding window per lower-cased email (5 failures / 15 min). **Limitation:** per process. That is fine for the single backend container; a shared store (e.g. Redis) would be needed with several processes. |
| Injection | SQL only through SQLAlchemy with bound parameters; no string-built SQL |
| Uploads | Size checked while streaming (stops at 5 MB + 1 byte); extension `.pdf`, `Content-Type: application/pdf`, and first bytes `%PDF-`; stored in the database (`resume_files`), never in a static directory; served only through authorised endpoints with `Content-Disposition: attachment` |
| CORS | Development only, for `http://localhost:5173`; same origin in deployment through the nginx proxy |
| Secrets | Environment only; `.env` is git-ignored; `.env.example` contains placeholders |

### 9.2 Error handling

- Services raise domain exceptions (`NotFound`, `Conflict(code)`, `Forbidden(code)`, `NotEligible(reasons)` …).
- Global exception handlers in `core/errors.py` map them to the HTTP status and `{"error": {...}}` body of §6.2.
- FastAPI's default 422 body is replaced by the same format, with `details` listing the field errors.
- Unhandled exceptions → 500 `INTERNAL_ERROR` with a `request_id`; the stack trace goes to the log only.

### 9.3 Logging

- Python `logging`, one line per event: timestamp, level, logger, `request_id`, message, key=value context.
- Middleware assigns a `request_id` (also returned as the `X-Request-ID` header) and logs method, path, status and duration.
- **Never logged:** passwords, tokens, the `Authorization` header, resume text, or request bodies on auth and upload routes (NFR-14). A unit test checks the redaction filter.
- The recommender logs candidate count, cold start, model version and latency (also stored in `recommendation_logs`).

### 9.4 State machines (implemented as transition tables)

**Applications** (BR-05; diagram in SRS §3.6)

| From | Allowed to | Actor |
|---|---|---|
| applied | under_review, rejected | Recruiter |
| applied | withdrawn | Student |
| under_review | shortlisted, rejected | Recruiter |
| under_review | withdrawn | Student |
| shortlisted | selected, rejected | Recruiter |
| selected, rejected, withdrawn | — (final) | — |

**Postings**

| From | Allowed to | Actor |
|---|---|---|
| pending_approval | open, rejected | Admin |
| rejected | pending_approval (by editing) | Recruiter |
| open | closed | Recruiter (close), Admin (unpublish) |
| closed | — (final) | — |

```text
ALLOWED = {("applied", "under_review"): {RECRUITER}, ("applied", "withdrawn"): {STUDENT}, …}
function transition(app, new_status, actor_role):
    if (app.status, new_status) not in ALLOWED or actor_role not in ALLOWED[(app.status, new_status)]:
        raise Conflict(INVALID_TRANSITION, allowed = targets from app.status for actor_role)
    record history(from = app.status, to = new_status, by = actor); app.status = new_status
```

### 9.5 Dates and deadlines

- All timestamps are stored in UTC (`TIMESTAMPTZ`).
- "Today" for deadline checks is the date in `APP_TIMEZONE` (default `Asia/Kolkata`), so a deadline of 20 Feb accepts applications until 23:59 IST on 20 Feb.
- No background job closes expired postings. Every student-facing query and the apply check use `status = 'open' AND deadline >= today`, so an expired posting is effectively closed the moment its deadline passes. Recruiters see it labelled "Expired". This avoids a scheduler and a time window in which the data is inconsistent.
- The recommender receives `today` as a parameter, never reading the clock itself, so tests and evaluation are deterministic.

### 9.6 Transactions

One database transaction per request, managed by the session dependency: commit on success, roll back on any exception. These multi-step operations are atomic: apply (application + history + interaction), status change (status + history), skill merge, account deletion, resume upload (metadata + file), and posting create (posting + skills + eligibility rows).

### 9.7 Frontend design

| Concern | Design |
|---|---|
| State | React Context for auth (user, token, login, logout); local component state plus a small `useApi` hook (loading / data / error) for server data. No Redux: there is not enough shared state to justify it. |
| API access | One Axios instance: base URL from `VITE_API_BASE_URL`, adds the auth header, maps the error body to `{code, message, details}`, and logs out on 401 |
| States | Every data view renders `LoadingState`, `EmptyState` (with a next action) or `ErrorState` (with Retry) (NFR-17) |
| Accessibility | Semantic HTML (`button`, `nav`, `main`, `label`); visible focus rings (Tailwind `focus-visible`); every form control labelled; status shown as text, not only colour; score bars carry `aria-label` text; modals trap focus and close on Esc (NFR-16) |
| Responsiveness | Tailwind breakpoints; checked at 360, 768 and 1440 px (NFR-15) |

### 9.8 Configuration

| Variable | Used by | Default (dev) |
|---|---|---|
| `DATABASE_URL` | backend | `postgresql+psycopg://…/intern_rec` |
| `JWT_SECRET_KEY`, `JWT_ALGORITHM`, `ACCESS_TOKEN_EXPIRE_MINUTES` | backend | —, HS256, 60 |
| `MAX_UPLOAD_MB` | backend | 5 |
| `FRONTEND_DIST` | backend (one-container hosting) | unset: nginx or Vite serves the site |
| `EMBEDDING_MODEL`, `EMBEDDING_CACHE_DIR` | recsys | `sentence-transformers/all-MiniLM-L6-v2`, HF cache |
| `RECOMMENDER_CONFIG` | recsys | `ml/config/weights.yaml` |
| `APP_TIMEZONE` | backend | `Asia/Kolkata` |
| `CORS_ORIGINS` | backend (dev) | `http://localhost:5173` |
| `VITE_API_BASE_URL` | frontend | `http://localhost:8000/api/v1` (dev), `/api/v1` (Docker) |

---

## 10. Design decisions and traceability

### 10.1 Key design decisions

| # | Decision | Alternatives considered | Reason |
|---|---|---|---|
| D1 | Modular monolith; `recsys` as an in-process package | Recommendation microservice | No network hop or second deployable; one scoring code path shared with evaluation |
| D2 | `recsys` has no database or web code; takes plain feature objects | Recommender queries the DB directly | Testable on its own; evaluation runs without a DB; the fairness whitelist is enforced by types |
| D3 | 26 tables in 3NF (10 core + 16 supporting) | Arrays/JSON columns for multi-valued fields | 1NF/3NF compliance; referential integrity for eligibility, skills and cities |
| D4 | Internship's company derived through the recruiter, not stored | `internships.company_id` column | Avoids a transitive dependency (3NF) |
| D5 | `VARCHAR` + `CHECK` for enumerations | PostgreSQL `ENUM` types | Simpler migrations |
| D6 | Expired postings handled by query condition | Scheduled job | No scheduler; never inconsistent |
| D7 | Clip cosine at 0 | (cos + 1)/2 rescale | Keeps the useful range; no free score for unrelated items |
| D8 | One "drop and rescale" rule for cold start **and** missing preferences | Neutral 0.5 for missing preferences | One consistent, explainable rule; no made-up neutral value |
| D9 | Cold start counts distinct internships | Raw event count | Five views of one listing shouldn't end the cold start |
| D10 | Lazy, TTL-based rebuild of the collaborative model | Background scheduler | Simple; no extra process; deterministic in tests |
| D11 | Profile text from whitelisted structured fields only (no resume text) | Embed full resume text | The resume may contain a name or other protected data (NFR-11) |
| D12 | Resume text not stored | Store for re-parsing | Data minimisation (NFR-14) |
| D13 | Ownership violations return 404 | 403 | Doesn't reveal that a resource exists |
| D14 (replaced, §10.2) | JWT in `localStorage`, short expiry | httpOnly cookie + CSRF token | Simpler for v1; the trade-off is documented (§9.1) |
| D15 | Recruiter ranking excludes collaborative data | Same score as students see | Browsing behaviour isn't suitability; fairer |
| D16 | Missing student data fails a restricting eligibility rule | Pass when unknown | Keeps the hard-filter guarantee; prompts the student to complete the profile |

### 10.2 Changes to earlier documents

| Document | Change |
|---|---|
| `02_analysis.md` §7 (RTM) | FR-S-17 endpoint is `POST /students/me/delete-account` (was `DELETE /students/me`). The design-element column is now final, not provisional. |
| `02_analysis.md` §5.4 (DFD 4.0) | Profile vectors are computed per request, not cached in D9; D9 holds internship vectors only (`internship_embeddings` table plus the in-memory matrix). |
| SRS FR-S-07 | Clarified: confirmed resume skills are **added** to existing skills (never replace them); removing a skill is done on the profile. |
| §7.4c preference match (Phase 4) | Applicability now depends on the **student only**: the city sub-score applies whenever the student listed cities, and a remote internship counts as a location match. Every internship then gets a value, so final scores stay comparable across internships (per-internship rescaling would have made them incomparable). |
| §7.1 weights (Phase 4) | `weights.yaml` now holds the weights tuned on validation data: semantic 0.4, skill 0.1, preference 0.0, collaborative 0.5 (`04_evaluation.md` §2.4, §8). |
| §2.4 layout (Phase 4) | PDF text extraction lives in `recsys/resume.py` (works on bytes, no file I/O) so the backend and the parser evaluation share it. `datagen/` and `evaluation/` are sibling packages in `ml/`. |
| §7.12 baselines (Phase 4) | The evaluation also reports an *oracle* ranker using the generator's hidden utility, as a ceiling reference (not a model). |
| §7.12 evaluation split (Phase 4) | A **global temporal split** (one pair of cut-off dates for all students: test = last 12 days, validation = the 6 days before), so no future behaviour of any student reaches the collaborative or popularity models. Evaluation lives in `ml/evaluation/`, not in `recsys` (the baselines that are not part of production stay out of the production package). |
| §7.6 collaborative component (Phase 4) | The collaborative score is computed for every non-cold-start student whenever a model is loaded, even if its configured weight is 0, so weight overrides (tuning, ablation) and explanations see the same component values. |
| §5.3 `skills` (Phase 5) | New column `case_sensitive BOOLEAN NOT NULL DEFAULT FALSE`. It implements the §7.7 rule for ambiguous short names ("C", "R", "Go"): those skills are matched case-sensitively in resume text. Seeded from `skills.yaml`. |
| §5.3 `skill_aliases` (Phase 5) | Uniqueness is on `lower(alias)` (unique index), not on `alias_normalised` (now a plain index). Aliases are also resume surface forms, so spacing variants of the **same** skill ("Fast API", "FastAPI") must be able to share a normalised key. The skill service keeps the real invariant: a normalised key never points to two different skills (409 `SKILL_CONFLICT`). |
| §6.4 student internship detail (Phase 5) | A student can open any **published** posting (status `open` or `closed`), so links from "My applications" and "Saved" keep working after a posting closes; eligibility then shows `CLOSED`/`DEADLINE`. Pending and rejected postings are 404. Search and recommendations still show only open, before-deadline postings. |
| §6.3 `Eligibility` (Phase 5) | `DISMISSED` is not reported on search and detail pages and does not block applying: a dismissal only hides an internship from recommendations (FR-S-13). Apply checks BR-02 (open, deadline, degree, branch, year, CGPA) and BR-01; `NOT_ELIGIBLE` lists only the profile rules. |
| §6.4 dismiss (Phase 5) | The optional `reason` is accepted but not stored in v1: `interactions` has no column for it, and adding one only for this is not worth a schema change. Repeating a dismissal records no new interaction. |
| §6.4 postings (Phase 5) | A posting's deadline cannot be in the past when it is created, or when an edit changes the deadline (422). Responses to the recruiter include `expired: bool` (open but past the deadline, §9.5). An admin's unpublish reason is stored in `rejection_reason`, so the recruiter can see why. |
| §6.4 applicants (Phase 5) | `sort=applied_at` lists the oldest application first (the order received). All applicants are scored, then the page is cut from the sorted list. |
| §6.4 analytics (Phase 5) | Exact definitions: `top_demanded_skills` counts **open** postings (approved, deadline not passed); `conversion_rate` = applications made from a recommendation card (`source = recommendation`) **to an internship that was in a logged list for that student** ÷ distinct (student, internship) pairs ever recommended, so it always lies in [0, 1]. The denominator is also returned as `distinct_recommended_pairs`; serving the same list twice does not lower the rate. `/students/me/skill-gap` does not write a recommendation log, because no list is shown. |
| §6.4 health, meta (Phase 5) | `/health` returns `status: "degraded"` with `db: "unavailable"` if the database check fails. `/meta/options.work_modes` lists the internship modes (`onsite`, `remote`, `hybrid`); the student-only value `any` means "no preference". |
| §9.1 uploads (Phase 5) | A middleware also refuses any request whose `Content-Length` exceeds the upload limit plus 64 KB with 413 before the body is read; the resume service still checks the real size while reading. |
| §9.6 transactions (Phase 5) | The commit runs when the endpoint returns, **before** the response is sent (FastAPI dependency `scope="function"`), so a failed commit can never produce a 2xx. File side effects are tied to the outcome: a replaced or deleted resume file is removed after the commit, and a newly written file is removed after a rollback. Savepoints (used for the duplicate-application guard) do not trigger these hooks. Skill-dictionary changes reach the in-memory recommender and resume matcher after the commit. |
| §2.4 layout (Phase 5) | Extra service modules: `lookups.py` (reference-id checks, LIKE escaping, CGPA rounding), `recruiter_service.py` (own profile), `admin_service.py` (moderation and users). `recsys` gained `InternshipVectorIndex.put/has_current/vector` and `HybridRecommender.set_vocabulary` so the backend can preload stored vectors and apply renamed skills. `scripts/seed.py` loads the **synthetic** Phase 4 dataset as demo data. |
| §9.7 / stack (Phase 6) | React Router 8 ships as the single package `react-router` (`react-router-dom` was merged into it); declarative routing as designed. Tailwind 4 is configured in CSS, so the shared button, input and card styles are `@utility` classes in `src/index.css`. |
| §9.7 `useApi` (Phase 6) | Each load gets an `AbortSignal`; a newer load (changed inputs or `reload()`) aborts the older one, so a slow response never overwrites a newer one. `loading` is derived from "the last finished load is not the current one", and the previous data stays on screen while reloading. |
| §8.7 internship detail (Phase 6) | The detail response carries the explanation but no `score` field, so the page shows the match as the sum of the contributions (which equals the final score, §7.1). No API change. |
| §8.8 search (Phase 6) | All filters, the sort and the page number live in the URL query string, so Back, refresh and shared links keep them. |
| §8.10 posting form (Phase 6) | The form checks the posting rules before submitting (title, description length, category, city unless remote, deadline ≤ start and not in the past, at least one required skill, CGPA 0–10) and lists every problem at once. The browser's date is used for "not in the past"; the server check (APP_TIMEZONE) stays authoritative. An unchanged deadline is not re-checked on edit, matching §10.2 (Phase 5). |
| §8.11 applicants (Phase 6) | The status control is a "Move to…" menu that lists only the transitions allowed from the current status (§9.4); the server enforces the same table. |
| §8.12 admin panel (Phase 6) | The pending counts on the Recruiters and Postings tabs come from the existing list endpoints with `size=1` (their `total`); no new endpoint. |
| §2.3 deployment (Phase 8) | The frontend container's port 80 is published on host port 8080 by default (`APP_PORT`), because port 80 is often taken on a laptop. As designed, the backend and database publish no ports. |
| §2.3 deployment (Phase 8) | Base images are pinned to exact versions: `python:3.11.15-slim-bookworm`, `node:22.23.5-alpine` (build only), `nginx:1.30.8-alpine`, `postgres:15.18-alpine`. torch is installed from PyTorch's CPU-only index, because the default Linux x86_64 wheel brings CUDA libraries the app never uses. |
| §2.3 deployment (Phase 8) | On every start the backend container migrates, creates the admin from `ADMIN_EMAIL`/`ADMIN_PASSWORD` if it is missing, and loads the synthetic demo data if `SEED_DEMO=1` and there are no internships. `create_admin.py --if-missing` and `seed.py --if-empty` make each step safe to repeat. The synthetic dataset is generated (seed 42) when the image is built. |
| §9 security headers (Phase 8) | nginx sends a Content-Security-Policy with `script-src 'self'`; `style-src` also allows `'unsafe-inline'`, because React sets `style` attributes for the score and chart bar widths. It also sends `X-Content-Type-Options`, `Referrer-Policy` and `X-Frame-Options: DENY`. |
| §8 visual design and site map (UI refresh) | Two shells: a public header and footer for signed-out visitors, and a sidebar app shell (slide-over below 1024 px) for signed-in users. Five public pages are added (`/how-it-works`, `/students`, `/recruiters`, `/about` with FAQ, `/privacy`); they state design rules from the SRS and quote no figures. One blue accent (the `indigo-*` tokens are remapped in `index.css`), Inter-style system font stack, soft card elevation. No new API, schema or dependency; no external fonts, so the CSP is unchanged. |
| §5 schema, §6 API, §9.1 security (forgot password, migration 0004) | New table `password_reset_tokens` (user, SHA-256 of the token, expiry, used-at; cascades on user delete; now 27 tables) and `users.password_changed_at`. New endpoints `POST /auth/forgot-password` and `POST /auth/reset-password` (57 endpoints). The token is 256 random bits, valid `PASSWORD_RESET_MINUTES` (30), single-use, and a new request voids earlier ones; at most `PASSWORD_RESET_MAX_PER_HOUR` (3) links per account per hour. "Forgot" always answers 202 with the same text and sends the mail after the response, so it cannot be used to find out which emails have accounts; unknown and deactivated accounts get no mail. A reset sets the new argon2 hash, sets `password_changed_at` (a JWT issued before it is rejected, so other sessions end) and clears that account's failed-login lock. Mail is sent by SMTP when `SMTP_HOST` is set; with none, the message is saved as a file in `backend/outbox/` (development only; the log filter hides `token=` values, and reset links must not be logged). Frontend: `/forgot-password` (link under the password field on the login page) and `/reset-password?token=…`. |
| §5 schema, §6 API (data ingestion, migration 0003) | `internships` gains `source` (`recruiter` / `synthetic` / `greenhouse`, CHECK), `external_id`, `external_url`, `location_text`, a unique `(source, external_id)`, and a CHECK that Greenhouse rows have an id and a link. `city_unless_remote` also allows `source = 'greenhouse'`, because boards give free-text places (mostly outside the `cities` table); the place is kept in `location_text`. Existing `@demo.example` postings are backfilled as `synthetic`. Each imported board gets one company and one inactive recruiter account (`greenhouse-<token>@import.invalid`, random password) that owns its postings, so the company is still derived through `posted_by_id`. Stipend, duration and start date are NOT NULL, so imports store placeholders (0, 3 months, start = deadline); the API returns `null` for stipend, duration, deadline and start date on imported rows, the stipend and duration search filters never match them, and the UI shows nothing for them. The deadline is the board's `application_deadline` if given, else import day + `INGEST_TTL_DAYS` (30), pushed forward on every run, and a posting missing from the board is closed: expiry works without a scheduler (§9.5). New API fields: `source`, `external_url`, `location_text` on every internship; new error `409 EXTERNAL_POSTING` when applying on this site to an imported posting. The detail page links to the company's site instead of showing the apply form. Imports are read by `scripts/ingest_greenhouse.py` (adapter `app/ingest/greenhouse.py`, storage `app/services/ingest_service.py`); postings with no recognised skill or no category match are skipped and counted. `httpx` moves from dev to runtime requirements. |
| §8.2 site name (Phase 8) | The website is called **intern&INTERN** in the header, footer, browser tab and password-reset e-mail. The project title stays "AI-Based Internship Recommendation System". |
| §8 all screens, dark mode (Phase 8) | A light/dark button sits in the public header and the signed-in sidebar. The first visit follows the device setting; a choice is saved in `localStorage` (`irs.theme`) on that browser only, so there is no API or schema change. `<html data-theme>` selects the palette in `index.css`. `public/theme-init.js` sets it before the first paint and is a separate file because the CSP blocks inline scripts. |
| §5 schema, §9.1 uploads, §9.6 (resumes in the database, migration 0005) | Resume PDFs move from the server's disk to a new table `resume_files` (`resume_id`, `content` BYTEA; cascades with the resume; now 28 tables), because free hosts wipe local files on every restart. `resumes.stored_filename` and `ResumeStore` are removed. Metadata and file are written in one transaction, so the clean-up of files after a commit or rollback is no longer needed (`after_rollback` is gone; `after_commit` stays for the recommender refresh). The migration copies existing files from `UPLOAD_DIR` and does not delete them. **Trade-off:** the database and its backups grow with each resume (≤ 5 MB each). The API is unchanged. |
| §2.3 deployment (free hosting on Render) | A second deployment, `render.yaml` + `deploy/render/Dockerfile`: one container in which FastAPI also serves the built site (`FRONTEND_DIST`, `app/core/spa.py`, same rules and security headers as nginx), with the database on Neon. torch and MiniLM are left out to fit 512 MB, so `EMBEDDER=tfidf` (the NFR-19 fallback); the MiniLM evaluation results do not apply to it. The host's health check is `/`, not `/api/v1/health`, so that it does not keep the database awake. `DATABASE_URL` also accepts `postgresql://` and `postgres://`. Docker Compose (§2.3) stays the full version. Steps: `docs/deploy_render.md`. |
| §8 all screens, page width (Phase 8) | Content is wider: public pages up to 1280 px (was 1024), signed-in pages up to 1400 px (was 1152). Body letter spacing is back to normal and headings are less tight. |
| §8 all screens, dark mode look (Phase 8) | Dark mode has its own design instead of inverted greys: blue-black layers, lit panel edges, a blue glow behind the hero and page top, and brighter bars. Both themes: linked cards lift on hover, buttons press, score bars grow in, and the theme switch cross-fades. Motion is off under `prefers-reduced-motion`. Main dark text and button pairs were computed at 4.5:1 or better. |
| §8.2 public header (Phase 8) | Menu text is 16 px (was 13) with a larger logo and a 72 px bar; the full menu shows from 1024 px (was 768) and the Menu button below that. |
| §8.2 logo (Phase 8) | New brand mark: a white ampersand on a blue tile whose arm and cyan dot form a small "i". `frontend/public/favicon.svg` is the single source for the header logo and the tab icon; `apple-touch-icon.png` is a 180 px export of it. |
| §8 public pages, website effects (Phase 8) | Ten decorative effects in `frontend/src/effects/`, each tied to what its page says. Home: image stack intro (field posters behind the match summary card, whose four points each carry a made-up example and which is labelled "Example"), 3D object trail, video text mask, a 3D student who acts out the three steps on scroll, rolodex of the 12 categories, elastic text in the closing banner. How it works: x-ray lens over a sample match. For students: hover index. For recruiters and the 404 page: pixel storm. Privacy: particle dispersion of the attributes that are never used. Signed-in pages are unchanged. **New dependency:** `three` 0.188.0 (MIT), loaded only when the 3D section comes near the screen (about 141 KB gzipped). All art is made in code; the video is generated by `frontend/scripts/make-hero-video.mjs`. **Accessibility:** a "Pause animations" button (saved in `localStorage` as `irs.motion`), still versions under `prefers-reduced-motion`, the same content as text, and plain steps where WebGL is missing. No API, schema or CSP change. |
| §9.7 `LoadingState` (Phase 8) | Loading screens show placeholder cards in the shape of the coming content instead of a spinner. `variant` is `cards`, `rows`, `table`, `overview`, `stats`, `form` or `text`; `heading` adds a title bar. The label is for screen readers only, and the sweep stops under `prefers-reduced-motion` or "Pause animations". |
| §8.2 Log out (Phase 8) | The Log out button opens a confirmation dialog ("Stay logged in" / "Log out"). An expired session and account deletion still log out directly. |
| §8 password fields (Phase 8) | Every password field uses `PasswordInput`: an eye button shows or hides the text. Fields start hidden. |

#### Student-matching fixes (24 Dec 2026, approved by the developer)

| Area | Change |
|---|---|
| Collaborative (§7.4d) | Two internships are similar only if at least 2 distinct students share the pair (`collaborative.min_shared_students`). If no candidate has a signal, the collaborative weight is dropped and the others are rescaled. |
| Weights (§7.5) | `weights.yaml` version 3: semantic 0.32, skill 0.08, preference 0.20, collaborative 0.40. The 0.20 preference weight is a product choice and overrides tuning (evaluation §10). |
| Preference score (§7.4c) | Stipend and duration are skipped when the source does not state them (`stipend_known`, `duration_known`); if nothing else applies the value is neutral (`preference.unknown_value`). |
| Skill score (§7.4b) | Multiplied by min(1, listed skills / 3) (`min_skills_for_full_match`); also affects applicant ranking. |
| Resume and text matching (§7.7) | Ambiguous one-word skills (C, R, Go, Swift, Spark, Excel, …) count only in list-like context; multi-word skills match across line breaks; PDF text is read in two orders with a font-relative space tolerance. |
| Import | Graduate-only titles get eligible degrees (PhD degree added, migration 0006); city aliases; work mode from location text; skills from role sections only, soft skills as preferred; some titles no longer map to a category; `Networking` alias removed. `scripts/backfill_imports.py` applies this to stored rows. |
| API (§6.4) | New `DELETE /api/v1/internships/{id}/dismiss` (undo, 204). |
| History | Dismissed and unsaved internships no longer count. Undo deletes the dismiss row, so `interactions` is not strictly append-only. Writes are serialised with an advisory lock. |
| Search | Stipend and duration filters keep imported postings whose values are unknown. |

#### India only, and more import sources (24 Dec 2026, requested by the developer)

| Area | Change |
|---|---|
| Region | The site serves India only, and the public pages, forms and API description say so. `app/ingest/india.py` decides from the location text: it must name India, or an Indian state or city; "Remote" or "APAC" alone is not enough. `scripts/remove_non_india.py` deletes imported postings outside India and the import accounts and companies left empty (a posting with applications is closed instead). A recruiter's remote posting is not checked automatically; admin approval covers it. |
| Import sources (§5.3) | `internships.source` also allows `lever`, `himalayas` (migration 0007), `ashby`, `workable`, `recruitee` (0009). `app/ingest/sources.py` is the list. All imported sources behave alike: pay, duration and deadline are unknown and hidden. The scripts are `ingest_greenhouse.py`, `ingest_lever.py`, `ingest_small_boards.py` and `ingest_himalayas.py`. |
| Duplicates | A posting with the same company and title as an open one from another source is skipped, so company boards are imported before Himalayas. |
| Himalayas terms | Its listings show a visible Himalayas link, keep the application link unchanged, are removed when expired, and are never published as JobPosting structured data. |
| Not used | SmartRecruiters (robots.txt disallows the API) and Internshala (terms forbid copying). Recruitee's documentation requires a company token from 10 Feb 2027. |
| Categories and skills | Migration 0008 adds five categories (Human Resources; Sales and Business Development; Operations and Customer Success; Product and Project Management; Legal and Compliance) and 35 skills. They are not in `reference.yaml`, so the synthetic evaluation data is unchanged. |
| Synthetic data | `SHOW_SYNTHETIC_POSTINGS` (default off) hides synthetic postings from students. `seed.py` refuses the real or a non-local database without `--allow-real-database`. Sample listings were removed from the public pages. |
| Location display | Imported remote postings show their source text; the detail page shows the listed location when it differs from the matched city. |

#### Phone layout (24 Dec 2026, requested by the developer)

| Area | Change |
|---|---|
| Touch sizes | On touch screens (`pointer: coarse`) field text is 16 px, and buttons and fields are at least 44 px tall. `tap-area` enlarges the finger area of a small link without changing its look. |
| Tables | Below 768 px, `table-stack` shows each row as a block of "label: value" lines. Each `<td>` has a `data-label`, and the table has explicit ARIA roles, because `display: block` removes the native ones. |
| Search | Below 1024 px the filters sit behind a "Filters" button that shows how many are active. |
| Menus and dialogs | The page behind the signed-in menu or a dialog does not scroll (`utils/scrollLock.js`). Escape closes a menu. The admin tabs wrap onto a second line. |
| Recommendations | The "Removed … Undo" message stays at the top of the screen while scrolling. |

#### Mobile app support (24 Dec 2026, requested by the developer)

Additions only: the website does not use them, and no existing field or endpoint changed its meaning. The app itself is designed in `docs/mobile/`.

| Area | Change |
|---|---|
| Schema (§5) | Migration 0010 adds `refresh_tokens` (`user_id`, `session_id`, `token_hash`, `expires_at`, `used_at`, `created_at`; cascades with the user). There are now 29 tables. |
| API (§6.4) | New public endpoints `POST /auth/refresh` (new access and refresh tokens) and `POST /auth/logout` (204, ends one session). There are now 60 endpoints. |
| Login (§6.4, §9.1) | `POST /auth/login` accepts `remember` (default false). With true, the answer has a `refresh_token`; otherwise that field is null. This replaces "No refresh tokens in v1" in §9.1 for the app only. |
| Token rules (§9.1) | A refresh token is random (256 bits), stored as a SHA-256 hash, valid for `REFRESH_TOKEN_DAYS` (60) and used once. A used token is accepted again for 60 seconds, for a phone that lost the answer; after that, its return ends the whole session. A password reset ends every session, and a deactivated account cannot refresh. |
| Concurrency (§9.6) | Every session change first locks the user's row, so a refresh running at the same moment cannot leave a live token behind after a logout or password reset. |
| App version (§6.4) | `GET /meta/options` also returns `min_android_build` (`MIN_ANDROID_BUILD`, default 1), so an outdated app can ask for an update. |

To run the API for the Android emulator, use a separate database with SYNTHETIC data. From `backend/`, with `DATABASE_URL` set to a local `intern_rec_mobile` that is migrated and seeded (`scripts/seed.py`), run `SHOW_SYNTHETIC_POSTINGS=1 EMBEDDER=tfidf python -m uvicorn app.main:app --port 8020`. Then run `adb reverse tcp:8020 tcp:8020`, and the emulator reaches it at `http://localhost:8020/api/v1`. (`10.0.2.2` does not work from an app on Android 17, which blocks local-network addresses without a permission.)

#### Break test fixes (1 Jan 2027)

| Area | Change |
|---|---|
| Request limits (§9) | At most 12 API requests run at once (pool 5 + 10); the rest wait. Body limits count received bytes: 256 KB, resume upload 5 MB + 64 KB. A 422 lists at most 20 errors; eligibility lists are capped (degrees and branches 50, years 5). |
| Text input | Control and invisible characters are removed (ZWJ and ZWNJ kept); blank required text is a 422, blank optional text is null. Registration refuses `? & # %` before the `@`. A constraint violation from concurrent writes is 409 `CONFLICT`. |
| Passwords (§9.1) | argon2id with 19 MiB, t=2, p=1 instead of the library defaults, at most 2 hashes at once; older hashes still verify and are rehashed at login. |
| Throttling (§9.1, NFR-09) | An attempt is counted before the password is checked: 5 failures per (e-mail, address) and 50 per e-mail in 15 minutes; per address 30 failed logins, 30 registrations and 10 forgot-password requests. Delete-account allows 5 wrong passwords. The address comes from `CLIENT_IP_HEADER`. |
| Sessions (§9.1) | A retry within the refresh grace period retires the lost token. Deactivation ends access tokens, refresh sessions and reset links for good. Forgot-password does its work after the 202. |
| Concurrency (§9.4, §9.6) | Status changes and admin decisions lock the row; student writes lock the user row; skill dictionary writes take an advisory lock. |
| Resume parsing (§7.7) | In a separate killable process: 20 s, 200 MB, 40 MB per unpacked stream, 60,000 characters per reading. One at a time, 3 may wait 5 s, then 429. No database connection is held while parsing. Skill matching ignores initials, letter lists, hobbies lines and similar ordinary text. |
| Schema data (§5) | Migration 0011 adds the skill Database Management Systems (DBMS, RDBMS). Downgrading 0002 empties the reference tables and the data using them. |
| Moderation (§6.4) | Unpublish always stores a reason; such a posting is 404 for students who had not applied and imports never reopen it. Postings of a deactivated recruiter are hidden and refuse applications. Approving a past deadline is 409 `DEADLINE_PASSED`. Changing company website or description needs an approved recruiter; rejecting a company's first registrant clears them. |
| Admin skills (§6.3) | `case_sensitive` on create, change and response; names and aliases need a letter or digit. |
| Imports (§5.3) | An unreadable job is skipped and its board closes nothing; each board is saved on its own. Closing 5 or more and over half of the open postings needs `--force`. Only http(s) links up to 500 characters; deadlines are India dates, at most 365 days ahead. |
| Recommender (§7) | The candidate is left out of its own collaborative divisor. The detail page drops the collaborative weight only when the list would, so both show the same match %. Withdrawn applications are not behaviour history. The TF-IDF fallback is refitted with the collaborative model; vector cache keys include the model name. |
| Web app | Tabs follow each other's login state; only a 401 or a deactivated account ends a session. Shortlisted, Selected and Rejected ask for confirmation. The search URL also holds `skill_name`. |
| Deployment (§8) | `deploy/constraints.txt` pins all runtime packages. One-container hosting sends the security headers on API responses, serves no `/docs` unless `API_DOCS=1` and writes no access log. Compose seeds demo data with `--allow-real-database` into its private database. |

#### Session cookie and request limits (1 Jan 2027, requested by the developer)

Replaces decision D14 and the "Token storage in the SPA" row of §9.1. The Android app is unchanged.

| Area | Change |
|---|---|
| Website session (§9.1, §9.7) | A login with the header `X-Client: web` puts the JWT in the cookie `irs_session` (`HttpOnly`, `SameSite=Strict`, `Path=/api/v1`, 60 minutes, `Secure` when `FRONTEND_BASE_URL` is https); `access_token` is then null. `localStorage` holds only a random marker, so that tabs notice a login or logout. |
| CSRF (§9.1) | The cookie counts only on requests with `X-Client: web`. Another site cannot add that header without CORS permission. `CORS_ORIGINS` refuses `*`, and is empty on Render. |
| Logout (§6.4) | `POST /auth/logout` takes an optional body and removes the cookie. If it cannot reach the server, the website asks again at the next visit. The JWT itself stays valid until it expires. |
| Request limits (§9.1) | 600 API requests per minute per address (`RATE_LIMIT_PER_MINUTE`), then 429 with `Retry-After`. 20 resume uploads per student in 15 minutes. Both are counted per process. |
| Headers | `Strict-Transport-Security` (one year) on the site, and `Cache-Control: no-store` on API responses. |

#### Reliability (1 Jan 2027, requested by the developer)

| Area | Change |
|---|---|
| Time limits (§9.2, §9.6) | The web process lets a database statement run for 15 s (`DB_STATEMENT_TIMEOUT_SECONDS`), waits 10 s for a connection or a free pool place, and lets a request queue for 10 s. Scripts and migrations have no statement limit. Running out of time, a deadlock or a lost database is 503 `SERVICE_UNAVAILABLE` with `Retry-After: 5`; the transaction is rolled back. |
| Logs (§9.3) | `LOG_FORMAT=json` (both container set-ups) writes one JSON object per line; text stays the default for development. Each request line adds the route template, `db_ms`, `db_queries` and `slow`, and is a warning if it missed its NFR target. A crash now has a request line too (status 500). Stack traces are redacted and database errors hide their values. |
| Response times (§6.4) | New `GET /admin/performance` (Admin): median, p95, server errors and target per endpoint, for its newest 500 requests, shown in the Analytics tab. It is kept in memory, so it starts again with the process. No verdict below 20 requests. Times include waiting in the queue and receiving an upload. |
| Health (§6.4) | `/health` adds `version`, the commit that is running (null outside Render). |
| Tests on every push | `.github/workflows/ci.yml` runs the backend (PostgreSQL 18), recommender, website and app suites. The QA dashboard's browser suites stay local. |
| Release (§8) | `deploy/release.py`: after the tests pass on `main`, deploy through Render's API, check the live site, and roll back if the check fails. It never rolls back across a migration, because the older code cannot start on a newer schema. Off until the developer adds the Render key. |
| Backups (§8) | `deploy/backup_db.py`: a daily `pg_dump` to the developer's PUNEY_1 USB drive, read back in full, kept 14 days. The drive is not encrypted, so each file is (AES-256; the key stays on the Mac). Not stored on GitHub, because the repository is public. A deleted account can therefore remain in a backup for up to 14 days (or longer if backups keep failing, because old ones are deleted only after a success). |
| Not added: OpenTelemetry | There is one process and one database, so a trace would show no more than the request ID and `db_ms` already do, and the free host has 0.1 CPU. Worth adding if a second service appears. |

**Interaction patterns on the website (1 January 2027).** The same patterns as the Android app (mobile design §3.2). No API change. Styles are in the "Interaction patterns" part of `index.css`; each movement has a still version for reduced motion.

| Area | Change |
|---|---|
| Internship page (§8.7) | Save and Apply are in a glass bar that stays at the bottom of the window (`action-bar`). Apply opens a dialog with the cover note and "Send application", because an application cannot be repeated. Afterwards "Track your application" replaces Apply and gets the focus. |
| Dialogs (§9.7) | Below 640 px every `Modal` is a sheet from the bottom. Its header can be dragged down to close it and gives a little when pulled up (`utils/sheetDrag.js`). Escape and the buttons still work. On a phone a text field is not focused at once, so the keyboard stays closed. |
| Recommendations (§8.6) | Only the best match is open and has a filled button; "View and apply" on the other cards is outlined in blue (`btn-outline`), so it does not look disabled. Other cards show the strongest reason and grow in place ("Skills and reasons"). |
| Pressed buttons | A light trackpad tap shows the same pressed look as a firm click: `utils/pressFeedback.js` keeps `data-pressed` for 160 ms, and the `pressed:` variant covers it and `:active`. |
| Save | Shows its result at once, goes back if the server refuses, and confirms with a pulse. The ☆/★ characters are now an icon. |
| Icons and numbers | Save, theme, password and menu icons cross-fade with a blur (`IconSwap`). Match scores, the result count and completeness roll like a counter (`RollingNumber`); the real text stays in the page for screen readers. Score bars are uncovered by a mask. |
| Corners and glass | Cards, dialogs and the action bar use `corner-shape: squircle` where the browser has it. Floating bars are solid for people who ask for less transparency. |
| Opening a page | Signed-in pages now open at the top, as the public ones did. A changed filter keeps its place. |
| Not added | Vibration on the website (no iPhone browser has it) and results while typing in Search (every pause would be a request; the app does this). |

### 10.3 Requirement → design coverage

| Requirement group | Design sections |
|---|---|
| FR-S-01, 02, FR-R-01, 02, FR-A-01 | §4.1, §6.4 Authentication, §9.1 |
| FR-S-03 to 07, 16, 17 | §4.2, §5.3 (student tables, resumes), §6.4 Student profile, §7.7, §5.6 |
| FR-S-08 to 10, FR-E-01 to 07, FR-E-10 | §4.3, §6.4 Recommendations, §7 |
| FR-S-11 to 15 | §4.4, §6.4 Internships and Applications, §9.4 |
| FR-R-03 to 10 | §4.4, §4.5, §6.4 Recruiter, §7.8, §9.4 |
| FR-A-02 to 07 | §4.5, §6.4 Admin |
| FR-E-08 | §5.3 interactions, §6.4 (`source` parameter, view rate-limit) |
| FR-E-09 | §7.7 |
| NFR-01, 02, 25 | §5.5, §7.10, §7.11 |
| NFR-04 to 10, 14 | §9.1, §9.3 |
| NFR-11 to 13 | §3.2 (`StudentFeatures`), §7.2, §7.8, §5.6 |
| NFR-15 to 17 | §8, §9.7 |
| NFR-19, 20 | §7.10, §9.2 |
| NFR-21 to 24 | §2.3, §2.4, §7.12 (seeded evaluation) |
