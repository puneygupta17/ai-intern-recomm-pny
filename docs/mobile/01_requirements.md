# Mobile 01 — Requirements for the Android App

**Status:** v1.0, Phase 10, 24 December 2026. The web SRS (`docs/01_requirements.md`) stays the source of truth for what each student feature does. This document adds what is specific to the app.

## 1. Users and environment

One user type: **students**. Phones with Android 7 or later, often on mobile data, sometimes with no connection. The app needs the live API; there is no offline account creation.

## 2. Functional requirements

Priority: **M** Must, **S** Should. "Web ID" is the requirement whose rules apply unchanged.

| ID | Requirement | Web ID | P | Acceptance criteria |
|---|---|---|---|---|
| FR-M-01 | Register as a student and log in | FR-S-01, FR-S-02 | M | A valid registration opens the app logged in. Wrong credentials show the server's generic message. Register always sends role *student*. |
| FR-M-02 | Stay logged in | FR-S-02 | M | After the access token expires, the next request succeeds without a login screen. After closing and reopening the app, the student is still logged in. After 60 days without use, a login is needed. |
| FR-M-03 | Log out | FR-S-02 | M | The login screen appears and the refresh token no longer works on the server. With no connection, the token is still removed from the phone. |
| FR-M-04 | Turn away other roles | FR-R-02 | M | A recruiter or admin who logs in sees "use the website", and no session is kept. |
| FR-M-05 | Ask for a password-reset link | FR-S-02 | M | The app shows the same message for known and unknown addresses. The link opens the website. |
| FR-M-06 | Edit education | FR-S-03 | M | Saved values appear on the website. A CGPA outside 0–10 cannot be saved. |
| FR-M-07 | Add and remove skills with a proficiency | FR-S-04 | M | Typing an alias finds the dictionary skill. Free text cannot be added. |
| FR-M-08 | Edit interests and preferences | FR-S-05 | M | Saved values appear on the website. |
| FR-M-09 | Upload a PDF resume and confirm the skills found | FR-S-06, FR-S-07 | M | The phone's file picker offers PDFs. No skill is added before the student confirms. A file that is too large or has no text shows the reason. |
| FR-M-10 | Delete the resume | FR-S-16 | M | After confirmation the resume is gone; skills stay. |
| FR-M-11 | Delete the account | FR-S-17 | M | The option is inside the app, asks for the password, and returns to the login screen. A wrong password deletes nothing and does not log the student out. |
| FR-M-12 | See recommendations with score and reasons | FR-S-08 | M | Same internships, order and percentages as the website for the same student and moment. |
| FR-M-13 | Save, unsave, dismiss and undo | FR-S-12, FR-S-13 | M | Each action changes the list at once and is still there after a refresh. |
| FR-M-14 | Search and filter with paging | FR-S-11 | M | The same filters give the same total as the website. Ineligible internships show the reason. |
| FR-M-15 | See internship details, skill gap and score breakdown | FR-S-09 | M | Required and preferred gaps match the website. |
| FR-M-16 | Apply, or open the company's site for an imported posting | FR-S-14 | M | Applying adds one application. When not eligible, Apply is disabled. An imported posting opens its external address. A Himalayas posting shows a link to Himalayas. |
| FR-M-17 | See applications with status history, and withdraw | FR-S-15 | M | Withdraw is offered only before shortlisting and asks for confirmation. |
| FR-M-18 | See the home summary and the skills to learn next | FR-S-10 | M | Shows completeness, top matches, skills to learn and application counts. |
| FR-M-19 | Ask for an update when the build is too old | — | S | With `MIN_ANDROID_BUILD` above the app's build number, the app shows only the update message. |
| FR-M-20 | Notify on a status change | FR-S-15 | S | **Later increment; needs Firebase.** Changing a status on the website shows a notification on a real phone. Opening it shows the applications. |
| FR-M-21 | Remind before a saved internship's deadline | FR-S-12 | S | **Later increment.** The reminder is created on the phone and removed when the internship is unsaved. |
| FR-M-22 | Read the last loaded lists offline | — | S | **Later increment.** Lists show the time they were loaded, and are erased at logout. |

## 3. Non-functional requirements

| ID | Requirement | P | How it is checked |
|---|---|---|---|
| NFR-M-01 | **Tokens:** the refresh token is kept only in the phone's encrypted storage; the access token only in memory. Neither appears in logs. | M | Code review and unit test |
| NFR-M-02 | **Transport:** a release build talks to the API over HTTPS only | M | Try an `http://` address in a release build |
| NFR-M-03 | **Slow server:** a request may take 90 seconds. After 6 seconds of loading, the app explains that the server is waking up. | M | Component test; live site after 15 idle minutes |
| NFR-M-04 | **No connection:** every screen shows a message and "Try again", and the session is kept | M | Flight mode test |
| NFR-M-05 | **States:** every screen that loads data has loading, empty and error states | M | Component tests and a manual pass |
| NFR-M-06 | **Accessibility:** controls have labels, touch targets are at least 48 dp, text follows the phone's font size, TalkBack can complete the main flow | M | Manual TalkBack pass and the largest font size |
| NFR-M-07 | **Appearance:** follows the phone's light or dark setting | S | Manual check of every screen in both |
| NFR-M-08 | **Compatibility:** Android 7 (API 24) and later; screens 360 dp wide and up | M | Emulator checks |
| NFR-M-09 | **Same rules:** the app holds no scoring or eligibility logic; copied helpers stay equal to the website's | M | Code review; test that compares the files |
| NFR-M-10 | **Website unaffected:** API changes only add | M | All existing suites pass |
| NFR-M-11 | **Fairness and privacy:** NFR-11 to NFR-14 apply. The app asks for no contacts, location, camera or broad storage permission. | M | Read the permissions of the built APK |
| NFR-M-12 | **Pinned versions** and a clean lint | M | `npm run lint` |

## 4. Mobile business rules

| ID | Rule |
|---|---|
| BR-M-01 | A refresh token works once. Using an old one again after 60 seconds ends that session. |
| BR-M-02 | A password reset ends every mobile session. A deactivated account cannot renew one. |
| BR-M-03 | A published app version keeps working until `MIN_ANDROID_BUILD` is raised. |

## 5. Google Play rules that affect the app

| Rule | What it means here | Confirmed? |
|---|---|---|
| New apps must target API 36 | Expo SDK 58 targets 36 | Yes [1][2] |
| A new personal account needs a closed test: 12 testers opted in for 14 days in a row | Recruit 15–20 people | Yes [3] |
| An app with accounts must offer deletion in the app **and** through a web address | In-app: FR-M-11. The website needs a page that explains deletion | `[VERIFY]` |
| Public privacy policy address | The website's `/privacy` page must also describe the app | `[VERIFY]` |
| Data safety form: name, e-mail, education, resume | Fill it in from the data the API stores | `[VERIFY]` |
| Reviewers need a way to log in | A demo student account | `[VERIFY]` |
| Upload format is an app bundle (AAB), not an APK | Build both | `[VERIFY]` |

Sources: [1] https://support.google.com/googleplay/android-developer/answer/11926878 · [2] https://docs.expo.dev/versions/latest/ · [3] https://support.google.com/googleplay/android-developer/answer/14151465

## 6. Viva questions

1. Why do most mobile requirements point to a web requirement instead of repeating it?
2. Why is the version check (FR-M-19) needed in the first release, before any old version exists?
3. Which requirement proves that the app and the website give the same recommendations?
4. Why does the app keep the session when the server cannot be reached, but end it on a 401?
5. Why are notifications "Should" although they are a main reason for having an app?
