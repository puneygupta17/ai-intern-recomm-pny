# 02 — System Analysis

**Project:** AI-Based Internship Recommendation System (IRS)
**Phase:** 2 (System analysis), 22–28 Dec 2026
**Inputs:** `docs/00_project_plan.md`, `docs/01_requirements.md` (SRS v1.1)
**Document status:** v1.0

Contents: 1. Introduction · 2. Feasibility study · 3. Existing versus proposed system · 4. Use case model · 5. Data flow diagrams · 6. Activity diagrams · 7. Requirement traceability matrix

---

## 1. Introduction

Analysis answers two questions before design starts: **should we build this** (feasibility), and **what exactly must the system do and with what data** (use cases, data flows, activities). Every functional and non-functional requirement in the SRS is then traced forward to a design element and a test case (§7).

**Diagram notation.** All diagrams are Mermaid source, so they live in version control with the text. Mermaid has no native UML use-case or DFD notation, so this document uses these stand-ins:

| Concept | Standard notation | Used here |
|---|---|---|
| Actor (use case diagram) | Stick figure | Rectangle labelled «actor» |
| Use case | Ellipse | Stadium (rounded) shape |
| System boundary | Rectangle | Subgraph box |
| DFD process (Gane–Sarson / Yourdon) | Rounded rectangle / circle | Circle, numbered (1.0, 4.2 …) |
| DFD data store | Open-ended rectangle | Cylinder, numbered (D1, D2 …) |
| DFD external entity | Square | Rectangle |
| Activity start / end | Filled circle / bullseye | `Start` / `End` stadium nodes |
| Activity swimlane | Partition | Subgraph |

---

## 2. Feasibility study

### 2.1 Technical feasibility

**Question:** can a single developer build and run this system with free tools on a laptop, and meet the performance requirement (NFR-01: recommendations in < 2 s at p95 over 1,000 internships)?

#### Technology readiness

| Need | Chosen technology | Mature / free? | Risk |
|---|---|---|---|
| Web UI | React + Vite + Tailwind | Yes (MIT licence [VERIFY]) | Low |
| REST API | FastAPI + Pydantic + SQLAlchemy + Alembic | Yes (MIT licences [VERIFY]) | Low |
| Database | PostgreSQL 15 | Yes (PostgreSQL licence) | Low; installed locally, service not yet started |
| Semantic embeddings | sentence-transformers `all-MiniLM-L6-v2` | Yes (model licence Apache 2.0 [VERIFY]) | Medium (PyTorch dependency); **measured below** |
| Classical ML | scikit-learn, NumPy, pandas | Yes (BSD licences [VERIFY]) | Low |
| PDF text extraction | pdfplumber | Yes (MIT licence [VERIFY]) | Medium: parsing quality varies by resume layout (risk R5) |
| Containers | Docker Compose | Yes | Low; Docker is installed in Phase 8 (risk R11) |

#### Feasibility spike (real measurement)

A throwaway spike (`ml/spikes/feasibility_spike.py`) was run on **8 Dec 2026** to remove the biggest technical unknown: the speed and offline behaviour of the embedding model on a CPU.

- **Machine:** Apple M4 (arm64), 10 cores, 16 GB RAM, CPU only (no GPU or MPS).
- **Software:** Python 3.11.15, torch 2.15.0, sentence-transformers 6.3.0, numpy 2.4.6.
- **Data:** 1,000 **synthetic** template-generated internship texts and 100 synthetic profiles (seed 42).
- **Per-request work timed:** embed one profile, cosine similarity against the 1,000 cached internship embeddings, top-10 selection.

| Measurement | Run 1: default threads (4), first run | Run 2: **1 thread, network off** |
|---|---|---|
| Model load time | 1.53 s | 0.09 s (already in memory cache) |
| Embed all 1,000 internships (one-off, then cached) | 0.98 s | 1.32 s |
| Per-request latency, p50 | 2.9 ms | 2.7 ms |
| Per-request latency, **p95** | **3.3 ms** | **3.2 ms** |
| Per-request latency, max (100 requests) | 17.9 ms | 9.7 ms |
| Process memory (RSS) | 668 MB | 711 MB |
| Internship embedding matrix (1,000 × 384, float32) | 1.54 MB | 1.54 MB |
| Model files on disk | 87 MB | — |
| Works with `HF_HUB_OFFLINE=1` after first download | — | **Yes** |

**Interpretation:**
- The semantic component takes about **3 ms at p95**, which is under 0.2 % of the 2 s budget. The rest of the engine (eligibility filtering, skill overlap, preferences, collaborative lookup, explanations, database queries) has plenty of headroom.
- Running on a single thread barely changed the per-request latency. That suggests the target should hold on a slower laptop, although **this spike does not prove it**. NFR-01 will be measured on the complete engine in Phase 7.
- Memory (about 0.7 GB) is within NFR-25 (< 1.5 GB) before the web server and database layer are added. This will be re-measured in Phase 7.
- Offline operation (constraint C3) works once the model is cached.

**Limitations of the spike:** an M4 is faster than a typical student laptop; the text is synthetic and short; and only the semantic component was timed.

**Verdict:** ✅ **Technically feasible.** The highest technical risks (R6 version conflicts, R7 latency, R12 offline model) are reduced. Library versions will be pinned in Phase 4 starting from the versions above.

### 2.2 Economic feasibility

#### Costs

| Item | Cost | Note |
|---|---|---|
| Software licences | ₹0 | All open-source (§2.1) |
| Paid APIs | ₹0 | None used (constraint C1) |
| Hardware | ₹0 additional | Existing laptop |
| Model / data | ₹0 | Open model; synthetic data generated locally |
| Hosting (optional, for a public demo) | Not required | Runs locally with Docker Compose. Free hosting tiers exist but change often, so no figure is claimed here [VERIFY if a public demo is wanted]. |
| Developer effort | ~210–280 hours | 14 weeks × 15–20 h/week (plan §3.3). Not paid; shown to make the effort visible. |

The only real cost is **developer time**. To express it in money, multiply the hours by a chosen hourly rate; no market rate is assumed here.

#### Benefits (qualitative, with how each will be checked)

| Benefit | Who gains | How it will be checked |
|---|---|---|
| Less time spent searching listings | Students | Survey Q6–Q7 (current behaviour) compared with UAT observation (NFR-18) |
| Fewer applications to roles they are ineligible for | Students, recruiters | The eligibility filter makes it impossible by design (FR-E-01, BR-02) |
| Knowing which skills to learn | Students | UAT feedback on the skill-gap feature |
| Faster first-round screening | Recruiters | Interview feedback on the ranked applicant view (FR-R-08) |
| Portfolio evidence of full-stack ML engineering | Author | Completed system and honest evaluation |

**Verdict:** ✅ **Economically feasible.** There is no money cost; the effort fits the 14-week plan.

### 2.3 Operational feasibility

**Question:** will the intended users actually be able and willing to use it?

| Factor | Assessment | Evidence status |
|---|---|---|
| Students already search online | Very likely; students use online portals | **Assumption:** to be confirmed by survey Q5 |
| Students want explanations and a skill gap | Plausible; this is the main value proposition | **Assumption:** to be confirmed by survey Q11–Q13, Q18 |
| Ease of use | The flow is familiar: register → profile → list → apply. Resume upload reduces typing. | To be tested in UAT (NFR-18: ≤ 5 minutes to first recommendations) |
| Recruiter adoption | The ranked view saves screening time, but trust in a "score" is not guaranteed | **Assumption:** to be confirmed by interview Q9 |
| Admin workload | Approval queues and skill merging are simple list actions | Low risk |
| Resistance / trust | Users may distrust automated scores | Mitigated by explanations built from real component values (FR-E-04) and the fairness guarantee (NFR-11) |
| Skills needed to run the system | One `docker compose up` command plus a README | Checked in Phase 8 (NFR-23) |

**Verdict:** ⚠️ **Feasible, subject to validation.** The design addresses the expected needs, but user demand is an **assumption** until the survey and interviews are done.

### 2.4 Schedule feasibility

| Factor | Assessment |
|---|---|
| Total time | 14 weeks (8 Dec 2026 – 14 Mar 2027) for 44 functional requirements (35 Must) |
| Critical path | Design → ML → Backend → Frontend → Testing → Deployment. These phases run one after another, so a slip in any one delays the final date. |
| Holiday period | Phases 2–3 fall over Christmas and New Year. They are documentation-heavy, so they are easier to do in short sessions. |
| Work done ahead of schedule | The embedding spike (§2.1) removed a Phase 4 risk early |
| Parallel external tasks | Survey, labelling and UAT depend on other people (risk R4); they run alongside development |
| Buffer | There is no explicit buffer week. If the plan slips, "Should" requirements (9) are cut first, in reverse priority (plan §4.4). |

**Verdict:** ✅ **Feasible, with little slack.** The Should list is the safety valve.

### 2.5 Legal and ethical feasibility

| Concern | Handling |
|---|---|
| Personal data (resumes, CGPA) | Minimal collection; no protected attributes; account and resume deletion (NFR-11 to NFR-13). India's DPDP Act 2023 is relevant context [VERIFY which obligations would apply to a deployed version]. |
| Research ethics (survey, interviews) | Anonymous survey, verbal consent, aggregate reporting (requirements §3) |
| Third-party licences | All permissive open-source licences [VERIFY each licence before release] |
| Job-portal scraping | Out of scope, which avoids terms-of-service issues |
| Synthetic data honesty | Every synthetic result is labelled as synthetic |

**Verdict:** ✅ **Feasible.**

### 2.6 Overall feasibility conclusion

| Dimension | Verdict |
|---|---|
| Technical | ✅ Feasible (measured) |
| Economic | ✅ Feasible |
| Operational | ⚠️ Feasible, pending user validation |
| Schedule | ✅ Feasible, little slack |
| Legal and ethical | ✅ Feasible |

**Decision: proceed to design.**

---

## 3. Existing versus proposed system

"Existing system" means how students and recruiters work today: general job portals plus manual campus channels (requirements §7). Claims about specific platforms keep their [VERIFY] status from that section.

| Aspect | Existing system | Proposed system (IRS) |
|---|---|---|
| Finding listings | Keyword search and filters across several portals and WhatsApp groups | One ranked top-N list per student, plus search and filters |
| Matching method | Keyword or proprietary, undisclosed ranking | Hybrid: semantic + skill overlap + preferences + collaborative, with documented weights |
| Eligibility | Usually discovered after reading the listing | Hard filter before ranking; ineligible results in search are labelled with the reason |
| Explanation | Rare or partial | Every result shows matched and missing skills, matched preferences and each component's contribution |
| Skill gap | Rare or partial | Per internship, plus a summary across the top recommendations |
| Resume handling | Uploaded as an attachment; sometimes parsed | Parsed into a skill list that the student confirms |
| Recruiter screening | Manual reading, or paid ranking tools | Applicants ranked by match using job-relevant data only |
| Fairness | Not visible to users | Protected attributes not collected; tested |
| Evaluation | Proprietary | Offline metrics against baselines, published in `04_evaluation.md` |
| Cost to student | Free, with paid add-ons | Free and open-source |

**Drawbacks of the existing system** that the proposal targets: time-consuming search, applying to roles they are ineligible for, opaque ranking, no clear learning path, and noisy applicant pools.

**Limitations of the proposed system:** a small synthetic dataset, a dictionary-limited skill extractor, no real user base, and no scale testing beyond 1,000 internships.

---

## 4. Use case model

### 4.1 Actors

| Actor | Type | Description |
|---|---|---|
| Guest | Primary | Unauthenticated visitor; can register or log in |
| Student | Primary | Registered student |
| Recruiter | Primary | Registered company representative (must be approved) |
| Admin | Primary | Platform operator (created by seed script or CLI) |
| Recommendation engine | Secondary (internal subsystem) | Shown as a secondary actor where a use case depends on its output |

Student, Recruiter and Admin are all specialisations of an authenticated **User**, so they share *UC-02 Log in / log out*.

### 4.2 Use case list

| ID | Use case | Primary actor | Requirements |
|---|---|---|---|
| UC-01 | Register account | Guest | FR-S-01, FR-R-01, FR-A-01 |
| UC-02 | Log in / log out | Student, Recruiter, Admin | FR-S-02, FR-R-02, FR-A-01 |
| UC-03 | Manage profile and preferences | Student | FR-S-03, FR-S-04, FR-S-05 |
| UC-04 | Upload resume and confirm skills | Student | FR-S-06, FR-S-07, FR-E-09 |
| UC-05 | View recommendations | Student | FR-S-08, FR-E-01 to FR-E-07, FR-E-10 |
| UC-06 | View internship detail and skill gap | Student | FR-S-09, FR-S-10, FR-E-08 |
| UC-07 | Search and filter internships | Student | FR-S-11 |
| UC-08 | Save or dismiss an internship | Student | FR-S-12, FR-S-13, FR-E-08 |
| UC-09 | Apply to an internship | Student | FR-S-14, BR-01, BR-02 |
| UC-10 | Track or withdraw applications | Student | FR-S-15 |
| UC-11 | Delete resume or account | Student | FR-S-16, FR-S-17 |
| UC-12 | Manage company profile | Recruiter | FR-R-03 |
| UC-13 | Create, edit or close a posting | Recruiter | FR-R-04, FR-R-05, FR-R-06, FR-R-07 |
| UC-14 | Review ranked applicants | Recruiter | FR-R-08, FR-R-09 |
| UC-15 | Update application status | Recruiter | FR-R-10 |
| UC-16 | Approve or reject recruiter | Admin | FR-A-02 |
| UC-17 | Moderate postings | Admin | FR-A-03, FR-A-07 |
| UC-18 | Manage users | Admin | FR-A-04 |
| UC-19 | Manage skill dictionary | Admin | FR-A-05 |
| UC-20 | View analytics | Admin | FR-A-06 |

### 4.3 Use case diagrams

**Student**

```mermaid
flowchart LR
    G["«actor»<br/>Guest"]
    S["«actor»<br/>Student"]
    E["«actor»<br/>Recommendation engine"]
    subgraph IRS["IRS — student side"]
        UC01(["UC-01 Register account"])
        UC02(["UC-02 Log in / log out"])
        UC03(["UC-03 Manage profile and preferences"])
        UC04(["UC-04 Upload resume and confirm skills"])
        UC05(["UC-05 View recommendations"])
        UC06(["UC-06 View internship detail and skill gap"])
        UC07(["UC-07 Search and filter internships"])
        UC08(["UC-08 Save or dismiss internship"])
        UC09(["UC-09 Apply to internship"])
        UC10(["UC-10 Track or withdraw applications"])
        UC11(["UC-11 Delete resume or account"])
    end
    G --- UC01
    S --- UC02
    S --- UC03
    S --- UC04
    S --- UC05
    S --- UC06
    S --- UC07
    S --- UC08
    S --- UC09
    S --- UC10
    S --- UC11
    UC05 --- E
    UC04 -.->|"«extend»"| UC03
    UC09 -.->|"«include» eligibility check"| UC06
```

**Recruiter**

```mermaid
flowchart LR
    G["«actor»<br/>Guest"]
    R["«actor»<br/>Recruiter"]
    E["«actor»<br/>Recommendation engine"]
    subgraph IRS["IRS — recruiter side"]
        UC01(["UC-01 Register account"])
        UC02(["UC-02 Log in / log out"])
        UC12(["UC-12 Manage company profile"])
        UC13(["UC-13 Create, edit or close posting"])
        UC14(["UC-14 Review ranked applicants"])
        UC15(["UC-15 Update application status"])
    end
    G --- UC01
    R --- UC02
    R --- UC12
    R --- UC13
    R --- UC14
    R --- UC15
    UC14 --- E
    UC15 -.->|"«extend»"| UC14
```

**Admin**

```mermaid
flowchart LR
    A["«actor»<br/>Admin"]
    subgraph IRS["IRS — admin side"]
        UC02(["UC-02 Log in / log out"])
        UC16(["UC-16 Approve or reject recruiter"])
        UC17(["UC-17 Moderate postings"])
        UC18(["UC-18 Manage users"])
        UC19(["UC-19 Manage skill dictionary"])
        UC20(["UC-20 View analytics"])
    end
    A --- UC02
    A --- UC16
    A --- UC17
    A --- UC18
    A --- UC19
    A --- UC20
```

### 4.4 Detailed use case descriptions

Fifteen use cases that contain business logic are described in full. The remaining five (UC-03, UC-07, UC-12, UC-18, UC-20) are straightforward create/read/update screens and are summarised in §4.5.

---

#### UC-01 Register account
| Field | Description |
|---|---|
| Actor | Guest |
| Goal | Create a student or recruiter account |
| Preconditions | The guest is not logged in |
| Trigger | The guest clicks "Sign up" |
| Main flow | 1. The guest chooses a role (Student or Recruiter). 2. The guest enters name, email and password; a recruiter also enters company name, website and description. 3. The system validates the input. 4. The system checks that the email is not already registered. 5. The system hashes the password (argon2id) and creates the user. 6. **Student:** the account is *active* and the student is sent to profile setup. **Recruiter:** the account is *pending* and the recruiter sees an "awaiting approval" page. |
| Alternative flows | A1 (step 4): the email already exists → the system shows "An account with this email already exists". |
| Exceptions | E1 (step 3): invalid input (bad email, password < 8 characters) → field errors, nothing saved. E2: the request asks for the role `admin` → rejected (FR-A-01). |
| Postconditions | A user row exists with a hashed password; a recruiter's approval status is *pending* |
| Requirements | FR-S-01, FR-R-01, FR-A-01, NFR-04, NFR-07 |

#### UC-02 Log in / log out
| Field | Description |
|---|---|
| Actor | Student, Recruiter, Admin |
| Preconditions | The account exists and is not deactivated |
| Main flow | 1. The user enters email and password. 2. The system verifies the hash. 3. The system issues a JWT (60-minute expiry) that carries the user ID and role. 4. The client stores the token and redirects to the role's dashboard. 5. On logout, the client discards the token. |
| Alternative flows | A1: a pending or rejected recruiter logs in → only the approval-status page is available (FR-R-02). |
| Exceptions | E1: wrong credentials → the generic message "Invalid email or password". E2: deactivated account → "Account is deactivated". E3: 5 failed attempts within 15 minutes → HTTP 429 (NFR-09). |
| Postconditions | The client holds a valid token |
| Requirements | FR-S-02, FR-R-02, FR-A-01, NFR-05, NFR-09 |

#### UC-04 Upload resume and confirm skills
| Field | Description |
|---|---|
| Actor | Student |
| Preconditions | Logged in as a student |
| Main flow | 1. The student selects a PDF. 2. The system checks the extension, MIME type, `%PDF` header and size (≤ 5 MB). 3. The system stores the file under a random name. 4. The system extracts text with pdfplumber. 5. The system matches the text against the skill dictionary and its aliases (case-insensitive, word boundaries). 6. The system shows the extracted skills as a list the student can edit. 7. The student removes or adds skills and confirms. 8. The system saves the confirmed skills to the profile. |
| Alternative flows | A1 (step 6): no skills found → message "No known skills found; add them manually". A2: the student cancels at step 7 → the resume is kept but the profile skills are unchanged (BR-06). |
| Exceptions | E1 (step 2): not a PDF or too large → rejected with the reason. E2 (step 4): corrupt PDF, or no text layer (scanned) → "Could not read text from this PDF", and the file is discarded. |
| Postconditions | The resume is stored; the profile skills equal the confirmed set |
| Requirements | FR-S-06, FR-S-07, FR-E-09, NFR-03, NFR-08 |

#### UC-05 View recommendations
| Field | Description |
|---|---|
| Actor | Student; secondary: Recommendation engine |
| Preconditions | Logged in as a student |
| Main flow | 1. The student opens Recommendations. 2. The system loads the profile and checks it is complete enough to score. 3. The engine applies the eligibility filter. 4. The engine computes the four components for each remaining internship. 5. The engine checks the cold-start condition (< 5 interactions) and rescales the weights if needed. 6. The engine combines the components into the final score and sorts. 7. The engine diversifies the top N (at most k per company). 8. The engine builds explanations from the computed values. 9. The system logs the served list. 10. The UI shows cards with score, reasons, matched and missing skills, and Save / Apply / Dismiss. |
| Alternative flows | A1 (step 2): profile incomplete → empty list with reason `PROFILE_INCOMPLETE`; the UI links to the profile. A2 (step 3): nothing eligible → empty list with reason `NO_ELIGIBLE_INTERNSHIPS`. A3 (step 7): not enough companies → the cap is relaxed to fill N. |
| Exceptions | E1: the embedding model is unavailable → TF-IDF fallback for the semantic component, and a warning is logged (NFR-19). |
| Postconditions | The list is shown and logged |
| Requirements | FR-S-08, FR-E-01 to FR-E-07, FR-E-10, NFR-01, NFR-11, NFR-19 |

#### UC-06 View internship detail and skill gap
| Field | Description |
|---|---|
| Actor | Student |
| Preconditions | Logged in; the internship is approved |
| Main flow | 1. The student opens an internship (from recommendations, search or saved). 2. The system records a *view* interaction (at most once per hour per internship). 3. The system shows the full details and eligibility status. 4. The system computes the skill gap: missing required skills and missing preferred skills. 5. The system shows the match explanation if the internship is eligible. |
| Alternative flows | A1: the student is not eligible → the reason is shown and Apply is disabled (OI-1). A2: the internship is closed → "Applications closed". |
| Postconditions | A view interaction is recorded (subject to rate-limiting) |
| Requirements | FR-S-09, FR-S-10, FR-E-08 |

#### UC-08 Save or dismiss an internship
| Field | Description |
|---|---|
| Actor | Student |
| Main flow | 1. The student clicks Save (or Unsave) or Dismiss. 2. The system records the interaction. 3. **Save:** the internship is added to the saved list (idempotently). **Dismiss:** it is removed from current and future recommendations. |
| Postconditions | The saved list or dismissed set is updated; the interaction is recorded |
| Requirements | FR-S-12, FR-S-13, FR-E-08 |

#### UC-09 Apply to an internship
| Field | Description |
|---|---|
| Actor | Student |
| Preconditions | Logged in; viewing an internship |
| Main flow | 1. The student clicks Apply and optionally writes a cover note (≤ 1,000 characters). 2. The system checks that the posting is open and before its deadline. 3. The system checks eligibility (degree, branch, year, CGPA). 4. The system checks that there is no existing application (BR-01). 5. The system creates the application with status *applied*, records an *apply* interaction, and adds a status-history entry. 6. A confirmation is shown, and the application appears in "My applications". |
| Exceptions | E1 (step 2): closed or past the deadline → "Applications closed". E2 (step 3): ineligible → the failing rule is shown. E3 (step 4): duplicate → "You have already applied" (HTTP 409). |
| Postconditions | One application row exists with status *applied* |
| Requirements | FR-S-14, BR-01, BR-02, FR-E-08 |

#### UC-10 Track or withdraw applications
| Field | Description |
|---|---|
| Actor | Student |
| Main flow | 1. The student opens "My applications". 2. The system lists applications with status, dates and status history. 3. Optionally, the student withdraws an application. 4. The system checks that the status is *applied* or *under review*. 5. The status becomes *withdrawn* and is added to the history. |
| Exceptions | E1 (step 4): already shortlisted, selected or rejected → withdrawal is refused (OI-4). |
| Requirements | FR-S-15, BR-05 |

#### UC-11 Delete resume or account
| Field | Description |
|---|---|
| Actor | Student |
| Main flow (resume) | 1. The student clicks "Delete resume" and confirms. 2. The system deletes the file and the resume record. The confirmed skills stay on the profile. |
| Main flow (account) | 1. The student clicks "Delete account". 2. The system asks for the password as confirmation. 3. The system deletes, in one transaction, the student's applications, interactions, recommendation logs, skills, profile, resume file and user row. 4. The client is logged out. |
| Exceptions | E1: wrong password → nothing is deleted. E2: deleting the file fails after the database commit → the error is logged and the file is queued for clean-up; the account is still gone. |
| Postconditions | No database rows or files reference the user ID (NFR-12) |
| Requirements | FR-S-16, FR-S-17, NFR-12, NFR-13 |

#### UC-13 Create, edit or close a posting
| Field | Description |
|---|---|
| Actor | Recruiter (approved) |
| Main flow (create) | 1. The recruiter fills in the posting form (FR-R-04 fields). 2. The system validates it: deadline in the future, ≥ 1 required skill, stipend ≥ 0, skills from the dictionary. 3. The system saves it with status *pending approval*. 4. The posting appears in "My postings" and in the admin queue. |
| Main flow (edit) | The recruiter edits their own posting. The changes save immediately; an *open* posting stays open (OI-3). A *rejected* posting goes back to *pending approval* when resubmitted. |
| Main flow (close) | The recruiter clicks Close. The status becomes *closed*; existing applications remain (BR-09). |
| Exceptions | E1: recruiter not approved → 403. E2: editing another company's posting → 403. |
| Requirements | FR-R-04 to FR-R-07, BR-03 |

#### UC-14 Review ranked applicants
| Field | Description |
|---|---|
| Actor | Recruiter; secondary: Recommendation engine |
| Preconditions | The recruiter owns the posting |
| Main flow | 1. The recruiter opens a posting's applicants. 2. The engine computes a match score for each applicant from job-relevant data only (skills, education, semantic similarity, preferences; no collaborative component, no protected attributes, no name). 3. The system lists applicants sorted by score, with matched and missing skills. 4. The recruiter opens a profile or downloads a resume. |
| Exceptions | E1: the posting belongs to someone else → 403/404 (BR-04). |
| Requirements | FR-R-08, FR-R-09, NFR-11 |

#### UC-15 Update application status
| Field | Description |
|---|---|
| Actor | Recruiter |
| Main flow | 1. The recruiter picks a new status for an application. 2. The system checks that the transition is allowed by the state diagram (SRS §3.6). 3. The system updates the status and adds a history entry. 4. The student sees the new status. |
| Exceptions | E1: invalid transition (e.g. *rejected → shortlisted*, or any change to a *withdrawn* application) → 409 with the allowed transitions. |
| Requirements | FR-R-10, BR-05 |

#### UC-16 Approve or reject recruiter
| Field | Description |
|---|---|
| Actor | Admin |
| Main flow | 1. The admin opens the pending recruiters queue. 2. The admin reviews the company details. 3. The admin approves, or rejects with an optional reason. 4. The status updates; an approved recruiter can now post. |
| Requirements | FR-A-02 |

#### UC-17 Moderate postings
| Field | Description |
|---|---|
| Actor | Admin |
| Main flow | 1. The admin opens the pending postings queue. 2. The admin approves (→ *open*, visible to students) or rejects with a required reason. 3. At any time, the admin can unpublish an open posting (→ *closed*). |
| Requirements | FR-A-03, FR-A-07 |

#### UC-19 Manage skill dictionary
| Field | Description |
|---|---|
| Actor | Admin |
| Main flow | 1. The admin searches the skills. 2. The admin adds a skill, renames it, adds or removes aliases, or deactivates it. 3. **Merge:** the admin chooses a duplicate and a surviving skill; in one transaction the system re-points all student and internship references, folds the duplicate's name and aliases into the survivor's aliases, and removes the duplicate. |
| Exceptions | E1: the alias already belongs to another skill → rejected. E2: merge into itself → rejected. |
| Postconditions | No duplicate references remain (FR-A-05 acceptance criterion) |
| Requirements | FR-A-05, FR-E-09 |

### 4.5 Summary use cases

| ID | Summary |
|---|---|
| UC-03 Manage profile and preferences | The student edits education (validated CGPA 0–10; degree and branch from lists), adds or removes dictionary skills (aliases resolve to the canonical skill), and sets interests and preferences. Saved values feed the engine. (FR-S-03 to FR-S-05) |
| UC-07 Search and filter | The student searches by keyword and filters by location, work mode, stipend, duration, category and skill, with pagination. Ineligible results are labelled (OI-1). (FR-S-11) |
| UC-12 Manage company profile | The recruiter edits company name, website and description. (FR-R-03) |
| UC-18 Manage users | The admin lists and searches users and deactivates or reactivates them; a deactivated user's tokens are rejected. (FR-A-04) |
| UC-20 View analytics | The admin views counts by role and status, the top-10 demanded skills, and recommendation-to-application conversion. (FR-A-06) |

---

## 5. Data flow diagrams

DFDs show **how data moves**, not control flow or timing. Each level is *balanced*: the flows entering and leaving a process at one level match the flows of its child diagram at the next level.

### 5.1 Level 0 (context diagram)

```mermaid
flowchart LR
    ST["Student"]
    RC["Recruiter"]
    AD["Admin"]
    P0(("0<br/>Internship<br/>Recommendation<br/>System"))

    ST -->|"registration, profile, resume PDF, search query, save/dismiss/apply actions"| P0
    P0 -->|"recommendations with explanations, skill gap, search results, application status"| ST
    RC -->|"registration, company profile, postings, application status updates"| P0
    P0 -->|"approval status, ranked applicants, applicant profiles and resumes"| RC
    AD -->|"approval decisions, user actions, skill dictionary edits"| P0
    P0 -->|"pending queues, user lists, analytics"| AD
```

### 5.2 Level 1

Data stores:

| ID | Store | Contents |
|---|---|---|
| D1 | Users | Accounts, roles, status, password hashes |
| D2 | Profiles | Student and recruiter profiles, student skills |
| D3 | Skill dictionary | Canonical skills and aliases |
| D4 | Internships | Postings, internship skills, eligibility rules |
| D5 | Applications | Applications and status history |
| D6 | Interactions | View, save, apply and dismiss events |
| D7 | Recommendation logs | Served lists with scores and components |
| D8 | Resume files | Stored PDF files (table `resume_files`) |
| D9 | Embedding cache | Internship vectors (profile vectors are computed per request; see `03_design.md` §7.10) |

```mermaid
flowchart TB
    ST["Student"]
    RC["Recruiter"]
    AD["Admin"]

    P1(("1.0<br/>Manage<br/>accounts"))
    P2(("2.0<br/>Manage profile<br/>and resume"))
    P3(("3.0<br/>Manage<br/>internships"))
    P4(("4.0<br/>Generate<br/>recommendations"))
    P5(("5.0<br/>Manage<br/>applications"))
    P6(("6.0<br/>Administer<br/>and report"))

    D1[("D1 Users")]
    D2[("D2 Profiles")]
    D3[("D3 Skill dictionary")]
    D4[("D4 Internships")]
    D5[("D5 Applications")]
    D6[("D6 Interactions")]
    D7[("D7 Recommendation logs")]
    D8[("D8 Resume files")]
    D9[("D9 Embedding cache")]

    ST -->|"credentials"| P1
    RC -->|"credentials, company details"| P1
    P1 -->|"token, account status"| ST
    P1 -->|"token, approval status"| RC
    P1 <-->|"user record"| D1
    ST -->|"delete-account request"| P1
    P1 -->|"delete student data"| D2
    P1 -->|"delete applications"| D5
    P1 -->|"delete interactions"| D6
    P1 -->|"delete logs"| D7
    P1 -->|"delete resume file"| D8

    ST -->|"profile data, resume PDF, confirmed skills"| P2
    P2 -->|"extracted skills, saved profile"| ST
    P2 <-->|"profile, student skills"| D2
    D3 -->|"skill names and aliases"| P3
    D3 -->|"skill names and aliases"| P2
    P2 <-->|"PDF file, delete"| D8

    RC -->|"posting details, close request"| P3
    P3 -->|"posting status"| RC
    ST -->|"search query, filters"| P3
    P3 -->|"search results with eligibility labels"| ST
    P3 <-->|"internship records"| D4

    ST -->|"recommendation request, save/dismiss/view"| P4
    P4 -->|"ranked list, explanations, skill gap"| ST
    D2 -->|"profile, skills"| P4
    D4 -->|"open internships"| P4
    D5 -->|"applied internships"| P4
    P4 <-->|"interactions"| D6
    P4 -->|"served list"| D7
    P4 <-->|"internship vectors"| D9

    ST -->|"application, withdrawal"| P5
    P5 -->|"application status"| ST
    RC -->|"status updates"| P5
    P5 -->|"ranked applicants, profiles, resumes"| RC
    D8 -->|"resume file"| P5
    P5 <-->|"application records"| D5
    P5 -->|"apply interaction"| D6
    D4 -->|"eligibility rules"| P5
    D2 -->|"applicant profiles"| P5

    AD -->|"approvals, user actions, skill edits"| P6
    P6 -->|"queues, user lists, analytics"| AD
    P6 <-->|"status changes"| D1
    P6 <-->|"posting approvals"| D4
    P6 <-->|"skills, aliases, merges"| D3
    D5 -->|"application counts"| P6
    D7 -->|"served lists"| P6
```

Applicant ranking (FR-R-08) is computed inside 5.0 using the same scoring code as 4.0 (without the collaborative component); this is shown as a shared module in the Phase 3 component diagram.

### 5.3 Level 2: process 2.0 Manage profile and resume

Account deletion (UC-11) belongs to process 1.0, because it removes data from stores that 2.0 does not touch (D1, D5, D6, D7); 1.0 is plain create/delete logic and needs no Level 2 diagram. Process 2.6 handles resume deletion only.

```mermaid
flowchart TB
    ST["Student"]
    D2[("D2 Profiles")]
    D3[("D3 Skill dictionary")]
    D8[("D8 Resume files")]

    P21(("2.1<br/>Edit profile and<br/>preferences"))
    P22(("2.2<br/>Validate<br/>upload"))
    P23(("2.3<br/>Extract<br/>text"))
    P24(("2.4<br/>Match and<br/>normalise skills"))
    P25(("2.5<br/>Confirm and<br/>save skills"))
    P26(("2.6<br/>Delete<br/>resume"))

    ST -->|"profile data"| P21
    P21 -->|"saved profile"| ST
    P21 <-->|"profile, skills"| D2
    D3 -->|"canonical skill for alias"| P21

    ST -->|"resume PDF"| P22
    P22 -->|"rejection reason"| ST
    P22 -->|"valid PDF"| D8
    P22 -->|"valid PDF"| P23
    P23 -->|"unreadable-PDF error"| ST
    P23 -->|"plain text"| P24
    D3 -->|"skills and aliases"| P24
    P24 -->|"candidate skills"| ST
    ST -->|"confirmed skills"| P25
    P25 -->|"student skills"| D2

    ST -->|"delete request"| P26
    P26 -->|"remove file"| D8
    P26 -->|"remove resume record"| D2
```

### 5.4 Level 2: process 4.0 Generate recommendations

```mermaid
flowchart TB
    ST["Student"]
    D2[("D2 Profiles")]
    D4[("D4 Internships")]
    D5[("D5 Applications")]
    D6[("D6 Interactions")]
    D7[("D7 Recommendation logs")]
    D9[("D9 Embedding cache")]
    CF[/"Weights config file"/]

    P41(("4.1<br/>Build profile<br/>representation"))
    P42(("4.2<br/>Filter<br/>eligibility"))
    P43(("4.3<br/>Compute score<br/>components"))
    P44(("4.4<br/>Combine scores<br/>and cold start"))
    P45(("4.5<br/>Diversify<br/>top N"))
    P46(("4.6<br/>Build<br/>explanations"))
    P47(("4.7<br/>Log and record<br/>interactions"))

    ST -->|"recommendation request"| P41
    D2 -->|"profile, skills, preferences"| P41
    P41 -->|"profile representation"| P42
    D4 -->|"open internships, eligibility rules"| P42
    D5 -->|"applied internships"| P42
    D6 -->|"dismissed internships"| P42
    P42 -->|"eligible internships"| P43
    D9 -->|"internship vectors"| P43
    D6 -->|"interaction matrix"| P43
    P43 -->|"four component scores"| P44
    D6 -->|"student interaction count"| P44
    CF -->|"weights, threshold"| P44
    P44 -->|"ranked list with final scores"| P45
    CF -->|"N, k"| P45
    P45 -->|"top N"| P46
    P46 -->|"recommendations with explanations"| ST
    P46 -->|"served list"| P47
    P47 -->|"log entry"| D7
    ST -->|"save / dismiss / view"| P47
    P47 -->|"interaction"| D6
```

The weights config file is drawn as a separate shape because it is configuration, not a business data store.

**Balancing check:** in Level 1, process 4.0 receives *recommendation request, save/dismiss/view* from the Student, reads D2, D4, D5, D6 and D9, and writes D6, D7 and D9 (internship vectors are written to D9 when a posting changes). Its Level 2 child has the same external flows. D5 is read in 4.2 for already-applied internships.

---

## 6. Activity diagrams

### 6.1 Registration

```mermaid
flowchart TD
    start(["Start"]) --> A1["Open sign-up page"]
    A1 --> A2{"Role?"}
    A2 -->|"Student"| A3["Enter name, email, password"]
    A2 -->|"Recruiter"| A4["Enter name, email, password,<br/>company name, website, description"]
    A3 --> V{"Input valid?"}
    A4 --> V
    V -->|"No"| VE["Show field errors"] --> A2
    V -->|"Yes"| D{"Email already<br/>registered?"}
    D -->|"Yes"| DE["Show 'account exists'"] --> A1
    D -->|"No"| H["Hash password (argon2id)<br/>and create user"]
    H --> R{"Role?"}
    R -->|"Student"| S1["Status = active"] --> S2["Go to profile setup"] --> fin(["End"])
    R -->|"Recruiter"| R1["Status = pending"] --> R2["Show 'awaiting admin approval'"]
    R2 --> R3["Admin reviews in queue"]
    R3 --> R4{"Approved?"}
    R4 -->|"Yes"| R5["Recruiter can post internships"] --> fin
    R4 -->|"No"| R6["Show rejection reason"] --> fin
```

### 6.2 Recommendation generation

```mermaid
flowchart TD
    start(["Start: student opens Recommendations"]) --> L["Load profile, skills, preferences"]
    L --> C{"Profile has skills<br/>or interests?"}
    C -->|"No"| E1["Return empty list,<br/>reason PROFILE_INCOMPLETE"] --> fin(["End"])
    C -->|"Yes"| F["Eligibility filter:<br/>open, approved, before deadline,<br/>degree, branch, year, CGPA,<br/>not applied, not dismissed"]
    F --> N{"Any eligible<br/>internships?"}
    N -->|"No"| E2["Return empty list,<br/>reason NO_ELIGIBLE_INTERNSHIPS"] --> fin
    N -->|"Yes"| M{"Embedding model<br/>available?"}
    M -->|"Yes"| SEM["Semantic = cosine of embeddings"]
    M -->|"No"| TF["Semantic = TF-IDF cosine;<br/>log warning"]
    SEM --> SK
    TF --> SK
    SK["Compute skill match<br/>and preference match"] --> CS{"Interactions >= 5?"}
    CS -->|"Yes"| CO["Compute collaborative signal;<br/>use all 4 weights"]
    CS -->|"No"| RW["Cold start: drop collaborative,<br/>rescale other weights to sum 1"]
    CO --> FS["final = sum of weight x component"]
    RW --> FS
    FS --> SO["Sort by final score"]
    SO --> DV["Diversify: at most k per company in top N<br/>(relax if not enough companies)"]
    DV --> EX["Build explanations from computed values:<br/>matched/missing skills, matched preferences,<br/>component contributions"]
    EX --> LG["Write recommendation log"]
    LG --> SH["Show cards: score, reasons,<br/>skills, Save / Apply / Dismiss"]
    SH --> fin
```

### 6.3 Application (student applies, recruiter processes)

```mermaid
flowchart TD
    subgraph Student
        S0(["Start"]) --> S1["Open internship detail"]
        S1 --> S2["Click Apply, optional cover note"]
        S9["See status in My applications"]
        SW{"Withdraw?"}
    end
    subgraph System
        Y1{"Open and before<br/>deadline?"}
        Y2{"Eligible?"}
        Y3{"Already applied?"}
        Y4["Create application (applied),<br/>record apply interaction,<br/>add history entry"]
        YX["Show error with reason"]
        YW{"Status is applied<br/>or under review?"}
        YW1["Status = withdrawn"]
        YW2["Refuse withdrawal"]
    end
    subgraph Recruiter
        R1["Review ranked applicants"]
        R2{"Decision"}
        R3["Update status per state diagram"]
    end

    S2 --> Y1
    Y1 -->|"No"| YX
    Y1 -->|"Yes"| Y2
    Y2 -->|"No"| YX
    Y2 -->|"Yes"| Y3
    Y3 -->|"Yes"| YX
    Y3 -->|"No"| Y4
    YX --> E0(["End"])
    Y4 --> S9
    Y4 --> R1
    R1 --> R2
    R2 -->|"under review / shortlisted /<br/>selected / rejected"| R3
    R3 --> S9
    S9 --> SW
    SW -->|"No"| E0
    SW -->|"Yes"| YW
    YW -->|"Yes"| YW1 --> S9
    YW -->|"No"| YW2 --> S9
```

---

## 7. Requirement traceability matrix

Every requirement in the SRS traces to a use case, a **planned** design element, and a test case.

- **Design elements were finalised in Phase 3** (`03_design.md`, §6 API and §5 database). Changes from the provisional Phase 2 version are listed in `03_design.md` §10.2.
- **Test cases are planned here** and get written in full (steps, expected, actual, status) in Phase 7 (`05_testing.md`). The test type says where the test lives: *unit* (pytest/Vitest), *API* (pytest + HTTP client), *UI* (React Testing Library), *perf*, *manual*, or *eval* (offline evaluation script).

API paths below are relative to `/api/v1`.

### 7.1 Functional requirements

| Req | Use case | Design element (planned) | Test case | Type |
|---|---|---|---|---|
| FR-S-01 | UC-01 | `POST /auth/register`; `users`, `student_profiles` | TC-001 | API |
| FR-S-02 | UC-02 | `POST /auth/login`; JWT security module | TC-002 | API |
| FR-S-03 | UC-03 | `PUT /students/me/profile`; `student_profiles` | TC-003 | API |
| FR-S-04 | UC-03 | `PUT /students/me/skills`; `student_skills`, skill normaliser | TC-004 | API, unit |
| FR-S-05 | UC-03 | `PUT /students/me/preferences`; `student_profiles` | TC-005 | API |
| FR-S-06 | UC-04 | `POST /students/me/resume`; upload validator, resume storage | TC-006 | API |
| FR-S-07 | UC-04 | `POST /students/me/resume/confirm`; `student_skills` | TC-007 | API, UI |
| FR-S-08 | UC-05 | `GET /students/me/recommendations`; recommendation service | TC-008 | API, UI |
| FR-S-09 | UC-06 | `GET /internships/{id}/skill-gap`; skill-gap function | TC-009 | unit, API |
| FR-S-10 | UC-06 | `GET /students/me/skill-gap`; skill-gap aggregator | TC-010 | unit, API |
| FR-S-11 | UC-07 | `GET /internships` (search, filters, pagination, eligibility labels) | TC-011 | API |
| FR-S-12 | UC-08 | `PUT`/`DELETE /internships/{id}/save`; `interactions` | TC-012 | API |
| FR-S-13 | UC-08 | `POST` and `DELETE /internships/{id}/dismiss`; `interactions` (hides from recommendations only; does not block applying, design §10.2) | TC-013 | API |
| FR-S-14 | UC-09 | `POST /internships/{id}/applications`; `applications` | TC-014 | API |
| FR-S-15 | UC-10 | `GET /students/me/applications`, `POST /applications/{id}/withdraw` | TC-015 | API |
| FR-S-16 | UC-11 | `DELETE /students/me/resume`; resume storage | TC-016 | API |
| FR-S-17 | UC-11 | `POST /students/me/delete-account`; cascading delete service | TC-017 | API |
| FR-R-01 | UC-01 | `POST /auth/register` (role recruiter); `recruiter_profiles` | TC-018 | API |
| FR-R-02 | UC-02 | Approval-status dependency on recruiter routes | TC-019 | API |
| FR-R-03 | UC-12 | `PUT /recruiters/me`; `recruiter_profiles` | TC-020 | API |
| FR-R-04 | UC-13 | `POST /recruiter/internships`; `internships`, `internship_skills` | TC-021 | API |
| FR-R-05 | UC-13 | `PATCH /recruiter/internships/{id}`; ownership check | TC-022 | API |
| FR-R-06 | UC-13 | `POST /recruiter/internships/{id}/close` | TC-023 | API |
| FR-R-07 | UC-13 | `GET /recruiter/internships` (with applicant counts) | TC-024 | API |
| FR-R-08 | UC-14 | `GET /recruiter/internships/{id}/applicants`; applicant ranker | TC-025 | API, unit |
| FR-R-09 | UC-14 | `GET /recruiter/applications/{id}/resume`; ownership check | TC-026 | API |
| FR-R-10 | UC-15 | `PATCH /recruiter/applications/{id}/status`; status state machine | TC-027 | unit, API |
| FR-A-01 | UC-01, UC-02 | Seed/CLI admin creation; register endpoint rejects `admin` | TC-028 | API |
| FR-A-02 | UC-16 | `POST /admin/recruiters/{id}/approve` and `/reject` | TC-029 | API |
| FR-A-03 | UC-17 | `POST /admin/internships/{id}/approve` and `/reject` | TC-030 | API |
| FR-A-04 | UC-18 | `GET /admin/users`, `PATCH /admin/users/{id}`; token check of user status | TC-031 | API |
| FR-A-05 | UC-19 | `/admin/skills` CRUD, `POST /admin/skills/{id}/merge`; `skills`, `skill_aliases` (unique `lower(alias)`, one skill per normalised key; design §10.2) | TC-032 | API, unit |
| FR-A-06 | UC-20 | `GET /admin/analytics`; analytics queries (conversion defined in design §10.2) | TC-033 | API |
| FR-A-07 | UC-17 | `POST /admin/internships/{id}/unpublish` | TC-034 | API |
| FR-E-01 | UC-05 | Recommender: eligibility filter | TC-035 | unit |
| FR-E-02 | UC-05 | Recommender: component scorers and hybrid combiner | TC-036 | unit |
| FR-E-03 | UC-05 | Recommender: cold-start weight rescaling | TC-037 | unit |
| FR-E-04 | UC-05 | Recommender: explanation builder | TC-038 | unit |
| FR-E-05 | UC-05 | Recommender: diversifier | TC-039 | unit |
| FR-E-06 | UC-05 | `ml/config/weights.yaml`; config loader | TC-040 | unit |
| FR-E-07 | UC-05 | `recommendation_logs` writer | TC-041 | API |
| FR-E-08 | UC-06, UC-08, UC-09 | `interactions` writer with view rate-limit | TC-042 | unit, API |
| FR-E-09 | UC-04 | Resume parser (pdfplumber) + skill normaliser; `skills.case_sensitive` for short names | TC-043 | unit, eval |
| FR-E-10 | UC-05 | Recommendation service empty-result reasons | TC-044 | API, UI |

### 7.2 Non-functional requirements

| Req | Use case | Design element (planned) | Test case | Type |
|---|---|---|---|---|
| NFR-01 | UC-05 | Cached embeddings, vectorised scoring | TC-045 | perf |
| NFR-02 | All | DB indexes, pagination | TC-046 | perf |
| NFR-03 | UC-04 | Resume parser | TC-047 | perf |
| NFR-04 | UC-01, UC-02 | Password hashing module (argon2id) | TC-048 | unit |
| NFR-05 | UC-02 | JWT issue and verify, auth dependency | TC-049 | API |
| NFR-06 | All | Role and ownership dependencies | TC-050 | API (matrix) |
| NFR-07 | All | Pydantic request schemas | TC-051 | API |
| NFR-08 | UC-04 | Upload validator, storage path outside static root | TC-052 | API |
| NFR-09 | UC-02 | Login attempt limiter | TC-053 | API |
| NFR-10 | — | `.env` config, `.gitignore`, secret scan | TC-054 | manual |
| NFR-11 | UC-05, UC-14 | Recommender input feature whitelist | TC-055 | unit |
| NFR-12 | UC-11 | Cascading delete service | TC-056 | API |
| NFR-13 | UC-11 | Resume storage delete | TC-057 | API |
| NFR-14 | All | Logging configuration with redaction | TC-058 | unit, manual |
| NFR-15 | All | Tailwind responsive layouts | TC-059 | browser (`qa/tests/test_layout.py`) |
| NFR-16 | All | Accessible components, focus styles | TC-060 | browser (`qa/tests/test_a11y.py`), UI, manual (Lighthouse) |
| NFR-17 | All | Shared loading, empty and error components | TC-061 | UI |
| NFR-18 | UC-01 to UC-05 | Onboarding flow | TC-062 | manual (UAT) |
| NFR-19 | UC-05 | TF-IDF fallback in the semantic scorer | TC-063 | unit |
| NFR-20 | All | Global exception handlers, error schema | TC-064 | API |
| NFR-21 | — | pytest-cov configuration | TC-065 | coverage report |
| NFR-22 | — | Pinned requirement files, ruff and ESLint configs | TC-066 | manual (script) |
| NFR-23 | — | `docker-compose.yml`, README | TC-067 | manual |
| NFR-24 | — | Seeded generator and evaluation scripts | TC-068 | eval |
| NFR-25 | — | Single model instance loaded at start-up | TC-069 | perf |

### 7.3 Business rules

| Rule | Enforced in (planned) | Tested by |
|---|---|---|
| BR-01 | Unique constraint (student, internship) on `applications` + API check | TC-070 |
| BR-02 | Apply service checks (status, deadline, eligibility) | TC-071 |
| BR-03 | Recruiter approval dependency; student queries show only approved, open postings | TC-072 |
| BR-04 | Ownership dependency on recruiter routes | TC-073 |
| BR-05 | Application and posting state machines | TC-074 |
| BR-06 | Resume confirm step: extracted skills are held until confirmed | TC-075 |
| BR-07 | Register schema allows only student and recruiter | TC-076 |
| BR-08 | `NUMERIC(4,2)` column + check constraint + schema validation | TC-077 |
| BR-09 | Close service leaves applications unchanged | TC-078 |

### 7.4 Automated tests after Phase 5

The TC-xx cases are written up in Phase 7. The automated tests that already exercise them live here (`ml/tests/` for the recommender, `backend/tests/` for the API):

| Requirements | Backend test module (`backend/tests/`) |
|---|---|
| FR-S-01, FR-S-02, FR-R-01, FR-R-02 (login part), FR-A-01, FR-A-04 (token check), NFR-05, NFR-09, BR-07 | `api/test_auth.py`, `unit/test_security.py` |
| FR-S-03 to FR-S-07, FR-S-16, FR-S-17, NFR-08, NFR-12, NFR-13, BR-06, BR-08 | `api/test_profile_resume.py`, `unit/test_helpers.py`, `unit/test_db_hooks.py` |
| FR-S-09, FR-S-11 to FR-S-13, FR-E-08, BR-03 | `api/test_internships.py` |
| FR-S-14, FR-S-15, FR-R-08 to FR-R-10, BR-01, BR-02, BR-04, BR-05, BR-09, NFR-11 (applicant ranking) | `api/test_applications.py`, `unit/test_helpers.py` |
| FR-R-02 to FR-R-07, NFR-06 | `api/test_recruiter.py` |
| FR-A-02 to FR-A-07 | `api/test_admin.py` |
| FR-S-08, FR-S-10, FR-E-01, FR-E-03 to FR-E-05, FR-E-07, FR-E-10 (through the API) | `api/test_recommendations.py` |
| NFR-19, NFR-25, design §7.10 vector cache | `api/test_engine.py` |
| NFR-01 to NFR-03 (monitoring), NFR-14, NFR-20, design §10.2 Reliability | `api/test_reliability.py` |
| NFR-14, NFR-20, design §9.2/§9.3 | `api/test_platform.py`, `unit/test_helpers.py` |
| NFR-05, NFR-06 (Phase 7: every endpoint read from the OpenAPI schema × no token and each role) | `api/test_access_matrix.py` |

### 7.5 Frontend tests after Phase 6

Component and page tests run against a mocked API (`frontend/src/test/`, Vitest and Testing Library). `live.test.jsx` drives the real app against a running backend with the synthetic demo data and runs only when `LIVE_API=1`.

| Requirements | Frontend test file (`frontend/src/test/`) |
|---|---|
| FR-S-02, NFR-06 (client route guard; the server still enforces access) | `auth.test.jsx` |
| NFR-20 (error envelope mapped on the client), 401 handling | `client.test.js` |
| NFR-17 (loading, empty and error states), stale-response handling | `useApi.test.jsx`, `studentPages.test.jsx` |
| FR-S-04, FR-E-04, NFR-16 (score bar text, labelled dialog, keyboard combobox) | `components.test.jsx` |
| FR-S-08, FR-S-09, FR-S-11, FR-S-13 to FR-S-15, FR-S-17, FR-E-08 (`source` passed), OI-1, OI-4 | `studentPages.test.jsx` |
| FR-R-02, FR-R-04, FR-R-06, FR-R-08, FR-R-10, FR-A-03, NFR-11 (fairness note), NFR-16 (tab keys) | `staffPages.test.jsx` |
| Posting rules, design §9.4 transitions, profile checklist | `units.test.js` |
| FR-S-02 (session restored from the stored token, token dropped on logout or when refused) | `authProvider.test.jsx` |
| FR-S-01, FR-R-01, FR-S-03 to FR-S-07, FR-S-12, FR-A-04, FR-A-05 (skill rename), BR-06, BR-07, BR-08, NFR-08 (client-side checks) | `morePages.test.jsx` |

NFR-15 (layout at 360/768/1440 px) and the keyboard and axe-core parts of NFR-16 are checked in a real browser by the suites in `qa/`. Not yet checked: the NFR-16 Lighthouse target (`docs/05_testing.md` §6).

### 7.6 Recommender tests (Phase 4, mapped in Phase 7)

The recommender is a pure package, so its tests (`ml/tests/`) run without a database or web server. The backend tests then call the same code through the API.

| Requirements | Recommender test module (`ml/tests/`) |
|---|---|
| FR-E-01, BR-02 (the eligibility rules, deadline day and missing-data cases) | `test_eligibility.py` |
| FR-E-02 to FR-E-06, FR-E-10, FR-R-08 (applicant ranking ignores behaviour) | `test_hybrid.py` |
| FR-E-02 (skill, semantic and preference scorers), FR-S-05 (preferences used in scoring) | `test_scorers.py` |
| FR-E-02 (collaborative component), FR-E-05 (company cap) | `test_collaborative_diversify.py` |
| FR-S-04 (alias resolution), FR-E-09 (dictionary matching on word boundaries), FR-A-05 (alias collisions refused) | `test_skills.py` |
| FR-E-09 (ambiguous skill names need list context; spacing and columns in PDFs) | `test_skill_context.py` |
| NFR-11 (feature whitelist), NFR-19 (TF-IDF fallback), FR-E-09 (PDF text), NFR-08 (corrupt or wrong file) | `test_fairness_resume.py` |
| NFR-24 (same seed gives the same files), generator and engine agree on eligibility | `test_datagen.py` |
| Evaluation metrics (hand-computed NDCG, precision, recall, AP, coverage), split without leakage | `test_metrics_split.py` |

The full TC-001 to TC-078 write-ups (steps, expected, actual, status) are in `docs/05_testing.md` §4.

### 7.7 Coverage check

| Category | In SRS | In this matrix |
|---|---|---|
| Functional (FR) | 44 | 44 |
| Non-functional (NFR) | 25 | 25 |
| Business rules (BR) | 9 | 9 |

Break test fixes (1 January 2027, design §10.2) added tests in `backend/tests/` (`test_auth_hardening`, `test_request_limits`, `test_resume_safety`, `test_moderation_races`, `test_moderation_rules`, `test_import_hardening`, `test_script_hardening`, `test_match_score`, `test_deploy_files`), `ml/tests/` (`test_pdf_limits`, `test_skill_false_positives`, `test_break_fixes`) and `frontend/src/test/` (`sessionFixes`, `staffFixes`). They extend the coverage of the requirements above; no requirement changed.
