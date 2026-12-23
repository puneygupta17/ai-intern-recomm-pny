# 01 — Requirements

**Project:** AI-Based Internship Recommendation System
**Phase:** 1 (Requirement gathering), 15–21 Dec 2026
**Document status:** v1.1. Open issues are resolved (§4.1); elicitation results are pending (see §6).

This document has two parts:

- **Part A — Requirement gathering:** stakeholders, personas, elicitation instruments (a questionnaire and an interview guide for the author to run) and a study of existing systems.
- **Part B — Software Requirements Specification (SRS)** in the structure of IEEE Std 830-1998.

> **Honesty rules for this document.** Personas are *proto-personas*: assumptions written before any research, to be checked against real survey and interview data. The results sections are **blank until real responses are collected**. Statements about third-party products are marked **[VERIFY]** where the author must confirm them personally (for example with dated screenshots) before they go into the final report.

---

# Part A — Requirement gathering

## 1. Stakeholders

| Stakeholder | Type | Main interest | Influence on requirements |
|---|---|---|---|
| Students (UG/PG) | Primary user | Find suitable internships quickly; know which skills they lack | High: the core user |
| Recruiters (startup founders, HR staff, team leads) | Primary user | Get fewer, better-matched applicants; post roles easily | High |
| Platform admin | Primary user | Keep listings and recruiters genuine; manage the skill list; see usage | Medium |
| College training and placement cell | Secondary | Better placement outcomes; visibility of student readiness | Low (outside this release; possible future scope) |
| Project author (developer) | Internal | A working, explainable, well-documented system | High on technical constraints |
| Reviewers / interviewers (CV audience) | Indirect | Evidence of sound engineering and honest evaluation | Shapes documentation and evaluation quality |

## 2. User personas (proto-personas, to be validated)

These are **assumption-based** and fictional. They make design discussions concrete. §6 records whether the survey and interviews support them.

### P1 — Aditi, 3rd-year B.Tech CSE student
- CGPA 8.1; knows Python, SQL and some React; wants a remote web-development or data internship with a stipend of at least ₹10,000/month.
- **Pain points:** scrolls through hundreds of listings; many turn out to need "final-year only" or a skill she doesn't have, which she discovers only after reading the full description.
- **Needs:** a short ranked list she is eligible for, and a clear answer to "what should I learn next?".

### P2 — Rohan, 2nd-year B.Tech ECE student moving into software
- CGPA 7.2; knows C, MATLAB and basic Python; unsure which software roles fit him.
- **Pain points:** keyword search returns either nothing or irrelevant results; his resume doesn't use the "right" words.
- **Needs:** recommendations based on meaning rather than exact keywords, a resume parser that picks up his skills, and a skill gap that shows how close he is.

### P3 — Meera, HR lead at a 40-person startup
- Posts 3–5 internships per semester and receives hundreds of applications for each.
- **Pain points:** most applicants lack the required skills or the eligibility; screening takes hours.
- **Needs:** applicants ranked by match, with matched and missing skills visible at a glance.

### P4 — Vikram, platform administrator
- Runs the platform part-time.
- **Pain points:** fake recruiters, spam postings, and messy skill names ("ReactJS", "React.js", "react").
- **Needs:** approval queues, a skill dictionary with aliases, and simple usage numbers.

## 3. Elicitation methods

| # | Method | Purpose | Participants | Target sample | Status |
|---|---|---|---|---|---|
| E1 | **Online questionnaire** (Google Forms or similar) | Measure how students search today, their pain points, and how much they want explanations and skill gaps | Students | ≥ 30 responses (convenience sample) | Instrument ready (§4); **not yet run** |
| E2 | **Semi-structured interviews** | Understand screening practice and what "a good match" means to recruiters | Recruiters / hiring staff | 3–5 interviews, 20–30 min each | Guide ready (§5); **not yet run** |
| E3 | **Study of existing systems** | Find common features and gaps in current platforms | Desk research by the author | 4 platforms + manual campus process | Draft in §7; items marked [VERIFY] |
| E4 | **Brainstorming / domain analysis** | Derive requirements from the project brief and the author's own experience as a student | Author | — | Done (reflected in the SRS) |
| E5 | **Prototyping** (wireframes in Phase 3, working UI in Phase 6) | Confirm requirements by showing users something concrete | 3–5 students | — | Planned |

**Why these methods:** a questionnaire reaches many students cheaply and gives numbers. Interviews suit recruiters because there are few of them and their screening practice needs open-ended questions. Studying existing systems avoids reinventing what already works. Prototyping catches misunderstood requirements early.

**Ethics:** participation is voluntary and anonymous. No names, emails or phone numbers are collected in the questionnaire. Interviewees are asked for verbal consent before notes are taken, and they are not named in the report unless they agree in writing.

## 4. Student questionnaire (instrument E1)

*Paste into Google Forms. Expected time: 5–7 minutes. Suggested question types are shown in brackets.*

**Introduction text:**
> This anonymous survey is part of a student software project on internship recommendations. It takes about 5 minutes. No personal identifying information is collected, and you can stop at any time. Responses will be reported only in aggregate. By continuing, you agree to take part.

### Section A — About you
1. Which degree are you pursuing? [Multiple choice: B.Tech/B.E., BCA, B.Sc, MCA, M.Tech, MBA, Other]
2. Which year are you in? [1st, 2nd, 3rd, 4th, 5th, Postgraduate]
3. What is your branch or discipline? [Short text]
4. Have you done an internship before? [None, 1, 2, 3 or more]

### Section B — How you search today
5. Where do you look for internships? Select all that apply. [Checkboxes: Internshala, LinkedIn, Naukri, Unstop, college placement cell, WhatsApp/Telegram groups, company career pages, friends/seniors, Other]
6. In a typical search, roughly how many listings do you read before applying to one? [1–5, 6–15, 16–30, 30+]
7. How many hours a week do you spend searching for internships during peak season? [< 1, 1–3, 3–6, 6+]
8. How often do you find, *after reading a listing*, that you are not eligible (year, branch, CGPA)? [Likert 1–5: Never → Very often]
9. How often do you apply without being sure you have the required skills? [Likert 1–5]
10. What frustrates you most when searching for internships? [Paragraph]

### Section C — What would help
Rate how useful each feature would be. [Likert 1–5: Not useful → Extremely useful]
11. A short list of internships ranked for my profile
12. An explanation of **why** each internship was recommended
13. A list of the skills I am **missing** for an internship
14. Automatically reading my skills from my resume
15. Hiding internships I am not eligible for
16. Filters for location, remote/onsite, stipend and duration

17. Which matters most when you choose an internship? Rank the top 3. [Ranking grid: skills/learning, stipend, company brand, location/remote, duration, chance of a PPO, Other]
18. Would you trust a recommendation more if it showed a match score with reasons? [Yes, No, Not sure]
19. Is there any personal information you would **not** want a recommendation system to use? [Paragraph]
20. Any other feature you would want? [Paragraph]

**Analysis plan:** Q6–Q9 use frequency tables and medians. Q11–Q16 use the mean and median Likert score and the % rating 4–5. Q10, Q19 and Q20 use thematic coding (group answers into themes and count them). No inferential statistics will be claimed from a convenience sample.

## 5. Recruiter interview guide (instrument E2)

*Semi-structured, 20–30 minutes. Follow the main questions; use the probes only if needed.*

**Opening (2 min):**
> Thank you for your time. I'm building a student project that recommends internships to students and ranks applicants for recruiters. I'd like to understand how you hire interns today. I won't record audio; I'll take written notes, and you won't be named without your permission. Is that okay?

### Context
1. What is your role, and roughly how many interns do you hire each year?
2. Where do you post internships today?

### Current screening process
3. Walk me through what happens from posting an internship to selecting an intern.
4. Roughly how many applications do you get per posting, and what fraction are a reasonable fit?
   - *Probe:* What are the most common reasons for rejecting an applicant at the first glance?
5. How long does first-round screening take you per posting?

### What "a good match" means
6. Which details do you look at first on an application? (skills, CGPA, college, projects, year, location…)
7. How do you tell "required" skills from "nice to have" skills?
8. Do you use hard cut-offs (CGPA, branch, graduation year)? How strict are they?

### Reaction to the proposed features
9. If applicants were ranked by a match score showing matched and missing skills, would you use it? What would make you trust or distrust it?
10. Which applicant information do you think should **never** influence ranking?
11. What would you need to post an internship quickly (fields, templates)?

### Close (2 min)
12. Is there anything about hiring interns that I haven't asked but should know?
13. Would you be willing to look at a prototype in about 6–8 weeks?

**Analysis plan:** type up notes the same day, code them into themes (screening criteria, pain points, trust factors, fairness concerns), and map each theme to requirement IDs in §6.

## 6. Elicitation results

> **Status: PENDING.** This section stays blank until real responses are collected. Nothing here will be estimated or simulated.

### 6.1 Questionnaire (E1)

| Item | Result |
|---|---|
| Number of responses | _pending_ |
| Collection period | _pending_ |
| Distribution channel | _pending_ |
| Q6–Q9 summary | _pending_ |
| Q11–Q16 (% rating 4–5) | _pending_ |
| Top themes from Q10 | _pending_ |
| Top themes from Q19 (privacy) | _pending_ |

### 6.2 Interviews (E2)

| # | Role (anonymised) | Date | Key findings |
|---|---|---|---|
| 1 | _pending_ | _pending_ | _pending_ |

### 6.3 Impact on requirements

| Finding | Requirement(s) added, changed or confirmed |
|---|---|
| _pending_ | _pending_ |

## 7. Study of existing systems (E3)

This comparison is based on the author's general knowledge of these platforms. **Every cell marked [VERIFY] must be checked by the author** on the live platform (with a dated screenshot) before the final report, because features change often. Where the author is unsure, the cell says "?" rather than guessing.

| Feature | Internshala | LinkedIn Jobs | Naukri | Unstop | Manual campus process (WhatsApp/notice board) |
|---|---|---|---|---|---|
| Internship listings with filters (location, remote, stipend) | ✓ [VERIFY] | ✓ (jobs and internships) [VERIFY] | ✓ (mainly jobs) [VERIFY] | ✓ [VERIFY] | ✗ |
| Personalised recommendations | Preference-based filtering [VERIFY] | ✓ [VERIFY] | ✓ [VERIFY] | ? | ✗ |
| Explanation of *why* a listing was recommended | ? | Partial: shows how many of the job's skills match the profile [VERIFY] | ? | ? | ✗ |
| Per-listing skill gap (missing skills) | ? | Partial [VERIFY] | ? | ? | ✗ |
| Eligibility (year/branch/CGPA) checked before showing | ? | ✗ (not a student-specific platform) [VERIFY] | ? | ? | Manual |
| Resume parsing into profile | ? | ✓ (resume upload) [VERIFY] | ✓ [VERIFY] | ? | ✗ |
| Recruiter sees applicants ranked by fit | ? | Paid recruiter tools [VERIFY] | Paid recruiter tools [VERIFY] | ? | ✗ |
| Free for students | ✓ (paid trainings sold separately) [VERIFY] | ✓ (paid Premium tier) [VERIFY] | ✓ (paid add-ons) [VERIFY] | ✓ [VERIFY] | ✓ |
| Method is published / reproducible | ✗ (proprietary) | ✗ (proprietary) | ✗ (proprietary) | ✗ (proprietary) | — |

### 7.1 Gaps this project addresses

1. **Transparent explanations.** Each score is split into four named components (semantic, skills, preferences, collaborative) computed from real values, not a black-box score.
2. **Eligibility first.** Hard rules (year, branch, degree, CGPA, deadline) remove ineligible listings *before* ranking.
3. **Actionable skill gap** for each recommendation and summed across the top recommendations.
4. **Fairness by design.** Protected attributes are not collected for ranking at all (NFR-11).
5. **Open, reproducible evaluation** against baselines, which commercial platforms do not publish.

> **Limitation to state in the report:** commercial platforms have far more data and engineering effort. This project does not claim to beat them. It shows a transparent, evaluated approach at small scale.

---

# Part B — Software Requirements Specification

*Structure follows IEEE Std 830-1998, "IEEE Recommended Practice for Software Requirements Specifications". IEEE 830 has since been superseded by ISO/IEC/IEEE 29148; the 830 structure is used because it is widely taught and recognised.*

## 1. Introduction

### 1.1 Purpose
This SRS defines the functional and non-functional requirements of the AI-Based Internship Recommendation System (IRS) version 1.0. Its readers are the developer (the author), reviewers, and test designers. Each requirement has a unique ID that is traced to design and test cases in `02_analysis.md`.

### 1.2 Scope
IRS is a web application for three user roles. **Students** build a profile (form and PDF resume), receive ranked and explained internship recommendations with a skill gap, and apply and track applications. **Recruiters** post internships and review applicants ranked by match. **Admins** moderate recruiters and postings, maintain the skill dictionary and view analytics. Payments, chat, video interviews, mobile apps and scraping job portals are out of scope.

### 1.3 Definitions, acronyms and abbreviations

| Term | Meaning |
|---|---|
| IRS | Internship Recommendation System (this product) |
| Top-N | The N highest-scoring internships shown to a student (default N = 10) |
| Embedding | A fixed-length numeric vector that represents the meaning of a text; produced by `all-MiniLM-L6-v2` (384 dimensions) |
| Cosine similarity | Similarity of two vectors based on the angle between them; rescaled to 0–1 in this system |
| Required / preferred skill | A skill an internship must have / a skill it would like to have |
| Skill gap | The required and preferred skills of an internship that the student does not have |
| Interaction | A recorded student action on an internship: view, save, apply or dismiss |
| Cold start | A student with fewer than 5 interactions, for whom collaborative signals are unreliable |
| Collaborative signal | A score from item-item similarity computed from interactions of all students |
| Alias | An alternative spelling of a skill that maps to one canonical skill (e.g. "ReactJS" → "React") |
| JWT | JSON Web Token, a signed token used for authentication |
| RBAC | Role-based access control |
| CGPA | Cumulative grade point average, on a 10-point scale |
| MoSCoW | Prioritisation: Must, Should, Could, Won't |
| p95 | 95th percentile: 95 % of measurements are at or below this value |

### 1.4 References

| # | Reference | Note |
|---|---|---|
| [1] | IEEE Std 830-1998, *IEEE Recommended Practice for Software Requirements Specifications* | [VERIFY] exact title and year |
| [2] | ISO/IEC/IEEE 29148, *Systems and software engineering — Life cycle processes — Requirements engineering* | [VERIFY] edition year |
| [3] | W3C, *Web Content Accessibility Guidelines (WCAG) 2.1* | [VERIFY] |
| [4] | OWASP Top 10 (2021) | [VERIFY] |
| [5] | Digital Personal Data Protection Act, 2023 (India) | [VERIFY] which obligations apply to a student project |
| [6] | `docs/00_project_plan.md` (this project) | Internal |
| [7] | `PROJECT_PROMPT.md` (project brief) | Internal |

### 1.5 Overview
Section 2 describes the product in general terms. Section 3 lists the specific, testable requirements. Section 4 holds open issues and requirement counts.

## 2. Overall description

### 2.1 Product perspective
IRS is a new, self-contained system, not part of any existing platform. It is a three-tier web application:

- a **React** single-page frontend;
- a **FastAPI** REST backend containing a separate **recommendation service** module;
- a **PostgreSQL** database, plus file storage for resumes and a cache for embeddings.

It depends on one external artefact: the open-source embedding model `all-MiniLM-L6-v2`. The model is downloaded once and then used offline. There are no paid or online APIs.

### 2.2 Product functions (summary)
1. Account registration, login and role-based access.
2. Student profile management: education, skills, interests and preferences.
3. PDF resume upload with skill extraction and confirmation.
4. Hybrid, explainable internship recommendations with a skill gap.
5. Search, filter, save, dismiss and apply; application tracking.
6. Recruiter posting management and match-ranked applicant review.
7. Admin moderation, user and skill-dictionary management, and analytics.

### 2.3 User classes and characteristics

| User class | Description | Technical skill | Frequency of use | Privileges |
|---|---|---|---|---|
| Student | UG/PG students looking for internships | Basic web use | Weekly; daily in peak season | Own profile, recommendations and applications |
| Recruiter | Company representatives | Basic–moderate | Per posting cycle | Own company's postings and their applicants, after approval |
| Admin | Platform operator | Moderate | Daily or weekly | All moderation and management; created only by seed script or CLI |
| Guest | Not logged in | — | — | Landing page, register, login |

### 2.4 Operating environment
- **Client:** current versions of Chrome, Firefox, Safari and Edge on desktop and mobile; screen widths 360–1920 px.
- **Server (development):** macOS laptop, CPU only, 8 GB RAM or more, Python 3.11, PostgreSQL 15, Node.js 22.
- **Server (deployment):** Docker Compose on any OS that runs Docker.

### 2.5 Design and implementation constraints
- C1: Only free, open-source software; no paid APIs; no GPU.
- C2: Stack as fixed in `CLAUDE.md` (React/Vite, FastAPI, PostgreSQL, sentence-transformers).
- C3: Must run offline after the embedding model's first download.
- C4: Recommendation weights live in a configuration file and are tuned only on the validation split.
- C5: Protected attributes (gender, religion, caste, photo) are not collected. Name is collected only for display and is never a ranking input.
- C6: One developer, 14 weeks.

### 2.6 User documentation
README (setup), user manual (`docs/user_manual.md`), and OpenAPI docs served by the backend at `/docs`.

### 2.7 Assumptions and dependencies
- A1: Resumes are text-based PDFs. Scanned image-only PDFs are rejected with a clear message; OCR is out of scope.
- A2: Skill extraction uses a curated dictionary, so skills not in the dictionary are not extracted automatically, but students can still add them by hand if the admin has added them to the dictionary.
- A3: Development and evaluation use synthetic data (clearly labelled), because no real dataset is available.
- A4: CGPA is on a 10-point scale. Stipends are monthly amounts in Indian rupees (₹).
- A5: Degree and branch values come from fixed lists, editable in configuration, so eligibility rules can match them exactly.

## 3. Specific requirements

Priorities use MoSCoW: **M** = Must, **S** = Should, **C** = Could.

### 3.1 External interface requirements

**User interfaces**
- UI-1: Responsive web pages: landing, login/register, student dashboard, profile and resume, recommendations, internship detail with skill gap, applications, recruiter dashboard, admin panel. Wireframes are in Phase 3.
- UI-2: Every recommendation card shows the match score (0–100 %), the top reasons, matched and missing skills, and Save / Apply / Dismiss actions.
- UI-3: Every data view has a loading, an empty and an error state.

**Hardware interfaces:** none beyond a standard client device and server.

**Software interfaces**
- SI-1: PostgreSQL 15 through SQLAlchemy.
- SI-2: `sentence-transformers` model `all-MiniLM-L6-v2`, loaded from a local cache.
- SI-3: `pdfplumber` for PDF text extraction.

**Communication interfaces**
- CI-1: HTTPS in deployment (HTTP in local development); JSON REST API under `/api/v1`.
- CI-2: Authentication through the `Authorization: Bearer <JWT>` header.

### 3.2 Functional requirements

Each requirement lists an acceptance criterion (AC) used to design its test case.

#### 3.2.1 Student (FR-S)

| ID | Requirement | Pri | Acceptance criterion |
|---|---|---|---|
| FR-S-01 | A guest can register as a student with name, email and password. | M | A valid registration creates an account. A duplicate email is rejected. A password shorter than 8 characters is rejected. |
| FR-S-02 | A student can log in and log out. | M | Correct credentials return a JWT. Wrong credentials return a generic error that doesn't say which field was wrong. After logout the client discards the token. |
| FR-S-03 | A student can create and edit education details: institution, degree, branch, year of study, expected graduation year and CGPA. | M | Values persist. CGPA outside 0.00–10.00 is rejected. Degree and branch must come from the configured lists. |
| FR-S-04 | A student can add and remove skills from the skill dictionary, with an optional proficiency (beginner / intermediate / advanced). | M | Only dictionary skills can be added. Typing an alias (e.g. "ReactJS") resolves to the canonical skill ("React"). No duplicates are allowed. |
| FR-S-05 | A student can set interests (domains) and preferences: preferred locations, work mode (onsite / remote / hybrid / any), minimum stipend, preferred duration in months, and earliest start date. | M | Values persist and are used by the preference component (FR-E-02). |
| FR-S-06 | A student can upload a PDF resume. | M | A PDF ≤ 5 MB with a text layer is accepted and replaces any previous resume. Anything else is rejected with a reason (NFR-08). |
| FR-S-07 | After upload, the system shows the skills it extracted. The student confirms, removes or adds skills before they are saved to the profile. | M | Extracted skills are **not** added until the student confirms. The confirmed skills are **added** to the student's existing skills; existing skills are never removed by this step. |
| FR-S-08 | A student can view their top-N recommendations with a match score and reasons. | M | Up to N eligible internships, sorted by score. Each shows the score, matched skills, missing skills, matched preferences and component contributions (FR-E-04). |
| FR-S-09 | A student can view an internship's detail page with its skill gap: missing required skills and missing preferred skills. | M | The gap lists exactly the internship's required and preferred skills that are not in the student's profile, in two separate lists. |
| FR-S-10 | A student can view an overall skill-gap summary: the missing skills that appear most often across their top recommendations. | S | The summary lists the missing skills ranked by how many of the top-N recommendations need them. |
| FR-S-11 | A student can search open, approved internships by keyword and filter by location, work mode, minimum stipend, duration, category and skill, with sorting and pagination. Internships the student is not eligible for are shown with a "Not eligible" label and the reason (OI-1). | S | The results match every applied filter. Pagination returns consistent pages. Ineligible results show the failing rule, and their Apply button is disabled. |
| FR-S-12 | A student can save and unsave an internship and view the saved list. | S | Saving is idempotent: saving twice still leaves one saved entry. A save is recorded as an interaction. |
| FR-S-13 | A student can dismiss a recommended internship ("not interested"). | S | The dismissed internship no longer appears in recommendations. The dismissal is recorded as an interaction. |
| FR-S-14 | A student can apply to an eligible, open internship, with an optional cover note of up to 1,000 characters. | M | An application is created with status *applied*. Business rules BR-01 and BR-02 are enforced. |
| FR-S-15 | A student can view their applications with current status and status history, and withdraw an application that has not yet been shortlisted. | M | The list shows each internship, the date applied and the status. Withdrawal follows the state diagram in §3.6. |
| FR-S-16 | A student can delete their resume. | M | The file is removed from storage and the resume record is deleted. Confirmed skills remain on the profile. |
| FR-S-17 | A student can permanently delete their account. | M | After confirmation, all of the student's personal data is removed (NFR-12), and they can no longer log in. |

#### 3.2.2 Recruiter (FR-R)

| ID | Requirement | Pri | Acceptance criterion |
|---|---|---|---|
| FR-R-01 | A guest can register as a recruiter with name, email, password, company name, company website and a short company description. | M | An account is created with status *pending approval*. |
| FR-R-02 | A recruiter can log in. Until an admin approves them, they can only see their approval status. | M | A pending or rejected recruiter gets 403 from posting endpoints and sees a status message. |
| FR-R-03 | A recruiter can edit their company profile. | S | Changes persist and appear on their postings. |
| FR-R-04 | An approved recruiter can create an internship posting: title, description, category, required skills, preferred skills, location, work mode, monthly stipend, duration, number of openings, start date, application deadline, and eligibility (allowed degrees, branches, years of study, minimum CGPA). | M | The posting is saved with status *pending approval*. Validation: the deadline is in the future, there is at least one required skill, and the stipend is ≥ 0. |
| FR-R-05 | A recruiter can edit their own postings. | M | Changes persist. A recruiter cannot edit another company's postings (403). Editing an *open* posting does not send it back for approval (OI-3). |
| FR-R-06 | A recruiter can close their own posting. | M | The status becomes *closed*. It leaves search and recommendations, and existing applications stay visible. |
| FR-R-07 | A recruiter can list their postings with status and applicant counts. | M | Only their own postings are listed, with correct counts. |
| FR-R-08 | A recruiter can view the applicants for a posting ranked by match score, with matched and missing skills for each applicant. | M | Applicants are sorted by a match score that uses only job-relevant profile data: skills, education fields, semantic similarity of profile to posting, and preferences. Protected attributes and name are not used (NFR-11). |
| FR-R-09 | A recruiter can view an applicant's profile and download their resume, **only** for applicants to the recruiter's own postings. | M | Access to any other student's data returns 403/404. |
| FR-R-10 | A recruiter can update an application's status (under review, shortlisted, selected, rejected). | M | Only transitions allowed by §3.6 succeed. The student sees the new status. |

#### 3.2.3 Admin (FR-A)

| ID | Requirement | Pri | Acceptance criterion |
|---|---|---|---|
| FR-A-01 | Admin accounts are created only by a seed script or CLI command; there is no public admin registration. Admins log in normally. | M | The registration API cannot create an admin, even if the request sends `role=admin`. |
| FR-A-02 | An admin can view pending recruiters and approve or reject each one, with an optional reason. | M | The recruiter's status updates and the recruiter sees it. |
| FR-A-03 | An admin can view pending postings and approve or reject each one, with a reason. | M | Approved postings become *open* and visible to students. Rejected postings show the reason to the recruiter. |
| FR-A-04 | An admin can list and search users by role and status, and deactivate or reactivate an account. | M | A deactivated user cannot log in. Their existing tokens are rejected on the next request. |
| FR-A-05 | An admin can manage the skill dictionary: add a skill, rename it, add or remove aliases, merge two skills, and deactivate a skill. | M | After a merge, all student and internship references point to the surviving skill, and no duplicates remain. |
| FR-A-06 | An admin can view basic analytics: users by role and status; internships by status; applications by status; the 10 most-demanded skills; and recommendation-to-application conversion. | S | Every figure matches a direct database count over the same data. |
| FR-A-07 | An admin can unpublish (close) any posting. | S | The posting leaves search and recommendations immediately. |

#### 3.2.4 Recommendation engine and data processing (FR-E)

| ID | Requirement | Pri | Acceptance criterion |
|---|---|---|---|
| FR-E-01 | **Eligibility filter.** Before scoring, exclude internships that are closed, unapproved or past their deadline; that the student is ineligible for by degree, branch, year of study or minimum CGPA; or that the student has already applied to or dismissed. | M | No excluded internship ever appears in recommendations (tested for each rule). |
| FR-E-02 | **Hybrid scoring.** Score each remaining internship with four components, each in [0, 1]: semantic similarity (cosine of profile and internship embeddings, rescaled), skill match (weighted overlap, with required skills weighted more than preferred), preference match (location, work mode, stipend, duration), and collaborative signal (item-item similarity from views, saves and applications). `final = Σ wᵢ · componentᵢ`. | M | Every component and the final score are in [0, 1]. The final score equals the weighted sum within ±0.001. |
| FR-E-03 | **Cold start.** If the student has fewer than 5 interactions, drop the collaborative component and rescale the remaining weights to sum to 1. | M | For a student with 0–4 interactions, the collaborative weight is 0 and the others sum to 1. |
| FR-E-04 | **Explanation.** Return matched skills, missing skills, matched preferences, and each component's contribution (wᵢ · componentᵢ), all derived from the actual computed values. | M | The contributions sum to the final score (±0.001). Matched and missing skills equal the exact set intersection and difference. |
| FR-E-05 | **Diversification.** No company holds more than *k* of the top-N results (default k = 2, configurable), unless there are not enough other eligible internships. | S | With enough eligible internships, no company appears more than k times in the top N. |
| FR-E-06 | **Configuration.** Weights, N, k and the cold-start threshold are read from a configuration file, not hard-coded. | M | Changing the file changes the results without any code change. |
| FR-E-07 | **Logging.** Each recommendation response is logged: student, internships shown, ranks, scores, components and the model version. | S | A log entry exists for each served list, and the analytics in FR-A-06 can use it. |
| FR-E-08 | **Interaction recording.** Views (opening internship detail), saves, applications and dismissals are recorded with a timestamp. | M | Each action creates exactly one interaction row. Repeated views are rate-limited to one per student per internship per hour. |
| FR-E-09 | **Resume skill extraction.** Extract text with pdfplumber and match it against the skill dictionary, including aliases, case-insensitively and on word boundaries. | M | On a hand-checked set of resumes, precision and recall are measured and reported in Phase 4 (no target is fixed before measuring). "ReactJS", "React.js" and "react" all map to "React". |
| FR-E-10 | **Empty-profile handling.** If the profile is too incomplete to score (no skills and no interests), return no recommendations and a message asking the student to complete their profile. If no internships pass the filter, return an empty list with the reason. | M | Both cases return HTTP 200 with an empty list and a machine-readable reason code; the UI shows the message. |

### 3.3 Business rules

| ID | Rule |
|---|---|
| BR-01 | A student can apply to a given internship only once (a withdrawn application cannot be resubmitted in v1.0). |
| BR-02 | Applications are accepted only while the posting is *open*, before its deadline, and only from eligible students (FR-E-01 rules). |
| BR-03 | Only approved recruiters can create postings. Postings are visible to students only when approved and open. |
| BR-04 | A recruiter can see only applicants to their own postings. |
| BR-05 | Application and posting status changes must follow the state diagrams in §3.6. |
| BR-06 | Extracted resume skills are added to a profile only after the student confirms them. |
| BR-07 | Admin accounts cannot be created through the public API. |
| BR-08 | CGPA is stored to two decimal places in the range 0.00–10.00. |
| BR-09 | When a posting is closed, existing applications keep their status and can still be updated by the recruiter. |

### 3.4 Logical data requirements

| Entity | Key data | Notes |
|---|---|---|
| User | email, password hash, name, role, status, created date | Name is for display only |
| Student profile | institution, degree, branch, year, graduation year, CGPA, interests, location preferences, work mode, minimum stipend, duration, start date, resume reference | **No gender, religion, caste, date of birth or photo** |
| Recruiter profile | company name, website, description, approval status | |
| Skill | canonical name, aliases, category, active flag | |
| Student skill / internship skill | skill, proficiency / required-or-preferred flag | |
| Internship | the fields in FR-R-04, status, approval data, timestamps | |
| Application | student, internship, status, status history, cover note, timestamps | |
| Interaction | student, internship, type, timestamp | |
| Recommendation log | student, list of (internship, rank, score, components), model version, timestamp | |

Retention: personal data is kept until the user deletes their account or an admin deletes it. Synthetic evaluation data is kept separately from production tables.

### 3.5 Non-functional requirements

Each NFR is measurable; the "Measured by" column becomes a test in Phase 7.

#### Performance
| ID | Requirement | Measured by |
|---|---|---|
| NFR-01 | Recommendations for one student over 1,000 open internships return in **< 2.0 s at p95** on the development laptop (CPU only), with internship embeddings already cached. | Timing 100 requests in a performance test |
| NFR-02 | Non-recommendation API endpoints respond in < 500 ms at p95 with the seeded dataset (500 students, 1,000 internships), for a single user. | Performance test |
| NFR-03 | Resume upload and skill extraction for a 2-page text PDF finishes in < 3 s. | Timed test |

#### Security
| ID | Requirement | Measured by |
|---|---|---|
| NFR-04 | Passwords are hashed with argon2id and never stored, returned or logged in plain text. | Unit test plus a database and log inspection |
| NFR-05 | Access tokens are signed JWTs that expire after 60 minutes (configurable). Every endpoint except register, login, health and the public landing data requires a valid token. | API tests with missing, expired and tampered tokens |
| NFR-06 | Role and ownership checks are enforced **on the server** for every protected endpoint. A wrong role gets 403; another owner's resource gets 403 or 404. | An API test matrix: every protected endpoint × every role |
| NFR-07 | Every request body and query parameter is validated by a schema. Invalid input returns 422 with field-level messages and is never partly saved. | API tests |
| NFR-08 | Resume uploads: only PDF (extension, MIME type *and* `%PDF` header checked), ≤ 5 MB, and a text layer required. Files are stored in the database, never in a public static directory (changed Dec 2026, design §10.2). | Upload tests: wrong type, renamed `.exe`, 6 MB file, empty file, corrupt PDF |
| NFR-09 | Login is rate-limited to 5 failed attempts per email per 15 minutes; further attempts return 429. | API test (priority S) |
| NFR-10 | No secret (database password, JWT key) is committed to the repository; configuration comes from environment variables. | Repository scan before every release |

#### Privacy and fairness
| ID | Requirement | Measured by |
|---|---|---|
| NFR-11 | Gender, religion, caste, name and photo are **never** used in ranking. Gender, religion, caste and photo are not collected at all. Name is excluded from every feature passed to the recommender. | A unit test asserts the recommender's input feature list, and a code review checks it |
| NFR-12 | Deleting an account removes the user record, profile, skills, resume file, interactions, recommendation logs and the student's applications. Deletion is immediate and confirmed in the UI. | API test: after deletion, no rows or files remain for that user ID |
| NFR-13 | Deleting a resume removes the file from storage and its database record. | API and file-system test |
| NFR-14 | Logs never contain passwords, tokens or resume text. | Log inspection test |

#### Usability and accessibility
| ID | Requirement | Measured by |
|---|---|---|
| NFR-15 | All pages work at widths from 360 px to 1920 px without horizontal scrolling. | Manual check at 360, 768 and 1440 px |
| NFR-16 | Every interactive element can be reached and used with the keyboard alone, has a visible focus indicator, and has an accessible label. Target: a Lighthouse accessibility score ≥ 90 on the main pages. | Keyboard walkthrough and a Lighthouse report |
| NFR-17 | Every data-loading view has loading, empty and error states. | Component tests |
| NFR-18 | A new student can go from registration to seeing recommendations in ≤ 5 minutes without help. | UAT observation (real users only) |

#### Reliability and availability
| ID | Requirement | Measured by |
|---|---|---|
| NFR-19 | If the embedding model cannot be loaded, the engine falls back to TF-IDF similarity for the semantic component, logs a warning, and still returns results. | Test with the model path made unavailable |
| NFR-20 | API errors use one JSON format, `{"error": {"code", "message", "details"}}`, with correct HTTP status codes. Internal errors never expose stack traces to clients. | API tests |

#### Maintainability, portability and reproducibility
| ID | Requirement | Measured by |
|---|---|---|
| NFR-21 | Backend line coverage is ≥ 70 %. | pytest-cov report |
| NFR-22 | All dependency versions are pinned. Linters (ruff, ESLint) pass with no errors. | CI-style script run |
| NFR-23 | The whole system starts from a clean clone with `docker compose up` by following the README, and runs offline once the model has been downloaded. | Fresh-clone test with networking turned off after the first run |
| NFR-24 | The data generator and evaluation are seeded: rerunning them gives identical datasets and metrics. | Run twice and compare file hashes and metric values |
| NFR-25 | The backend process (including the loaded embedding model) uses < 1.5 GB RAM under the seeded dataset. | Process memory measured during the performance test |

### 3.6 State models

**Application status**

```mermaid
stateDiagram-v2
    [*] --> applied : student applies
    applied --> under_review : recruiter opens review
    applied --> rejected : recruiter rejects
    under_review --> shortlisted : recruiter shortlists
    under_review --> rejected : recruiter rejects
    shortlisted --> selected : recruiter selects
    shortlisted --> rejected : recruiter rejects
    applied --> withdrawn : student withdraws
    under_review --> withdrawn : student withdraws
    selected --> [*]
    rejected --> [*]
    withdrawn --> [*]
```

**Internship posting status**

```mermaid
stateDiagram-v2
    [*] --> pending_approval : recruiter creates
    pending_approval --> open : admin approves
    pending_approval --> rejected : admin rejects
    rejected --> pending_approval : recruiter edits and resubmits
    open --> closed : recruiter closes / admin unpublishes / deadline passes
    closed --> [*]
```

**Recruiter account status**

```mermaid
stateDiagram-v2
    [*] --> pending : recruiter registers
    pending --> approved : admin approves
    pending --> rejected : admin rejects
    approved --> deactivated : admin deactivates
    deactivated --> approved : admin reactivates
```

## 4. Appendices

### 4.1 Resolved issues (decided by the author on 8 Dec 2026)

These questions were open in the first draft. The decisions are now part of the requirements above.

| ID | Question | Decision | Affects |
|---|---|---|---|
| OI-1 | Should **search** show internships the student is not eligible for? | **Yes.** They are labelled "Not eligible" with the reason, and Apply is disabled. Recommendations always hide them. | FR-S-11, FR-S-14 |
| OI-2 | When a student deletes their account, what happens to their past applications? | **Hard-delete everything**, applications included. | FR-S-17, NFR-12 |
| OI-3 | Does editing an *open* posting need re-approval? | **No.** Edits go live immediately; admins can unpublish at any time (FR-A-07). | FR-R-05 |
| OI-4 | Can a student withdraw an application? | **Yes, before shortlisting only**; a withdrawn application cannot be resubmitted. | FR-S-15, BR-01 |

### 4.2 Requirement summary

| Group | Must | Should | Could | Total |
|---|---|---|---|---|
| Student (FR-S) | 13 | 4 | 0 | 17 |
| Recruiter (FR-R) | 9 | 1 | 0 | 10 |
| Admin (FR-A) | 5 | 2 | 0 | 7 |
| Engine (FR-E) | 8 | 2 | 0 | 10 |
| **Functional total** | **35** | **9** | **0** | **44** |
| Non-functional (NFR) | — | — | — | 25 |
| Business rules (BR) | — | — | — | 9 |

### 4.3 Coverage of the brief's minimum requirements

| Brief item | Requirement IDs |
|---|---|
| Student: register and log in | FR-S-01, FR-S-02 |
| Manage profile (education, CGPA, skills, interests, location, work mode, stipend) | FR-S-03, FR-S-04, FR-S-05 |
| Upload PDF resume and confirm extracted skills | FR-S-06, FR-S-07, FR-E-09 |
| View recommendations with score and reasons | FR-S-08, FR-E-02, FR-E-04 |
| View skill gap | FR-S-09, FR-S-10 |
| Search and filter | FR-S-11 |
| Save, apply, dismiss | FR-S-12, FR-S-14, FR-S-13 |
| Track application status | FR-S-15 |
| Recruiter: register | FR-R-01, FR-R-02 |
| Post, edit, close internships | FR-R-04, FR-R-05, FR-R-06 |
| View applicants ranked by match | FR-R-08 |
| Update application status | FR-R-10 |
| Admin: approve recruiters and postings | FR-A-02, FR-A-03 |
| Manage users and skill list | FR-A-04, FR-A-05 |
| View basic analytics | FR-A-06 |
| NFR: < 2 s for 1,000 internships | NFR-01 |
| NFR: hashed passwords, validated inputs, upload limits | NFR-04, NFR-07, NFR-08 |
| NFR: protected attributes never used | NFR-11 |
| NFR: delete account and resume | FR-S-16, FR-S-17, NFR-12, NFR-13 |
| NFR: responsive and keyboard-accessible | NFR-15, NFR-16 |
