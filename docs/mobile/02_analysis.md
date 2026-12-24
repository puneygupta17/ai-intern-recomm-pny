# Mobile 02 — Analysis for the Android App

**Status:** v1.0, Phase 11, 24 December 2026.

## 1. Use cases

```mermaid
flowchart LR
    S((Student))
    subgraph App[Android app]
        U1[UC-M1 Register, log in, stay logged in]
        U2[UC-M2 Manage profile and preferences]
        U3[UC-M3 Upload resume and confirm skills]
        U4[UC-M4 Review recommendations]
        U5[UC-M5 Search internships]
        U6[UC-M6 View detail and apply]
        U7[UC-M7 Track and withdraw applications]
        U8[UC-M8 Delete resume or account]
    end
    S --- U1 & U2 & U3 & U4 & U5 & U6 & U7 & U8
    U4 --> U6
    U5 --> U6
    U6 -.imported posting.-> X[Company site or job board]
```

| Use case | Main flow | Exceptions |
|---|---|---|
| UC-M1 | Enter e-mail and password → tokens saved → Home | Wrong password; 5 failures (429); recruiter or admin account; server asleep; no connection |
| UC-M2 | Open Profile → choose a section → edit → Save | Refused value (422) shows the field messages |
| UC-M3 | Pick a PDF → upload → review skills → Add | Not a PDF, over 5 MB, no text layer, no skills found |
| UC-M4 | Open For you → read reasons → save, dismiss or open | Profile incomplete; nothing eligible |
| UC-M5 | Type or filter → results → open | No results |
| UC-M6 | Read detail and gap → cover note → Apply | Not eligible; already applied; closed meanwhile; imported posting |
| UC-M7 | Open Applications → history → Withdraw → confirm | Already shortlisted |
| UC-M8 | Profile → Delete → confirm (account: password) | Wrong password |

## 2. Session renewal (FR-M-02, BR-M-01)

```mermaid
sequenceDiagram
    participant A as App
    participant K as Encrypted storage
    participant B as Backend
    participant D as Database
    A->>B: POST /auth/login {remember: true}
    B->>D: store hash of refresh token R1
    B-->>A: access token, R1
    A->>K: save R1
    Note over A,B: 60 minutes later
    A->>B: GET /students/me/recommendations
    B-->>A: 401
    A->>K: read R1
    A->>B: POST /auth/refresh {R1}
    B->>D: mark R1 used, store hash of R2
    B-->>A: new access token, R2
    A->>K: replace R1 with R2
    A->>B: repeat the request
    B-->>A: 200
```

Requests that fail at the same moment share one refresh call. What the server decides about a refresh token:

```mermaid
flowchart TD
    T[Refresh token received] --> F{Known and not expired?}
    F -- no --> L[401: log in again]
    F -- yes --> U{Used before?}
    U -- "yes, over 60 s ago" --> E[End the whole session] --> L
    U -- "no, or within 60 s" --> C{Account active?}
    C -- no --> N[403: account deactivated]
    C -- yes --> R[Mark used, return new tokens]
```

The 60 seconds cover a phone that lost the answer on a bad connection and asks again.

## 3. Resume upload (FR-M-09)

```mermaid
flowchart TD
    A[Tap Upload resume] --> B[Phone's file picker, PDF only]
    B -- cancelled --> Z[Nothing changes]
    B --> C{Over 5 MB?}
    C -- yes --> M1[Message on the phone]
    C -- no --> D[POST /students/me/resume]
    D -- refused --> M2[Show the server's reason]
    D -- 201 --> E[Show skills found, new ones ticked]
    E --> G{Student confirms?}
    G -- no --> H[Resume kept, no skill added]
    G -- yes --> I[POST /students/me/resume/confirm] --> J[Skills added to the profile]
```

## 4. Slow server and no connection (NFR-M-03, NFR-M-04)

```mermaid
flowchart TD
    S[App opens] --> K{Refresh token stored?}
    K -- no --> L[Login screen]
    K -- yes --> R[Renew the session, up to 90 s]
    R -->|over 6 s| W[Show: waking up the server] --> R
    R -- success --> H[Home]
    R -- 401 or 403 --> L
    R -- no answer --> O[Cannot reach the server: Try again, session kept]
    O --> R
```

## 5. Traceability matrix

`FR-S` rules are already covered on the server by the web test cases; the tests here check the app. **Results: all pending** until recorded in `04_testing.md` with real output.

| Requirement | Design (`03_design.md`) | Test case | Test | Result |
|---|---|---|---|---|
| FR-M-01 | §3 Login, Register | TC-M-01 | Register and log in; wrong password message | Pending |
| FR-M-02, BR-M-01 | §4.2 | TC-M-02 | API tests in `test_refresh_tokens.py`: rotation, reuse, grace, expiry | Pending |
| FR-M-02 | §4.3 | TC-M-03 | App client: expired token renewed once, parallel requests share it | Pending |
| FR-M-02 | §4.3 | TC-M-04 | Close and reopen the app on the emulator | Pending |
| FR-M-03 | §4.2 | TC-M-05 | Log out; old refresh token gives 401; logout without a connection | Pending |
| BR-M-02 | §4.2 | TC-M-06 | API: password reset and deactivation block renewal | Pending |
| FR-M-04 | §4.3 | TC-M-07 | Recruiter login is refused, no token stored | Pending |
| FR-M-05 | §3 Forgot password | TC-M-08 | Same message for known and unknown addresses | Pending |
| FR-M-06 | §3 Education | TC-M-09 | Save and compare with the website; CGPA 10.01 | Pending |
| FR-M-07 | §3 Skills | TC-M-10 | Add by alias; remove; change proficiency | Pending |
| FR-M-08 | §3 Preferences | TC-M-11 | Save and compare with the website | Pending |
| FR-M-09 | §3 Resume | TC-M-12 | Upload, untick one skill, confirm; non-PDF, large and scanned files | Pending |
| FR-M-10, FR-M-11 | §3 Resume, Account | TC-M-13 | Delete resume; delete account with wrong and right password | Pending |
| FR-M-12, NFR-M-09 | §3 For you | TC-M-14 | Same list and percentages as the API and website | Pending |
| FR-M-13 | §3 For you, Saved | TC-M-15 | Save, unsave, dismiss, undo | Pending |
| FR-M-14 | §3 Search | TC-M-16 | Filters and paging give the API's total | Pending |
| FR-M-15 | §3 Internship | TC-M-17 | Gap and breakdown match the API | Pending |
| FR-M-16 | §3 Internship | TC-M-18 | Apply once; ineligible disabled; imported opens outside; Himalayas link | Pending |
| FR-M-17 | §3 Applications | TC-M-19 | History; withdraw before and after shortlisting | Pending |
| FR-M-18 | §3 Home | TC-M-20 | Summary matches the API | Pending |
| FR-M-19, BR-M-03 | §4.4 | TC-M-21 | Raise `MIN_ANDROID_BUILD`; update message appears | Pending |
| FR-M-20 | §5 | TC-M-22 | Notification on a real phone | Later increment |
| FR-M-21 | §6 | TC-M-23 | Reminder created and removed | Later increment |
| FR-M-22 | §6 | TC-M-24 | Read lists in flight mode; erased at logout | Later increment |
| NFR-M-01, NFR-M-02, NFR-M-11 | §7 | TC-M-25 | Storage review; HTTPS only; APK permissions | Pending |
| NFR-M-03, NFR-M-04, NFR-M-05 | §3 | TC-M-26 | Slow message, flight mode, empty and error states | Pending |
| NFR-M-06, NFR-M-07, NFR-M-08 | §2, §3 | TC-M-27 | TalkBack, largest font, dark mode, 360 dp | Pending |
| NFR-M-09 | §2 | TC-M-28 | Copied helpers equal the website's files | Pending |
| NFR-M-10 | §4 | TC-M-29 | Full existing test run | Pending |
| NFR-M-12 | §1 | TC-M-30 | Lint clean, versions pinned | Pending |

## 6. Viva questions

1. What happens when a refresh token is stolen and both the thief and the student use it?
2. Why is there a 60-second grace period, and what does it cost in security?
3. Why is the resume size checked on the phone when the server checks it anyway?
4. Why does a start-up without a connection not show the login screen?
5. Why do parallel requests share one refresh call?
