# Mobile 00 — Project Plan for the Android App

**Project:** AI-Based Internship Recommendation System (site name: `intern&INTERN`)
**Author:** Puney (solo developer)
**Plan date:** 24 December 2026
**Duration:** 24 Dec 2026 to 14 Mar 2027 (the same end date as the main project)
**Document status:** v1.0. Android first; the decisions are in §9.

`docs/00_project_plan.md` §3.2 left a native app out of version 1.0. This plan adds it as a second release. The web documents stay as they are; mobile documents live in `docs/mobile/`.

---

## 1. Problem and goal

The site works on a phone, but it cannot tell a student that an application was shortlisted, it logs them out every 60 minutes, and it is not in an app store.

**Goal:** an Android app for **students**, using the existing API and recommender. It is written in React Native, so the same code can become an iOS app in a later release.

| ID | Objective | Measure of success |
|---|---|---|
| MO1 | Students can do every student task in the app | Every student requirement (FR-S-01 to FR-S-17) passes a test on Android |
| MO2 | The app does what the site cannot | The student stays logged in between uses; in a later increment, a status change produces a notification on a real phone |
| MO3 | Reuse, not a second system | No recommender logic in the app; the same student gets the same list and scores on web and mobile |
| MO4 | The website keeps working | All existing test suites still pass after the backend changes |
| MO5 | Real people use it | A closed test with at least 12 real testers; only real responses are reported |

## 2. Scope

| | Features |
|---|---|
| **Must** | Register, log in, stay logged in; profile, skills and preferences; PDF resume upload and skill confirmation; recommendations with reasons; skill gap; search and filters; save, dismiss, apply, withdraw; application status; delete resume and account; clear state while the server wakes up |
| **Should** | Dark mode; "please update" screen. Later increment: push notification on a status change (needs the developer's Firebase project); on-device reminder before a saved internship's deadline; last loaded lists readable offline |
| **Could** | Share an internship; open website links in the app; fingerprint or face unlock |
| **Won't (this release)** | iOS, recruiter screens, admin screens (stay on the web), the animated public pages, payments, chat |

**Why students first:** they need quick checks and notifications most. Posting forms and admin tables suit a large screen. A recruiter or admin who logs in to the app is told to use the website.

**Why Android first:** the Android tools are already installed, an APK can be shared for free, and iOS needs a simulator download that the Mac's disk has little room for, plus a paid account for the App Store.

## 3. Feasibility

### 3.1 What exists already (checked 24 Dec 2026)

| Item | Finding | Effect on the app |
|---|---|---|
| REST API | Complete for students, under `/api/v1`, live over HTTPS | The app calls it directly |
| Login | Bearer token in a header, no cookies | Works in a native app unchanged |
| Web code | The `useApi` hook and the format, source and profile helpers have no browser code | Copied unchanged; screens are rewritten because HTML and Tailwind CSS do not run natively |
| Account deletion | `POST /students/me/delete-account` exists | Deletion can be offered in the app |
| Android tools | Android Studio, SDK 37, Java 17 and a Pixel 8 emulator are installed | Ready |
| Disk | 11 GB free on the internal disk, 104 GB on the project drive | Keep build files on the project drive |

### 3.2 Gaps in the backend and hosting

| ID | Gap | Change | State |
|---|---|---|---|
| G1 | The token lasts 60 minutes and could not be renewed | `refresh_tokens` table, `POST /auth/refresh`, `POST /auth/logout`, `remember` at login | Written (design §4) |
| G2 | The server cannot reach a phone | Device token table, register and unregister endpoints, and a send after a status change | Planned; needs Firebase |
| G3 | The free server sleeps after 15 idle minutes and takes about a minute to wake [1]; the web client gives up after 30 seconds | 90-second limit and a "Waking up the server" message in the app | App |
| G4 | Password-reset e-mail is not configured on the live site | Add the pending Brevo variables before testers join | Pending (developer) |
| G5 | Old app versions stay on phones after a deploy | `/api/v1` may only gain fields and endpoints; `min_android_build` in `/meta/options` | Written (design §4) |
| G6 | Every push to `main` deploys | Backend changes merge only after the full test run passes and the developer agrees | Rule |

### 3.3 Technology choice

| Option | For | Against | Decision |
|---|---|---|---|
| **React Native + Expo (SDK 58)** | Same language, React hooks and Axios as the site; real native screens; file picker and secure storage included; iOS stays possible from the same code | Screens are rewritten | **Chosen** |
| Capacitor (wrap the site) | Fastest; almost no new screens | Still a web page in a shell | Rejected |
| Flutter | One codebase, good performance | New language (Dart); no reuse of the JavaScript code | Rejected |
| Kotlin | Best Android fit | New language; an iOS app would be a second project | Rejected |
| Installable website (PWA) | Cheapest | Not a native app | Rejected |

SDK 58 is the current stable release. It uses React Native 0.88, supports Android 7+, targets Android API 36, and needs Node 22.13+ [2]. API 36 is the level Google Play requires for new apps [3]. SDK 59 is in beta, with a stable release planned for early January [4]; stay on 58 unless a needed fix requires 59.

### 3.4 Cost

| Item | Cost | When |
|---|---|---|
| Expo, emulator, APK on a phone | Free | Now |
| Google Play developer account | One-time fee, 25 USD `[VERIFY]` | Before the closed test |

## 4. Architecture (detail in `03_design.md`)

```mermaid
flowchart LR
    subgraph Phone
        UI[Screens - Expo Router] --> Hooks[Hooks and auth state]
        Hooks --> Client[Axios client]
        Client --> Secure[(Encrypted storage: refresh token)]
    end
    Web[Existing website] --> API
    Client -->|HTTPS /api/v1| API[FastAPI backend]
    API --> Rec[Hybrid recommender]
    API --> DB[(PostgreSQL)]
    API -.->|later increment| Push[Push service]
    Push -.-> UI
```

The app contains no scoring or eligibility rules. The server decides; the app displays.

## 5. SDLC model and phases

The model is again **iterative and incremental**. Requirements, analysis and design come first because an installed app cannot be corrected as quickly as a website. The app is then built in increments that each run on a phone.

| Phase | Planned dates | Work | Output | Finished when |
|---|---|---|---|---|
| **9 Planning** | 24 – 27 Dec | Scope, feasibility, technology, risks | This document | §9 is decided |
| **10 Requirements** | 28 Dec – 3 Jan | `FR-M-xx`, `NFR-M-xx`, Google Play rules, tester recruitment | `01_requirements.md` | Each requirement has a priority and an acceptance test |
| **11 Analysis** | 4 – 10 Jan | Use cases, flows, traceability matrix | `02_analysis.md` | Every requirement has a design element and a test case |
| **12 Design** | 11 – 17 Jan | Navigation, wireframes, components, API and table changes, security | `03_design.md` | Design reviewed |
| **13 Backend** | 18 – 24 Jan | G1 and G5 with a migration and tests | Backend update | New and existing suites pass |
| **14 App** | 25 Jan – 21 Feb | Increments 1–4 (below) | `mobile/` | All Must items run on Android |
| **15 Testing** | 22 Feb – 7 Mar | System, security, accessibility and performance tests; 14-day closed test | `04_testing.md` | No open high-severity defect; real feedback recorded |
| **16 Release and docs** | 8 – 14 Mar | Store listing, privacy forms, signed build, user guide, report chapter | Release 1.0 | A release build installs and works on a clean phone |

**Phase 14 increments**

1. **Foundation:** project, theme, navigation, register, login, session renewal.
2. **Profile:** education, skills, preferences, resume upload and confirmation, deletion.
3. **Core value:** recommendations, reasons, skill gap, search, detail, save, dismiss, apply, applications.
4. **Mobile extras:** push notifications (after the developer creates a Firebase project), reminders, offline reading.

**About the dates:** they are the latest dates, based on 15–20 hours a week. Phases 10 to 14 started early, on 24 Dec 2026, when the developer asked to build. The 14-day closed test cannot be shortened, and store review and tester recruitment depend on other people.

```mermaid
gantt
    title Android app plan (latest dates)
    dateFormat YYYY-MM-DD
    axisFormat %d %b
    section Plan and design
    Phase 9 Planning        :p9, 2026-12-24, 4d
    Phase 10 Requirements   :p10, after p9, 7d
    Phase 11 Analysis       :p11, after p10, 7d
    Phase 12 Design         :p12, after p11, 7d
    section Build
    Phase 13 Backend        :p13, after p12, 7d
    Phase 14 App            :p14, after p13, 28d
    section Verify and release
    Recruit 12 testers      :rec, 2026-12-28, 56d
    Phase 15 Testing        :p15, after p14, 14d
    Phase 16 Release        :p16, after p15, 7d
```

## 6. Test plan (summary)

| Level | Tool | Covers |
|---|---|---|
| Unit and component | Jest (`jest-expo`), React Native Testing Library | API client, helpers, forms, loading, empty and error states |
| Backend | pytest, plus the QA dashboard suites | Refresh-token rotation, reuse, expiry, revocation; access matrix |
| System | Emulator against a local backend | Register → resume → recommendations → apply → withdraw |
| Real device | Manual checklist | File picker, small screen, large text, TalkBack, no network |
| User acceptance | Closed test | The testers can also complete the pending UAT form for TC-062, with mobile results reported separately |

Test cases are numbered `TC-M-xx` (`02_analysis.md` §5).

## 7. Risks

Likelihood (L) and impact (I) run from 1 to 3; score = L × I.

| ID | Risk | L | I | Score | Mitigation |
|---|---|---|---|---|---|
| MR1 | Fewer than 12 testers. A new personal Play account needs 12, opted in for 14 days in a row [5] | 3 | 3 | **9** | Recruit now and aim for 15–20; fallback is an APK download |
| MR2 | A backend change breaks the live site | 2 | 3 | 6 | Only add to the API; full test run before each merge |
| MR3 | A sleeping server looks like a broken app to users and store reviewers | 3 | 2 | 6 | G3; consider paid hosting for the review period |
| MR4 | Listings expire if the import is not repeated before 22 Jan 2027 | 2 | 3 | 6 | Repeat the import by 20 Jan and again before the closed test |
| MR5 | Store rejection | 2 | 2 | 4 | Rules in `01_requirements.md` §5; demo account and privacy policy ready |
| MR6 | Low internal disk space stops the emulator or a build | 2 | 2 | 4 | Build files on the project drive |
| MR7 | A stolen phone exposes the session | 1 | 3 | 3 | Refresh token in encrypted storage; it can be revoked |

## 8. Definition of done

Code runs on Android, tests pass with real output, documents and the traceability matrix are updated, no secret is in Git, and synthetic data is labelled.

## 9. Decisions (24 Dec 2026)

| ID | Question | Decision |
|---|---|---|
| MD-1 | Which technology? | Accepted: React Native + Expo |
| MD-2 | Which users in release 1? | Accepted: students only; recruiters later; admin stays on the web |
| MD-3 | How will it be released? | **Changed to Android only:** an APK, then a Google Play closed test. iOS moves to a later release |
| MD-4 | May the frozen backend design change for G1, G2 and G5? | Accepted: by adding to it only |

The developer changed MD-3 ("leave iOS for now, build for Android first") and raised no objection to the other recommendations, so they stand.

## 10. Viva questions for this phase

1. Why React Native and not Flutter, Kotlin or a wrapped website, when only Android is built now?
2. Why does the recommender stay on the server?
3. Why is a 60-minute token acceptable on the web but not in an app, and how do refresh tokens keep it safe?
4. Why must the API stay backward compatible once an app is published?
5. Which activity in this plan cannot be shortened, and why?

## Sources (checked 24 Dec 2026 through search results; re-read each page before release)

1. Render, FAQ: https://render.com/docs/faq
2. Expo, SDK reference: https://docs.expo.dev/versions/latest/
3. Google Play, target API level: https://support.google.com/googleplay/android-developer/answer/11926878
4. Expo, SDK 59 beta: https://expo.dev/changelog/sdk-59-beta
5. Google Play, testing requirements: https://support.google.com/googleplay/android-developer/answer/14151465
