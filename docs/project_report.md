# AI-Based Internship Recommendation System

**Project report**

| | |
|---|---|
| **Author** | Puney (solo developer) |
| **Project type** | Personal portfolio project |
| **Report date** | 24 December 2026 |
| **Website name** | intern&INTERN, https://intern-and-intern.onrender.com |

> **What the numbers in this report are.** Every figure comes from a recorded run. All model-quality figures were measured on **synthetic data** produced by a program, so they compare models with each other and do not predict quality for real students. No survey, interview, user test or human labelling has taken place yet. Those results are marked *pending*, and nothing has been estimated in their place.

---

## Abstract

Students who look for internships read many listings, often find out late that they are not eligible, and rarely learn which skills they are missing. This project is a web application that recommends internships to students in India and explains each recommendation. A hard eligibility filter runs first. A hybrid model then combines four signals: semantic similarity of text, skill overlap, stated preferences and item-based collaborative filtering. The score shown to the student is the sum of the four contributions, so the explanation is the calculation itself. Recruiters see applicants ranked by job-relevant data only, and administrators approve recruiters and postings.

The system uses React, FastAPI and PostgreSQL, and needs no GPU or paid service. On a synthetic test set of 172 students, the production hybrid reached an NDCG@10 of 0.150. This is better than TF-IDF (0.103, a significant difference) and statistically tied with collaborative filtering alone (0.162). It is weak for new students, where TF-IDF scored higher. Recommendations over 1,000 internships took 143 ms at the 95th percentile through the API. Of 992 automated tests, 989 pass and 3 are skipped. Evaluation with real users remains the main open work.

**Keywords:** recommender systems, hybrid recommendation, explainable recommendation, cold start, internship matching, skill gap

## Contents

1. [Introduction](#1-introduction)
2. [Literature survey](#2-literature-survey)
3. [Requirements](#3-requirements)
4. [System analysis](#4-system-analysis)
5. [System design](#5-system-design)
6. [Implementation](#6-implementation)
7. [Testing](#7-testing)
8. [Results and discussion](#8-results-and-discussion)
9. [Conclusion](#9-conclusion)
10. [Future scope](#10-future-scope)
11. [References](#references)
12. [Appendix: where to find the details](#appendix-where-to-find-the-details)

---

## 1. Introduction

### 1.1 Problem

A student searching for an internship compares many listings by hand. A listing may turn out to need a different branch, year or CGPA only after it has been read in full. Portals may rank listings without saying why, and a rejected student does not learn what was missing. On the other side, recruiters receive applications from people who do not meet the basic requirements and must screen them manually.

These statements are the project's starting assumptions. A survey and interviews to check them have been designed but not run (Section 3.1).

### 1.2 Aim and objectives

The aim is to build a working system that recommends suitable internships, shows why each one was chosen, and is evaluated honestly against simpler methods.

| ID | Objective | Outcome |
|---|---|---|
| O1 | A three-role web application with secure sign-in, with every requirement traced to a passing test | **Met** for all 44 functional requirements. One of them, resume extraction, was tested on synthetic resumes only |
| O2 | Extract skills from PDF resumes, and measure precision and recall | **Partly met.** Measured on synthetic resumes; real resumes are pending |
| O3 | Compare a hybrid recommender fairly with baselines | **Met** on synthetic data; human labels are pending |
| O4 | Explain every recommendation from the real score components | **Met** |
| O5 | Recommend from 1,000 internships in under 2 s on a laptop CPU | **Met:** 143 ms at the 95th percentile |
| O6 | Keep ranking fair and data private | **Met** by design and tests |
| O7 | Start from a clean clone with one command | **Not verified.** The Docker setup is written but has never been run, because Docker is not installed on the development machine |

### 1.3 Scope

The system covers students, recruiters and administrators, internship postings, applications and their status, resume upload, recommendations and skill gaps. It serves **India only**: internships must be in India, or remote and open to applicants in India. Payments, messaging, video interviews and a mobile app are out of scope. Postings are imported only from public job-board feeds, not scraped from web pages.

### 1.4 Method

The project follows an iterative, incremental process adapted for one person, in nine phases (0 to 8) planned over 14 weeks from 8 December 2026. Requirements, analysis and design came first, because the data model and scoring method had to be settled before coding. The recommender was then built and evaluated before the backend and frontend. Each requirement has an ID that is traced through design, code and tests.

---

## 2. Literature survey

### 2.1 Approaches to recommendation

Recommender systems help people choose among many items by using information about the items or about other people's behaviour [1]. Adomavicius and Tuzhilin group them into content-based, collaborative and hybrid methods [2].

**Content-based** methods compare item descriptions with a profile of the user [3]. They can recommend a new item at once, but only see what the text says. The classic text representation is TF-IDF term weighting [4]. It matches words, so "built REST APIs" and "backend development" look unrelated. Sentence-BERT instead maps whole sentences to vectors that can be compared by cosine similarity [5]. This project uses `all-MiniLM-L6-v2`, a small sentence-embedding model that takes its name from the MiniLM distillation method [6].

**Collaborative filtering** uses behaviour. Item-based methods recommend items similar to those a user already chose, where similarity comes from the users the items have in common [7], [8]. Most behaviour on an internship site is implicit: a view or a save suggests interest but is not a rating. Hu et al. treat such data as evidence with varying confidence [9]. This project follows the same idea in a simpler form, weighting views, saves and applications 1, 3 and 5.

Collaborative filtering cannot say much about people or items without history. This is the **cold-start** problem [10]. **Hybrid** systems combine methods to offset their weaknesses. In Burke's classification, this project is a *weighted* hybrid, because the final score is a weighted sum [11].

### 2.2 Diversity and explanation

Ranking only by relevance can fill a list with near-identical items. Maximal Marginal Relevance trades relevance against similarity to items already chosen [12]. This project uses a simpler rule: at most two of the top ten may come from one company.

Herlocker et al. studied how explanations affect the acceptance of collaborative recommendations [13]. Tintarev and Masthoff list different aims for explanations, including transparency, trust and helping users make good decisions [14]. The aim here is mainly transparency: the reasons are generated from the numbers that produced the score.

### 2.3 Evaluation

Herlocker et al. discuss how the choice of task, data and metric affects the evaluation of recommenders [15]. This project uses Precision@5, Recall@5, MAP@10 and NDCG@10, which rewards placing the most relevant items highest [16]. Confidence intervals come from bootstrap resampling [17]. Ferrari Dacrema et al. found that several published neural recommenders did not beat well-tuned simple baselines [18]. For that reason, every result here is reported next to random, popularity and single-method baselines.

### 2.4 Job recommendation and fairness

Al-Otaibi and Ykhlef survey job recommender systems [19]. Matching people to jobs also affects their opportunities. Raghavan et al. examine how vendors of algorithmic hiring tools describe and address bias [20]. The response in this project is preventive: protected attributes are not collected, and the recommender's input type has no field for them.

### 2.5 Existing platforms

Internshala, LinkedIn, Naukri, Unstop and informal campus channels were compared from general knowledge. The table in `docs/01_requirements.md` (Part A, Section 7) is a **draft: each claim still has to be checked on the live platform** [VERIFY]. It suggests five points this project can focus on:

1. eligibility checked before ranking;
2. explanations built from the real score;
3. a skill gap for each internship and across all recommendations;
4. protected attributes left out by design;
5. an evaluation that others can reproduce.

Commercial platforms have far more data and engineering effort. This project does not claim to outperform them.

---

## 3. Requirements

### 3.1 How requirements were gathered

Requirements came from the project brief, domain analysis and the draft study of existing platforms. A 20-question student survey and a recruiter interview guide are ready.

| Source | Target | Result |
|---|---|---|
| Student survey | at least 30 responses | *Pending* |
| Recruiter interviews | 3 to 5 interviews | *Pending* |

The personas in the requirements document are therefore assumptions, not findings.

### 3.2 Functional requirements

The specification follows the structure of IEEE Std 830-1998 [21]. It has 44 functional requirements, of which 35 are *Must* and 9 are *Should*.

| Group | Count | Main content |
|---|---|---|
| Student | 17 | Account, profile, skills, preferences, resume, recommendations, skill gap, search, save, dismiss, apply, track, delete account |
| Recruiter | 10 | Account with approval, company profile, postings, ranked applicants, application status |
| Admin | 7 | Approve recruiters and postings, manage users and the skill dictionary, analytics |
| Recommendation engine | 10 | Eligibility, hybrid score, cold start, explanation, diversity, configuration, logging, resume extraction |

### 3.3 Non-functional requirements and rules

There are 25 non-functional requirements, each with a way to measure it, and 9 business rules. The most important are:

- recommendations over 1,000 internships in under 2 s at the 95th percentile;
- argon2id password hashes, tokens that expire after 60 minutes, and server-side role checks;
- no gender, religion, caste, name or photo in the ranking;
- full removal of a student's data when the account is deleted;
- usable from 360 px width and by keyboard alone;
- identical evaluation results when the run is repeated.

Business rules include one application per student and internship, and that skills found in a resume are added only after the student confirms them.

---

## 4. System analysis

### 4.1 Feasibility

| Aspect | Finding |
|---|---|
| Technical | A trial on 8 December 2026 embedded a profile and searched 1,000 synthetic internships in 3.3 ms (95th percentile), on a CPU and with the network off |
| Economic | Open-source software and free hosting; the cost is developer time |
| Operational | Plausible, but user demand is an assumption until the survey is run |
| Schedule | Feasible in 14 weeks, with little slack |
| Legal and ethical | Data collection is minimal. The duties that India's Digital Personal Data Protection Act, 2023 [22] would place on a public service still need to be checked [VERIFY] |

### 4.2 Actors and main flow

Three signed-in roles use the system. The analysis document describes 20 use cases, data-flow diagrams at three levels and activity diagrams. The central flow is:

```mermaid
flowchart LR
    R["Recruiter posts<br/>an internship"] --> A{"Admin<br/>approves?"}
    A -- no --> F["Rejected,<br/>with a reason"]
    A -- yes --> O["Open posting"]
    I["Import from<br/>public job boards"] --> O
    S["Student profile<br/>and resume"] --> E["Eligibility filter<br/>and hybrid ranking"]
    O --> E
    E --> L["Top 10 with reasons<br/>and skill gap"]
    L --> P["Student applies"]
    P --> K["Recruiter reviews<br/>ranked applicants"]
    K --> T["Student sees<br/>the new status"]
```

*Figure 1. Main flow through the system. Imported postings are different at one point: the student applies on the company's own site.*

### 4.3 Traceability

Each requirement is linked to its design element and test cases. There are 78 test cases (TC-001 to TC-078). The matrix is in `docs/02_analysis.md`, Section 7.

---

## 5. System design

### 5.1 Architecture

The system is a three-tier application with one backend process.

```mermaid
flowchart TB
    B["Browser<br/>React single-page app"] -->|"HTTPS, JSON, JWT"| API
    subgraph APP["Backend process (FastAPI)"]
        API["Routers and schemas"] --> SV["Services:<br/>rules and transactions"]
        SV --> RS["recsys package:<br/>filter, score, explain"]
        SV --> RP["Resume text and<br/>skill extraction"]
    end
    SV -->|SQLAlchemy| DB[("PostgreSQL<br/>28 tables")]
    RS --> EM["MiniLM model,<br/>or TF-IDF fallback"]
    EV["Offline evaluation"] -.->|"same code"| RS
```

*Figure 2. Architecture. The evaluation calls the same recommender code as the website.*

The recommender, `recsys`, is a separate Python package with no database or web code. The backend converts database rows into plain feature objects and passes them in. This has three benefits: the evaluated code is the code that runs, it can be tested without a database, and the input type acts as a whitelist for fairness.

### 5.2 Database

The schema has 28 tables in third normal form. Skills, cities, degrees and eligibility rules are separate tables, so they can be checked by foreign keys. The company of a posting is found through its recruiter and is not stored twice. Deleting a student removes the profile, resume, applications and history through cascading deletes. A posting expires by a date condition in the query, so no scheduled job is needed.

### 5.3 API

The REST API has 58 endpoints under `/api/v1`. All errors use one format with a stable code. A wrong role gets 403. Another person's resource gets 404, so the reply does not reveal that it exists.

### 5.4 Recommendation algorithm

```mermaid
flowchart LR
    P["Profile"] --> F["1. Remove<br/>ineligible"]
    F --> S1["Semantic<br/>similarity"]
    F --> S2["Skill<br/>match"]
    F --> S3["Preference<br/>match"]
    F --> S4["Collaborative<br/>signal"]
    S1 --> W["2. Weighted sum"]
    S2 --> W
    S3 --> W
    S4 --> W
    W --> D["3. At most 2<br/>per company"]
    D --> X["4. Reasons and<br/>skill gap"]
```

*Figure 3. Recommendation steps.*

**Eligibility.** Closed, expired, already applied and dismissed postings are removed, as are postings whose degree, branch, year or CGPA rule the student does not meet. If a posting has a rule and the student left that field empty, the student counts as not eligible and is asked to complete the profile. Search uses the same function, but shows ineligible postings with the reason.

**Component scores.** Each score lies between 0 and 1.

| Component | Calculation | Weight |
|---|---|---|
| Semantic | Cosine similarity of profile and posting text; negative values become 0 | 0.32 |
| Skill | Overlap with required skills (counted double) and preferred skills | 0.08 |
| Preference | Mean of the city, work mode, stipend and duration matches that apply | 0.20 |
| Collaborative | Similarity to internships the student viewed, saved or applied to | 0.40 |

With *S* the student's skills, *R* the required skills and *P* the preferred skills:

```text
skill = (2·|S ∩ R| + |S ∩ P|) / (2·|R| + |P|) × min(1, (|R| + |P|) / 3)
final = Σ weight × component
```

For example, a student with Python, SQL and Docker and a posting that requires Python, SQL and Pandas and prefers Docker give (2·2 + 1) / (2·3 + 1) = 0.714. The last factor lowers the score of postings that list fewer than three skills, because one matching skill is weak evidence.

**Missing signals.** If a component cannot be used, its weight is dropped and the others are rescaled to add up to 1. This happens for students who have interacted with fewer than five internships. Without the collaborative part, their weights become 0.53 semantic, 0.13 skill and 0.33 preference.

**Explanation.** The contributions (weight × component) add up to the final score, and the page shows them as a bar. Matched and missing skills are the exact set intersection and difference.

**Applicant ranking.** Recruiters see a ranking that leaves out the collaborative signal, because browsing behaviour says nothing about suitability.

### 5.5 Security, privacy and fairness

| Concern | Design |
|---|---|
| Passwords | argon2id hashes; five failed logins in 15 minutes block further attempts for that email |
| Sessions | Signed tokens valid for 60 minutes; a password reset ends earlier sessions |
| Access | Role and ownership checks on the server for every protected endpoint |
| Uploads | PDF only, up to 5 MB, checked by extension, type and content; available only to the student and to recruiters they applied to |
| Browser | Content Security Policy and related headers |
| Privacy | Resume text is read for skills and then discarded; the PDF is kept until the student deletes it |
| Fairness | Protected attributes are not collected; a test fails if a field is added to the recommender's input |

One accepted trade-off is that the token is stored in the browser's `localStorage`, which a script injected into the page could read. React's escaping, the security policy and the short lifetime reduce this risk.

Leaving out protected attributes does not remove all bias. Other fields, such as degree or city, can still act as substitutes for them. This has not been measured.

---

## 6. Implementation

### 6.1 Technology

| Layer | Technology |
|---|---|
| Frontend | React 19, Vite 8, Tailwind CSS 4, React Router 8, Axios |
| Backend | Python 3.11, FastAPI, Pydantic 2, SQLAlchemy 2, Alembic |
| Database | PostgreSQL (15 in development, 18 on the hosted site) |
| Machine learning | sentence-transformers, scikit-learn, NumPy, pandas |
| Resume reading | pdfplumber and a skill dictionary with aliases |
| Tests | pytest, Vitest, Testing Library, Playwright, axe-core |

All library versions are pinned.

### 6.2 User interface

![Recommendations page with match scores, reasons, matched and missing skills](figures/ui_recommendations.png)

*Figure 4. Recommendations for a new student (synthetic data). The coloured bar shows how much each component adds to the score. This local test site used the TF-IDF fallback.*

![Applicants page with match scores and missing skills](figures/ui_applicants.png)

*Figure 5. A recruiter's ranked applicants (synthetic data).*

Every page that loads data has loading, empty and error states. The site has a dark mode, and animations stop if the device asks for reduced motion.

### 6.3 Selected implementation problems

**Skill names.** People write "ReactJS", "React.js" and "react" for one skill. Names are normalised and looked up in a dictionary with aliases. Short names such as "C", "R" and "Go" are also ordinary words or letters, so in resume text they count only where the context looks like a list of skills.

**Changes seen by the recommender.** A posting edit or a skill rename must also reach the recommender's memory, but only if the database transaction succeeds. These updates run after the commit and are dropped if it fails.

**Real postings.** A trial with synthetic listings says little about real ones, so importers were written for the public feeds of Greenhouse, Lever, Himalayas and three smaller job-board systems. An importer keeps a posting only if its location names India or an Indian place; "Remote" alone is not enough. It also skips duplicates and postings without a recognised skill or category. Pay and duration, which many boards leave out, are shown as unknown. Sources whose terms or `robots.txt` do not allow this use were left out.

**What real postings revealed.** Trying the site with imported postings exposed problems that the synthetic data did not contain. For example, a student's own views could count as "similar students". Version 3 of the ranking fixed four such problems (Section 8.3).

### 6.4 Deployment

There are two setups:

- **Docker Compose**, the full version with the MiniLM model, nginx and PostgreSQL. It has been written and its parts were checked separately, but `docker compose up` itself has not been run.
- **Free hosting**, one container on Render with a Neon database. It has been online since 24 December 2026. Its memory limit of 512 MB is too small for MiniLM, so it uses the **TF-IDF fallback**. The hybrid results in Section 8 were measured with MiniLM and do not describe the hosted site.

A read-only check on 24 December 2026 found 164 open imported postings in the hosted database, all available in India.

---

## 7. Testing

### 7.1 Approach

| Level | What it checks |
|---|---|
| Unit | Scoring, eligibility, metrics, parsing, passwords and tokens |
| API integration | Endpoints against a real PostgreSQL test database |
| Component | Pages and components with a simulated API |
| Browser | Student, recruiter and admin journeys on the complete site |
| Layout and accessibility | 29 pages at three widths; axe-core rules; keyboard-only journeys |
| Security and business rules | Access, tokens, uploads, unusual input and data integrity |
| Performance | Response times and memory with 500 students and 1,000 internships |

A local QA dashboard (`qa/`) runs 13 suites and records live output, failures, screenshots and history.

### 7.2 Results

Results of the last full run on 24 December 2026:

| Suites | Tests | Passed | Failed | Skipped |
|---|---|---|---|---|
| Recommender | 139 | 139 | 0 | 0 |
| Backend | 350 | 350 | 0 | 0 |
| Frontend components | 142 | 139 | 0 | 3 |
| Browser, layout, accessibility, security, rules, code quality and dashboard | 392 | 392 | 0 | 0 |
| **Total** | **1,023** | **1,020** | **0** | **3** |

The three skipped tests need a separately started server. The browser suites cover the same roles.

Of the 78 test cases, 73 pass, 3 pass with a noted gap, and 2 have not been run:

| Test case | Status | Reason |
|---|---|---|
| TC-043 Resume extraction | Gap | Tested on synthetic resumes only |
| TC-051 Invalid input | Gap | No test for partly saved updates existed when it was recorded. The newer rules suite now covers this |
| TC-060 Accessibility | Gap | axe-core and keyboard checks pass, but the Lighthouse score was not measured |
| TC-062 User acceptance | Not run | Needs real users |
| TC-067 Clean Docker start | Not run | Needs Docker |

Line coverage was last measured on 8 December 2026: 98.9 % for the backend (target 70 %), 91.4 % for the recommender package and 66.1 % for the frontend.

### 7.3 Defects

Fifteen defects are recorded with their fixes in `docs/05_testing.md`, Section 8. The browser and security suites, added late in the project, led to nine of them, even though all earlier tests passed. Examples are:

- after signing in, users did not return to the page they had opened;
- a wrong password in the delete-account dialog signed the student out;
- a changed application status could jump back on the recruiter's screen;
- four pages scrolled sideways on a 360 px screen;
- a number too large for its database column caused a server error.

The lesson is that high coverage of separate parts did not show how they behaved together. Browser tests should have been added earlier.

---

## 8. Results and discussion

### 8.1 Evaluation set-up

No public dataset of internship interactions was available to the project, so a seeded program generated 500 students, 1,000 internships and 16,583 interactions.

A generator can make a model win simply by using the same formula. To limit this, behaviour comes from a separate hidden formula with noise. It uses hidden skill levels, true interests, company prestige and personal taste, which the recommender never sees. The generator was fixed before any model was evaluated.

Data was split by time: 42 days for training, 6 for validation and 12 for testing. Weights were tuned on validation only. The test covers 172 students, who each had about 553 candidates and about 2 relevant internships. Absolute scores are therefore low for every method. An *oracle* that ranks by the hidden formula itself reaches only 0.286, which marks a practical ceiling.

### 8.2 Model comparison

*Synthetic data, test set, 172 students. Intervals are 95 % bootstrap intervals.*

| Model | P@5 | R@5 | MAP@10 | NDCG@10 | 95 % interval | Coverage@10 |
|---|---|---|---|---|---|---|
| Random | 0.000 | 0.000 | 0.002 | 0.006 | 0.001–0.013 | 0.693 |
| Popularity | 0.010 | 0.030 | 0.014 | 0.027 | 0.013–0.045 | 0.023 |
| TF-IDF | 0.040 | 0.117 | 0.061 | 0.103 | 0.076–0.134 | 0.618 |
| Embeddings (MiniLM) | 0.041 | 0.105 | 0.068 | 0.098 | 0.070–0.128 | 0.458 |
| Collaborative | 0.066 | 0.186 | 0.106 | 0.162 | 0.125–0.199 | 0.449 |
| Hybrid, tuned weights | 0.067 | 0.200 | 0.113 | 0.153 | 0.116–0.194 | 0.549 |
| **Hybrid, production** | **0.066** | **0.196** | **0.106** | **0.150** | 0.113–0.189 | 0.519 |
| *Oracle (upper reference)* | 0.107 | 0.262 | 0.189 | 0.286 | 0.244–0.330 | 0.485 |

![NDCG@10 of each model](figures/fig_models_ndcg.png)

*Figure 6. NDCG@10 by model (synthetic data).*

What the paired comparisons show:

- **The production hybrid beats TF-IDF** by 0.046 (interval 0.014 to 0.081).
- **It does not beat collaborative filtering.** The difference is −0.012, and its interval (−0.047 to 0.024) includes zero, so the two are tied.
- **Embeddings did not beat TF-IDF** on this data (0.098 against 0.103).

The hybrid still has practical advantages over collaborative filtering alone. It covers more of the catalogue, and it can explain a result through skills and preferences.

### 8.3 Which parts matter

Removing one part of the tuned hybrid at a time gave these changes in NDCG@10:

| Part removed | Change |
|---|---|
| Collaborative signal | −0.067 |
| Skill match | −0.018 |
| Preferences | +0.003 |
| Company limit | +0.009 |

![Effect of removing each component](figures/fig_ablation.png)

*Figure 7. Ablation study (synthetic data).*

The collaborative signal matters most. This partly reflects the generator, because company prestige and personal taste can only be learned from behaviour.

**The production weights are not the tuned weights.** Tuning preferred 0.0 semantic, 0.2 skill, 0.1 preference and 0.7 collaborative. The production weights give preferences 0.20 because students expect their stated choices to count. The rest keeps the ratio found by an earlier tuning run. On this data the choice had no measurable cost: the difference is −0.003, with an interval of −0.027 to 0.020.

These version 3 rules were chosen after the earlier test results had been seen. The test set is therefore no longer fully independent of them.

### 8.4 New students

| Model | New students (n = 21) | Other students (n = 151) |
|---|---|---|
| TF-IDF | 0.078 | 0.107 |
| Collaborative | 0.066 | 0.175 |
| Hybrid, production | 0.043 | 0.165 |

*NDCG@10, synthetic data. "New" means fewer than five internships interacted with.*

![Cold-start and warm students](figures/fig_cold_warm.png)

*Figure 8. New and other students (synthetic data).*

**This is the main weakness found.** The hybrid scored lower than plain TF-IDF for new students, who are the people most in need of help. With 21 students this is a warning and not a firm result. It was not tuned away, because doing so after seeing the test results would make the test unfair.

### 8.5 Skill extraction

On 60 synthetic resumes, all 609 skills were found with no false positives, so precision and recall were both 1.000. **This is optimistic.** The resumes were generated from the same dictionary that the matcher uses, and the context rules were written with knowledge of the test sentences. Before those rules, precision was 0.938.

Of 5,050 skill names written with aliases, case changes and typing errors, 96.9 % were resolved correctly and none to a wrong skill. The rest were names that could not be resolved, all in postings with typing errors.

### 8.6 Performance

*Through the API on an Apple M4 laptop (CPU only), one user at a time, synthetic data. Measured on 8 December 2026 with MiniLM and the earlier ranking version 2.*

| Measure | Result | Target |
|---|---|---|
| Recommendations over 1,000 internships, 95th percentile | 143 ms | under 2,000 ms |
| Other endpoints, 95th percentile | 56 ms | under 500 ms |
| Two-page resume upload, maximum | 165 ms | under 3,000 ms |
| Peak server memory | 739 MB | under 1,536 MB |

For ranking version 3, the recommender alone takes 7.2 ms at the 95th percentile. The complete API measurement has not been repeated for it. Many simultaneous users were not tested, and the free hosted site is slower, especially after a period without visitors.

### 8.7 Limitations

1. **Synthetic data.** The comparison depends on the generator's assumptions.
2. **No evidence from users.** Demand, usability, trust in the explanations and real relevance are untested.
3. **Small samples.** This applies most to the 21 new students.
4. **Dictionary-based skills.** Skills outside the dictionary are not recognised.
5. **Hosted version differs.** It uses TF-IDF, whose hybrid was not evaluated.
6. **Accessibility is only partly checked.** Automated rules find only some problems, and no screen reader was used.

---

## 9. Conclusion

The project produced a working web application for three roles that filters internships by eligibility, ranks them with a hybrid model and explains each score from its actual parts. It meets its speed and memory targets on a laptop, and all 44 functional requirements are traced to passing tests, with resume extraction checked only on synthetic resumes.

The evaluation gives a more careful answer than "the hybrid is best". On synthetic data it clearly beat the content and popularity baselines, tied with collaborative filtering, and was weak for new students. Its value lies as much in eligibility, explanation and catalogue coverage as in ranking accuracy.

Two lessons stand out. Real postings exposed ranking problems that synthetic data had hidden, and browser tests found defects that hundreds of smaller tests had missed. In both cases, checking the system closer to real use was what helped. The next step is therefore evaluation with real people, before any further tuning.

## 10. Future scope

**First, to complete the evidence:**

1. Run the student survey, recruiter interviews and user acceptance test with 5 to 8 people.
2. Collect human relevance ratings on the prepared sheet of 600 student–internship pairs.
3. Test skill extraction on real, anonymised resumes.
4. Run the Docker setup from a clean clone, and measure the Lighthouse accessibility score.

**Then, to improve the system:**

5. Tune separate weights for new students, and test TF-IDF as an extra signal.
6. Evaluate the TF-IDF version used by the hosted site.
7. Learn weights from real interactions, once enough exist and users have agreed.
8. Measure whether results differ between groups of students, using data collected separately and with consent.
9. Move the session token to a protected cookie, and share the login limit between server processes.

---

## References

All entries are marked **[VERIFY]**: the author must confirm each one against the original before formal submission. On 24 December 2026, the bibliographic details of [1]–[5], [7]–[16] and [18]–[20] were compared with their Crossref records, and [6] with its arXiv record. That confirms that the works exist, not that this report describes them correctly.

[1] P. Resnick and H. R. Varian, "Recommender systems," *Commun. ACM*, vol. 40, no. 3, pp. 56–58, 1997, doi: 10.1145/245108.245121. [VERIFY]

[2] G. Adomavicius and A. Tuzhilin, "Toward the next generation of recommender systems: A survey of the state-of-the-art and possible extensions," *IEEE Trans. Knowl. Data Eng.*, vol. 17, no. 6, pp. 734–749, 2005, doi: 10.1109/TKDE.2005.99. [VERIFY]

[3] M. J. Pazzani and D. Billsus, "Content-based recommendation systems," in *The Adaptive Web*, LNCS vol. 4321. Berlin, Germany: Springer, 2007, pp. 325–341, doi: 10.1007/978-3-540-72079-9_10. [VERIFY]

[4] G. Salton and C. Buckley, "Term-weighting approaches in automatic text retrieval," *Inf. Process. Manage.*, vol. 24, no. 5, pp. 513–523, 1988, doi: 10.1016/0306-4573(88)90021-0. [VERIFY]

[5] N. Reimers and I. Gurevych, "Sentence-BERT: Sentence embeddings using Siamese BERT-networks," in *Proc. EMNLP-IJCNLP*, 2019, pp. 3980–3990, doi: 10.18653/v1/D19-1410. [VERIFY; page numbers may differ between sources]

[6] W. Wang, F. Wei, L. Dong, H. Bao, N. Yang, and M. Zhou, "MiniLM: Deep self-attention distillation for task-agnostic compression of pre-trained transformers," 2020, arXiv:2002.10957. [VERIFY]

[7] B. Sarwar, G. Karypis, J. Konstan, and J. Riedl, "Item-based collaborative filtering recommendation algorithms," in *Proc. 10th Int. Conf. World Wide Web*, 2001, pp. 285–295, doi: 10.1145/371920.372071. [VERIFY]

[8] G. Linden, B. Smith, and J. York, "Amazon.com recommendations: Item-to-item collaborative filtering," *IEEE Internet Comput.*, vol. 7, no. 1, pp. 76–80, 2003, doi: 10.1109/MIC.2003.1167344. [VERIFY]

[9] Y. Hu, Y. Koren, and C. Volinsky, "Collaborative filtering for implicit feedback datasets," in *Proc. 8th IEEE Int. Conf. Data Mining*, 2008, pp. 263–272, doi: 10.1109/ICDM.2008.22. [VERIFY]

[10] A. I. Schein, A. Popescul, L. H. Ungar, and D. M. Pennock, "Methods and metrics for cold-start recommendations," in *Proc. 25th ACM SIGIR Conf.*, 2002, pp. 253–260, doi: 10.1145/564376.564421. [VERIFY]

[11] R. Burke, "Hybrid recommender systems: Survey and experiments," *User Model. User-Adapt. Interact.*, vol. 12, no. 4, pp. 331–370, 2002, doi: 10.1023/A:1021240730564. [VERIFY]

[12] J. Carbonell and J. Goldstein, "The use of MMR, diversity-based reranking for reordering documents and producing summaries," in *Proc. 21st ACM SIGIR Conf.*, 1998, pp. 335–336, doi: 10.1145/290941.291025. [VERIFY]

[13] J. L. Herlocker, J. A. Konstan, and J. Riedl, "Explaining collaborative filtering recommendations," in *Proc. ACM Conf. Comput. Supported Cooperative Work*, 2000, pp. 241–250, doi: 10.1145/358916.358995. [VERIFY]

[14] N. Tintarev and J. Masthoff, "A survey of explanations in recommender systems," in *Proc. IEEE 23rd Int. Conf. Data Eng. Workshop*, 2007, pp. 801–810, doi: 10.1109/ICDEW.2007.4401070. [VERIFY]

[15] J. L. Herlocker, J. A. Konstan, L. G. Terveen, and J. T. Riedl, "Evaluating collaborative filtering recommender systems," *ACM Trans. Inf. Syst.*, vol. 22, no. 1, pp. 5–53, 2004, doi: 10.1145/963770.963772. [VERIFY]

[16] K. Järvelin and J. Kekäläinen, "Cumulated gain-based evaluation of IR techniques," *ACM Trans. Inf. Syst.*, vol. 20, no. 4, pp. 422–446, 2002, doi: 10.1145/582415.582418. [VERIFY]

[17] B. Efron and R. J. Tibshirani, *An Introduction to the Bootstrap*. New York, NY, USA: Chapman & Hall, 1993. [VERIFY]

[18] M. Ferrari Dacrema, P. Cremonesi, and D. Jannach, "Are we really making much progress? A worrying analysis of recent neural recommendation approaches," in *Proc. 13th ACM Conf. Recommender Syst.*, 2019, pp. 101–109, doi: 10.1145/3298689.3347058. [VERIFY]

[19] S. T. Al-Otaibi and M. Ykhlef, "A survey of job recommender systems," *Int. J. Phys. Sci.*, vol. 7, no. 29, 2012, doi: 10.5897/IJPS12.482. [VERIFY; page numbers and second author are not in the Crossref record]

[20] M. Raghavan, S. Barocas, J. Kleinberg, and K. Levy, "Mitigating bias in algorithmic hiring: Evaluating claims and practices," in *Proc. Conf. Fairness, Accountability, Transparency*, 2020, pp. 469–481, doi: 10.1145/3351095.3372828. [VERIFY]

[21] *IEEE Recommended Practice for Software Requirements Specifications*, IEEE Std 830-1998, 1998. [VERIFY]

[22] *The Digital Personal Data Protection Act, 2023*, Government of India, 2023. [VERIFY]

## Appendix: where to find the details

| Topic | Document |
|---|---|
| Plan, risks and schedule | [`00_project_plan.md`](00_project_plan.md) |
| Requirements, survey and interview guide | [`01_requirements.md`](01_requirements.md) |
| Feasibility, use cases, data flow and traceability | [`02_analysis.md`](02_analysis.md) |
| Architecture, schema, API and algorithm | [`03_design.md`](03_design.md) |
| Data generator, evaluation and limitations | [`04_evaluation.md`](04_evaluation.md) |
| Test plan, test cases, defects and user-test form | [`05_testing.md`](05_testing.md) |
| Using the website | [`user_manual.md`](user_manual.md) |
| Hosting | [`deploy_render.md`](deploy_render.md) |
| Installing and running | [`README.md`](../README.md) |
| Running the test suites | [`qa/README.md`](../qa/README.md) |
