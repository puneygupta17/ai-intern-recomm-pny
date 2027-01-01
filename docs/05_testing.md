# 05 — Testing

**Phase 7 · AI-Based Internship Recommendation System**

This document covers the test plan, the 78 test cases planned in the traceability matrix (TC-001 to TC-078), the required edge cases, security and performance testing, coverage, defects, and a user-acceptance (UAT) form to give real users.

Every number below comes from a real run on 8 Dec 2026, except the browser checks (TC-059, TC-060, §6) and defects D-07 to D-16, which come from the QA suites and a phone review on 24 Dec 2026. All data used in testing is **synthetic** (the Phase 4 generator or test fixtures). There are no real users, real resumes or survey responses yet. Items that need them are marked *Not run* and listed in §10.

---

## 1. Summary

| Measure | Result | Target | Source |
|---|---|---|---|
| Automated tests | **279**: 276 passed, 0 failed, 3 skipped (the live smoke tests, which need a running server; passed separately in Phase 6) | All pass | `python tests/run_all.py` |
| Recommender tests (`ml/`) | 96 passed in 5.7 s | — | pytest |
| Backend tests (`backend/`) | 111 passed in 33.1 s, on PostgreSQL 15 | — | pytest |
| Frontend tests (`frontend/`) | 69 passed, 3 skipped, in 2.7 s | — | Vitest |
| Backend line coverage | **98.9 %** (2,354 statements, 25 missed) | ≥ 70 % (NFR-21) | pytest-cov |
| Recommender line coverage | 91.4 % for `ml/recsys`, 97.6 % for `ml/datagen` (68.5 % for all of `ml/`, see §7) | — | pytest-cov |
| Frontend line coverage | 66.1 % (902 lines, 306 missed) | — (no target in the SRS) | @vitest/coverage-v8 |
| Access-control matrix | 51 protected endpoints × (no token + 3 roles) = 204 checks, all as specified | 100 % | `test_access_matrix.py` |
| Recommendations, 1,000 open internships | p95 **143 ms** (median 66 ms, n = 100) | p95 < 2 s (NFR-01) | `tests/perf/perf_check.py` |
| Other endpoints | p95 56 ms over 210 requests; slowest endpoint p95 134 ms | p95 < 500 ms (NFR-02) | same |
| Resume upload + extraction (2-page PDF) | max 165 ms (n = 10) | < 3 s (NFR-03) | same |
| Server memory | 632 MB idle, 739 MB peak | < 1.5 GB (NFR-25) | same |
| Test cases TC-001 to TC-078 | 73 Pass, 3 Pass with a gap noted, 2 Not run | — | §4 |

The two test cases not run need real users (TC-062) or Docker (TC-067, Phase 8). TC-059 and TC-060 were run in a real browser on 24 Dec 2026; the Lighthouse score in TC-060 has not been measured. TC-043 passes on synthetic resumes only; real, hand-checked resumes are still needed. See §10.

---

## 2. Test plan

### 2.1 Scope and levels

| Level | What it checks | Where it lives | Tools |
|---|---|---|---|
| **Unit** | Pure functions and classes: eligibility rules, scorers, hybrid ranking, skill normalisation, metrics, password hashing, tokens, log redaction, posting validation and formatters | `ml/tests/`, `backend/tests/unit/`, `frontend/src/test/units.test.js` | pytest, Vitest |
| **Integration (API)** | Each endpoint through FastAPI's test client against a real PostgreSQL database (`intern_rec_test`, rebuilt by every run), with migrations applied | `backend/tests/api/` | pytest, httpx, PostgreSQL 15 |
| **Component / UI** | Pages and components rendered in jsdom against a mocked API: states, accessibility names, the requests sent | `frontend/src/test/*.test.jsx` | Vitest, Testing Library |
| **System** | The real frontend against the real backend and the seeded synthetic data, for all three roles | `frontend/src/test/live.test.jsx` (`LIVE_API=1`) | Vitest, uvicorn |
| **Security** | Access matrix, tokens, rate limiting, upload validation, log redaction, secret scan | §5 | pytest, git grep |
| **Performance** | NFR-01/02/03/25 at the SRS's data size (500 students, 1,000 internships) | `tests/perf/perf_check.py` | httpx, `ps` |
| **Evaluation** | Recommender quality and reproducibility (NFR-24) | `ml/evaluation/` | Phase 4 scripts |
| **User acceptance** | Real users complete the main tasks; NFR-18 timing; usability score | §9 (form) | Manual |

Out of scope for v1.0: load testing with many concurrent users (the SRS sets single-user targets), cross-browser testing beyond one Chromium-based browser, and penetration testing by a third party.

### 2.2 Environment

| Item | Version |
|---|---|
| Machine | Apple M4 (arm64, 10 cores), 16 GB RAM, CPU only |
| Python | 3.11.15; pytest 9.2.0, pytest-cov 7.1.0 (coverage 7.18.0), httpx 0.29.0, ruff 0.12.0 |
| Database | PostgreSQL 15.18 (Homebrew): `intern_rec_test` for tests, `intern_rec_perf` for performance |
| Node | 22.23.5; Vitest 5.1.2, @vitest/coverage-v8 5.1.2, Testing Library React 16.3.3, user-event 14.6.14, jsdom 31.0.1, ESLint 10.16.0 |
| Embedding model | `all-MiniLM-L6-v2`, offline (`HF_HUB_OFFLINE=1`). The backend tests use the TF-IDF embedder for speed, plus one smoke test with the real model; the performance run uses MiniLM. |

### 2.3 Entry and exit criteria

- **Entry:** the code builds; migrations apply to an empty database; the linters pass (ruff, ESLint).
- **Exit (per release):** every automated test passes; backend coverage ≥ 70 %; every performance target met; the live smoke test passes against the seeded backend; no open defect of severity High.
- **Not a release gate yet:** UAT (§9), which needs real users, and the Lighthouse score (TC-060).

### 2.4 How to run

```bash
# repo root, venv active, PostgreSQL running
python tests/run_all.py                    # all suites with reports → reports/ (~50 s); exit 0 only if all pass
DEMO_PASSWORD=… python tests/perf/perf_check.py --prepare   # once: seed intern_rec_perf (synthetic)
DEMO_PASSWORD=… python tests/perf/perf_check.py             # performance → reports/perf/perf.json (~20 s)
cd frontend && npm run test:coverage       # frontend coverage summary
ruff check ml backend tests && (cd frontend && npm run lint)
```

The test dashboard (https://claude.ai/artifact/2xyw9ZrQkWQgvaGnbwWgJj) is built from the same reports.

---

## 3. Test data

- **Fixtures** (`backend/tests/helpers.py`, `frontend/src/test/fixtures.js`): small hand-made objects with known answers, such as a student with Python and SQL and a posting that needs Python and Docker, so each expected value can be worked out by hand.
- **Synthetic dataset** (Phase 4 generator, seed 42): 500 students, 1,000 internships and 60 companies, used by the evaluation and the performance run. Accounts are `@demo.example` and names are "Demo Student 001" and so on. It is never presented as real.
- **Synthetic PDFs**, generated with fpdf2: a resume with a text layer, one without, a truncated file, a renamed executable header, and an oversized file.

---

## 4. Test cases

**Status key:** *Pass* (automated test passed in the 8 Dec 2026 run, or for TC-059 and TC-060 the 24 Dec 2026 run, or a measurement met its target) · *Pass, gap noted* (passes, but part of the acceptance criterion is not checked; the gap is stated) · *Not run* (needs input this phase cannot supply; see §10).

Test names are the pytest or Vitest names, so a reader can find each one with `grep`. "API" tests are in `backend/tests/api/`, "unit" tests in `backend/tests/unit/` or `ml/tests/`, and "UI" tests in `frontend/src/test/`.

### 4.1 Student (FR-S)

| ID | Req | Steps | Expected | Actual | Status |
|---|---|---|---|---|---|
| TC-001 | FR-S-01 | Register a student; register the same email again; register with a 7-character password. (API `test_register_student_and_login`, `test_duplicate_email_is_rejected`, `test_short_password_and_admin_role_are_rejected`; UI `morePages` › Register) | Account created; duplicate → 409; short password → 422; the UI keeps *Create account* disabled under 8 characters | As expected | Pass |
| TC-002 | FR-S-02 | Log in with correct, wrong-password and unknown-email credentials; log out in the UI. (API `test_wrong_password_and_unknown_email_get_the_same_generic_error`; UI `auth.test.jsx` › Login, `authProvider.test.jsx`) | JWT returned; both failures give the same generic message; logout removes the stored token | As expected; the error bodies are identical for both failures | Pass |
| TC-003 | FR-S-03, BR-08 | Save education; send CGPA 10.5 and an unknown degree. (API `test_profile_starts_empty_and_education_persists`, `test_profile_rejects_out_of_range_cgpa_and_unknown_degree`; UI `morePages` › Education) | Values persist; out-of-range CGPA and unknown degree → 422; the UI blocks 10.5 before sending | As expected | Pass |
| TC-004 | FR-S-04 | Add skills by id, then an unknown, a duplicate and an inactive skill; search "ReactJS". (API `test_skills_put_replaces_the_set`, `test_skills_reject_unknown_duplicate_and_inactive`, `test_skill_autocomplete_matches_names_and_aliases`; unit `test_resolve_aliases[ReactJS-React]`; UI `morePages` › Skills) | Only dictionary skills accepted; aliases resolve to the canonical name | As expected | Pass |
| TC-005 | FR-S-05 | Save interests, cities, work mode, stipend, duration and start date. (API `test_preferences_persist`; unit `test_preference_*`) | Values persist and feed the preference scorer | Values persist; scorer tests pass. The tuned preference weight was 0 (Phase 4); since version 3 of `weights.yaml` it is fixed at 0.20, so preferences also change the score | Pass |
| TC-006 | FR-S-06, NFR-08 | Upload a text PDF; upload a second one. (API `test_upload_extracts_skills_without_saving_them_then_confirm_adds`, `test_replacing_a_resume_deletes_the_old_file`) | Accepted; the new resume replaces the old file | As expected; the old file is no longer in the database | Pass |
| TC-007 | FR-S-07, BR-06 | Upload, read the extracted skills, untick one, confirm. (API `test_upload_extracts_skills_without_saving_them_then_confirm_adds`; UI `morePages` › Resume) | Nothing added before confirming; only the ticked skills added | As expected; the UI sends only `skill_ids: [2]` after Docker is unticked and Python is already present | Pass |
| TC-008 | FR-S-08, FR-E-04 | Request recommendations for a student with matching postings. (API `test_list_has_scores_explanations_and_is_logged_fr_e04_e07`; UI `studentPages` › Recommendations; live test) | Up to N eligible items sorted by score, each with a score, matched and missing skills and contributions | As expected; contributions sum to the score within 0.001 | Pass |
| TC-009 | FR-S-09 | Open a posting's detail and skill gap. (API `test_skill_gap_is_exact_set_difference`, `test_detail_shows_eligibility_explanation_and_records_one_view_per_hour`; UI `studentPages` › InternshipDetail) | The gap is exactly required/preferred skills minus the profile's skills, in two lists | As expected | Pass |
| TC-010 | FR-S-10 | Request the overall skill gap. (API `test_aggregate_skill_gap_fr_s10`) | Missing skills ranked by how many top-N items need them | As expected | Pass |
| TC-011 | FR-S-11, OI-1 | Search with each filter, sort and page; include a posting the student is ineligible for. (API `test_search_filters_sort_and_pagination`, `test_ineligible_internships_are_labelled_in_search_oi1`, `test_search_shows_only_approved_open_before_deadline`; UI `studentPages` › Search) | Only approved, open, unexpired postings; ineligible ones labelled, not hidden; filters kept in the URL | As expected | Pass |
| TC-012 | FR-S-12 | Save twice, list the saved items, unsave. (API `test_save_is_idempotent_and_recorded_once`; UI `morePages` › Saved) | One saved entry and one interaction; the list reloads after unsaving | As expected | Pass |
| TC-013 | FR-S-13 | Dismiss a recommended item, then reload recommendations and search. (API `test_dismiss_hides_from_recommendations_but_not_search`; UI `studentPages` › Recommendations) | Gone from recommendations, still in search; one dismissal interaction | As expected | Pass |
| TC-014 | FR-S-14 | Apply with a cover note. (API `test_apply_creates_application_history_and_interaction`; UI `studentPages` › InternshipDetail) | Application *applied*, with a history row and an interaction | As expected | Pass |
| TC-015 | FR-S-15, OI-4 | List applications with status history; withdraw before and after shortlisting; withdraw someone else's. (API `test_my_applications_list_and_filter`, `test_withdraw_only_before_shortlisting_oi4`, `test_withdraw_someone_elses_application_is_404`; UI `studentPages` › Applications) | Withdraw allowed only before shortlisting; another student's application → 404 | As expected | Pass |
| TC-016 | FR-S-16, NFR-13 | Delete the resume. (API `test_download_and_delete_resume`) | File and record removed; confirmed skills stay | As expected | Pass |
| TC-017 | FR-S-17, NFR-12 | Delete the account with a wrong, then the right, password; try to log in. (API `test_delete_account_removes_everything`; UI `studentPages` › Delete account) | All personal rows and the resume file gone; login fails | As expected: user, profile, skills, interactions, logs, applications and file removed; login → 401 | Pass |

### 4.2 Recruiter (FR-R)

| ID | Req | Steps | Expected | Actual | Status |
|---|---|---|---|---|---|
| TC-018 | FR-R-01 | Register a recruiter with and without a company. (API `test_recruiter_needs_company_and_starts_pending`; UI `morePages` › Register) | Account *pending approval*; company required | As expected | Pass |
| TC-019 | FR-R-02 | Log in as a pending and a rejected recruiter and try to post. (API `test_pending_recruiter_sees_status_but_cannot_post_fr_r02`, `test_rejected_recruiter_sees_reason`; UI `staffPages` › RecruiterDashboard) | Status visible; posting endpoints → 403; the rejection reason is shown | As expected | Pass |
| TC-020 | FR-R-03 | Edit the company profile, including its name. (API `test_update_company_profile_but_not_its_name_fr_r03`) | Changes persist; the recruiter cannot change the company name (design §6: only an admin can) | As expected | Pass |
| TC-021 | FR-R-04 | Create a complete posting, then nine invalid ones. (API `test_create_posting_is_pending_with_all_fields_fr_r04`, `test_posting_validation`; UI `staffPages` › PostingEditor, `units` › validatePosting) | Valid → *pending approval*; each invalid case → 422; the UI lists every problem and sends nothing | As expected | Pass |
| TC-022 | FR-R-05, OI-3 | Edit an open, a rejected and another recruiter's posting. (API `test_editing_open_posting_stays_open_and_is_live_oi3`, `test_editing_rejected_posting_resubmits_it`, `test_other_recruiters_posting_is_404_nfr06`, `test_patch_validates_the_merged_posting`) | Open stays open and live; rejected is resubmitted; another's → 404 | As expected | Pass |
| TC-023 | FR-R-06 | Close a posting; try to edit it; search for it. (API `test_close_posting_and_closed_cannot_be_edited_fr_r06`) | *closed*, gone from search and recommendations, applications kept | As expected | Pass |
| TC-024 | FR-R-07 | List own postings with applicant counts. (API `test_list_own_postings_with_applicant_counts_fr_r07`; live test) | Only own postings; correct counts | As expected | Pass |
| TC-025 | FR-R-08, NFR-11 | View applicants; change only the applicants' names and emails. (API `test_applicants_ranked_by_match_with_skills_fr_r08`, `test_name_and_email_do_not_change_the_match_score_nfr11`; unit `test_rank_applicants_ignores_behaviour`; UI `staffPages` › Applicants) | Ranked by job-relevant match; name and email do not change scores | As expected | Pass |
| TC-026 | FR-R-09 | Open an applicant's profile and resume, then another recruiter's applicant. (API `test_applicant_detail_and_resume_download`, `test_recruiter_sees_only_own_applicants_br04`; UI `staffPages` › Applicants) | Own applicants only; others → 404 | As expected | Pass |
| TC-027 | FR-R-10, BR-05 | Move an application through every allowed and one disallowed transition. (API `test_recruiter_status_flow_and_history`, `test_invalid_transition_lists_allowed_targets_br05`; unit `test_transition_table_matches_design_9_4`; UI `units` › nextStatuses) | Allowed transitions succeed with history; disallowed → 409 listing the allowed targets | As expected | Pass |

### 4.3 Admin (FR-A)

| ID | Req | Steps | Expected | Actual | Status |
|---|---|---|---|---|---|
| TC-028 | FR-A-01, BR-07 | Register with `role=admin`; check the UI's role options. (API `test_short_password_and_admin_role_are_rejected`; UI `morePages` › Register) | Rejected with 422; only student/recruiter offered | As expected | Pass |
| TC-029 | FR-A-02 | List pending recruiters; approve one, reject one with a reason. (API `test_review_pending_recruiters`) | Status updates; the recruiter sees it | As expected | Pass |
| TC-030 | FR-A-03 | Approve and reject postings. (API `test_approve_and_reject_postings`; UI `staffPages` › AdminPanel) | Approved → open and visible; rejected shows the reason; the UI requires a reason | As expected | Pass |
| TC-031 | FR-A-04 | Search users; deactivate one; use its old token; log in. (API `test_list_search_and_deactivate_users`, `test_deactivated_user_is_rejected_on_next_request_and_at_login`; UI `morePages` › Admin users) | The old token is rejected on the next request; login fails; the admin cannot deactivate themself in the UI | As expected | Pass |
| TC-032 | FR-A-05 | Add a skill with aliases; add/remove an alias; rename; merge; deactivate. (API `test_create_skill_with_aliases_and_conflicts`, `test_aliases_add_and_delete`, `test_rename_reaches_explanations_after_commit`, `test_merge_moves_every_reference_without_duplicates`, `test_deactivated_skill_is_hidden_from_autocomplete`; unit `test_collision_is_rejected`; UI `morePages` › Admin skills, added in Phase 8 with the missing rename control, see §8 D-06) | After a merge every reference points to the survivor with no duplicates; conflicts refused | As expected | Pass |
| TC-033 | FR-A-06 | Build a known dataset and compare analytics with direct counts. (API `test_analytics_match_direct_counts`; live test) | Every figure equals the direct count | As expected, including the conversion rule | Pass |
| TC-034 | FR-A-07 | Unpublish an open posting, then search and recommend. (API `test_unpublish_removes_posting_immediately`) | Gone from both at once | As expected | Pass |

### 4.4 Recommendation engine and data processing (FR-E)

| ID | Req | Steps | Expected | Actual | Status |
|---|---|---|---|---|---|
| TC-035 | FR-E-01 | Check each exclusion rule alone (closed, deadline, degree, branch, year, CGPA, applied, dismissed), boundaries and missing data. (unit `test_eligibility.py`, 16 cases; API `test_missing_profile_field_fails_a_restricting_rule_d16`, `test_deadline_day_itself_is_still_open`) | Each rule excludes on its own; deadline day and CGPA equal to the minimum still pass | As expected | Pass |
| TC-036 | FR-E-02 | Worked examples for each component; bounds. (unit `test_skill_match_worked_example`, `test_skill_match_bounds`, `test_semantic_clips_negatives`, `test_preference_*`, `test_co_liked_items_score_higher`, `test_scores_in_range_and_contributions_sum_to_final`) | Each component in [0, 1] and equal to the hand-computed value | As expected | Pass |
| TC-037 | FR-E-03 | Students with 0–4 and 5 distinct interactions. (unit `test_cold_start_drops_collaborative_and_rescales`, `test_cold_start_counts_distinct_internships`; API `test_cold_start_ends_after_five_distinct_internships`) | Collaborative weight 0 below 5, the rest sum to 1 | As expected | Pass |
| TC-038 | FR-E-04 | Compare the explanation with the computed values. (unit `test_explanation_matches_actual_skill_sets`; API `test_list_has_scores_explanations_and_is_logged_fr_e04_e07`; UI `components` › ScoreBreakdown) | Contributions sum to the score (±0.001); matched/missing equal the set operations | As expected | Pass |
| TC-039 | FR-E-05 | Many high-scoring postings from one company. (unit `test_diversify_caps_company`, `test_diversify_relaxes_cap_when_needed_and_keeps_order`; API `test_at_most_two_per_company_when_others_exist_fr_e05`) | ≤ k per company when others exist; relaxed otherwise | As expected | Pass |
| TC-040 | FR-E-06 | Change the weights file; reload. (unit `test_weights_from_config_change_results`, `test_config_loads_from_yaml`, `test_config_validation`, `test_model_version_reflects_config`) | Results change with no code change; invalid configs refused | As expected | Pass |
| TC-041 | FR-E-07 | Serve a list and read the log. (API `test_list_has_scores_explanations_and_is_logged_fr_e04_e07`) | One log entry with the student, items, ranks, scores, components and model version | As expected | Pass |
| TC-042 | FR-E-08 | View twice within an hour, save, apply, dismiss. (API `test_detail_shows_eligibility_explanation_and_records_one_view_per_hour`, `test_save_is_idempotent_and_recorded_once`, `test_apply_creates_application_history_and_interaction`; UI checks `source=` on each action) | One interaction per action; the second view in the hour not recorded | As expected | Pass |
| TC-043 | FR-E-09 | Extract skills from PDFs; measure precision and recall. (unit `test_extract_*`, `test_extract_text_from_pdf`; eval `python -m evaluation.resume_eval`) | Precision and recall reported on a hand-checked set of resumes | On **synthetic** PDFs: precision 1.000, recall 1.000 (`docs/04_evaluation.md` §6.2). Both are optimistic, because the PDFs were generated from the same dictionary. **No real resumes yet.** | Pass, gap noted |
| TC-044 | FR-E-10 | A student with no skills and no interests; a student with nothing eligible. (API `test_incomplete_profile_returns_reason_not_error_fr_e10`, `test_no_eligible_internships_returns_reason`; unit `test_profile_incomplete`, `test_no_eligible`; UI `studentPages` › Recommendations) | Empty list with a reason, not an error; the UI asks for a profile or points to search | As expected | Pass |

### 4.5 Non-functional (NFR)

| ID | Req | Steps | Expected | Actual | Status |
|---|---|---|---|---|---|
| TC-045 | NFR-01 | `perf_check.py`: 100 timed recommendation requests (20 students in turn, after 5 warm-up requests), 1,000 open internships, MiniLM, CPU only. | p95 < 2.0 s | median 65.8 ms, **p95 143.2 ms**, max 146.2 ms | Pass |
| TC-046 | NFR-02 | Same run: 10 endpoints × 20 requests and 10 logins, single user, sequential, 500 students / 1,000 internships. | p95 < 500 ms | All 210 requests: p95 55.6 ms. Slowest endpoint: `GET /students/me/skill-gap` p95 134.2 ms (it runs the recommender). Login (argon2id) p95 31.9 ms | Pass |
| TC-047 | NFR-03 | Same run: upload a 2-page synthetic text PDF 10 times. | Each < 3 s | median 65.0 ms, max 165.1 ms | Pass |
| TC-048 | NFR-04 | Hash a password; inspect the hash; send passwords through the logs. (unit `test_argon2id_hash_and_verify`; API `test_passwords_and_tokens_never_reach_the_logs`) | `$argon2id$` hash without the plain text; never returned or logged | As expected. Also, the 482-line server log of the performance run contains no "password" or "Bearer" | Pass |
| TC-049 | NFR-05 | Call every protected endpoint with no token; use expired, wrong-key and tampered tokens. (API `test_protected_endpoints_need_a_token`, `test_missing_bad_and_tampered_tokens`; unit `test_expired_wrong_key_and_missing_sub_are_rejected`, `test_token_round_trip_and_claims`) | 401 `UNAUTHENTICATED`; token lifetime 60 min | 51 of 51 protected endpoints → 401; lifetime 3,600 s | Pass |
| TC-050 | NFR-06 | Call every protected endpoint as each role. (API `test_each_role_reaches_only_its_own_endpoints`, `test_every_endpoint_is_in_the_matrix`) | Wrong role → 403; right role never 401/403; another owner's resource → 404 | 153 role checks as specified; the endpoint list is read from the app, so a new unclassified endpoint fails the test. Checked by weakening `/admin/users`: the test failed on (student, GET /admin/users, 200) | Pass |
| TC-051 | NFR-07 | Send invalid bodies and query parameters. (API `test_posting_validation`, `test_profile_rejects_out_of_range_cgpa_and_unknown_degree`, `test_error_bodies_share_one_shape`, `test_n_parameter_and_bounds`) | 422 with field-level details; never partly saved | 422 with field details in every case. The "never partly saved" clause relies on one database transaction per request; no test forces a failure halfway through a write | Pass, gap noted |
| TC-052 | NFR-08 | Upload a .docx, a renamed .exe (`MZ` header), a truncated PDF, a 6 MB file, a PDF without text; check where it is stored. (API `test_rejects_non_pdf_by_extension_mime_and_magic_bytes`, `test_rejects_oversized_file`, `test_rejects_pdf_without_text_layer`, `test_oversized_body_is_refused_from_content_length`; unit `test_corrupt_or_wrong_type_rejected[*]`, `test_clean_filename_drops_paths`, `test_pdf_download_encodes_the_filename`; UI `morePages` › Resume) | Each rejected with a reason; files only in the database | As expected | Pass |
| TC-053 | NFR-09 | Six failed logins for one email (mixed case). (API `test_login_is_throttled_after_five_failures`; unit `test_throttle_sliding_window_is_case_insensitive`) | The 6th attempt → 429 | As expected | Pass |
| TC-054 | NFR-10 | Scan the tracked files and history for secrets (§5.2). | No secrets committed | Only `.env.example` is tracked; no secret-like literals, keys or JWTs; `.env` never committed | Pass |
| TC-055 | NFR-11 | Assert the recommender's input fields; vary only name and email. (unit `test_student_features_whitelist`, `test_profile_text_uses_only_structured_fields`; API `test_name_and_email_do_not_change_the_match_score_nfr11`) | No name, email, gender, religion, caste or photo in the features | As expected | Pass |
| TC-056 | NFR-12 | See TC-017. (API `test_delete_account_removes_everything`) | No rows or files left | As expected | Pass |
| TC-057 | NFR-13 | Delete a resume and check the database. (API `test_download_and_delete_resume`, `test_replacing_a_resume_deletes_the_old_file`) | Stored file (`resume_files`) and record (`resumes`) removed | As expected | Pass |
| TC-058 | NFR-14 | Log requests carrying passwords and tokens; check that resume text is not stored. (API `test_passwords_and_tokens_never_reach_the_logs`, `test_resume_text_is_not_stored_anywhere`; unit `test_redaction_removes_secrets_nfr14[*]`) | No password, token or resume text in the logs | As expected; see also TC-048 for the performance-run log | Pass |
| TC-059 | NFR-15 | Open every page at 360, 768 and 1440 px (§6). | No horizontal scrolling | 29 pages at 3 widths: none scrolls sideways and no control is cut off (87 checks, 24 Dec 2026), after fixing D-11. As a phone (360 px, touch): 30 more checks | Pass |
| TC-060 | NFR-16 | Keyboard-only walk-through; Lighthouse accessibility on the main pages (§6). (UI part: `components` › SkillPicker keyboard, ScoreBreakdown text, Modal; `staffPages` › AdminPanel arrow keys) | Everything reachable by keyboard; visible focus; labels; Lighthouse ≥ 90 | UI part passes. In the browser (24 Dec 2026): the 3 keyboard walk-throughs pass with visible focus, and axe-core finds no serious or critical WCAG A/AA violation on 26 pages in light and dark mode, after fixing D-12. **Lighthouse not run, so no score** | Pass, gap noted |
| TC-061 | NFR-17 | Render each data view while loading, empty and failing. (UI `useApi.test.jsx`, `studentPages` › Recommendations "offers a retry", Saved "Nothing saved yet") | Loading, empty and error states exist | As expected for the views tested; they share `useApi` and the same state components | Pass |
| TC-062 | NFR-18 | UAT: a new student goes from registration to recommendations (§9). | ≤ 5 minutes without help | — | **Not run** (real users needed) |
| TC-063 | NFR-19 | Make the model fail to load. (unit `test_fallback_to_tfidf_when_model_missing`; API `test_model_failure_falls_back_to_tfidf_nfr19`, `test_health_reports_db_and_fallback_model`) | TF-IDF fallback, a warning, results still returned | As expected | Pass |
| TC-064 | NFR-20 | Trigger each error type, including an unhandled exception. (API `test_error_bodies_share_one_shape`, `test_unhandled_error_is_500_without_stack_trace`; UI `client.test.js`) | One envelope `{"error": {code, message, details}}`; no stack trace | As expected | Pass |
| TC-065 | NFR-21 | `pytest --cov=app` (through `run_all.py`). | ≥ 70 % | 98.9 % | Pass |
| TC-066 | NFR-22 | Check every dependency line for an exact pin; run ruff and ESLint (§5.2). | All pinned; no lint errors | All Python lines use `==` and all npm versions are exact; ruff and ESLint pass (5 ruff errors fixed and ruff pinned in Phase 7) | Pass |
| TC-067 | NFR-23 | Fresh clone, `docker compose up`, then networking off. | Starts by following the README; works offline | — | **Not run** (Docker arrives in Phase 8) |
| TC-068 | NFR-24 | Run the generator and the evaluation twice; compare file hashes and metric values (§5.3). | Identical | Data: identical hash both runs. Metrics: 195 of 195 non-timing values identical to the committed Phase 4 results | Pass |
| TC-069 | NFR-25 | `perf_check.py` samples the server's RSS every 100 ms during the run. | < 1.5 GB | 632 MB after start-up, **739 MB peak** | Pass |

### 4.6 Business rules (BR)

| ID | Req | Steps | Expected | Actual | Status |
|---|---|---|---|---|---|
| TC-070 | BR-01 | Apply twice; withdraw and apply again. (API `test_apply_twice_is_409_already_applied_br01`) | 409 `ALREADY_APPLIED` | As expected | Pass |
| TC-071 | BR-02 | Apply when ineligible, closed or past the deadline, and on the deadline day. (API `test_apply_when_ineligible_is_403_with_reasons_br02`, `test_apply_to_closed_or_expired_posting_is_409`, `test_deadline_day_itself_is_still_open`) | Refused with reasons; the deadline day is allowed | As expected | Pass |
| TC-072 | BR-03 | Pending recruiter posts; a student opens pending and rejected postings. (API `test_pending_recruiter_sees_status_but_cannot_post_fr_r02`, `test_pending_or_rejected_postings_are_404_for_students`) | 403 for the recruiter; 404 for the student | As expected | Pass |
| TC-073 | BR-04 | Recruiter B reads recruiter A's applicants and application. (API `test_recruiter_sees_only_own_applicants_br04`, `test_other_recruiters_posting_is_404_nfr06`) | 404 | As expected | Pass |
| TC-074 | BR-05 | Every transition in the design §9.4 table, plus disallowed ones. (unit `test_transition_table_matches_design_9_4`; API `test_invalid_transition_lists_allowed_targets_br05`, `test_close_posting_and_closed_cannot_be_edited_fr_r06`) | Only the listed transitions succeed | As expected | Pass |
| TC-075 | BR-06 | See TC-007. | Extracted skills held until confirmed | As expected | Pass |
| TC-076 | BR-07 | See TC-028. | No admin through the public API | As expected | Pass |
| TC-077 | BR-08 | Store 8.125 and 8.124; send 10.01 and −0.01. (unit `test_two_decimals_rounds_half_up_br08`; API `test_profile_rejects_out_of_range_cgpa_and_unknown_degree`) | Two decimal places, 0.00–10.00 | As expected | Pass |
| TC-078 | BR-09 | Close a posting with applications; update one. (API `test_closed_posting_applications_can_still_be_updated_br09`) | Applications keep their status and can still be updated | As expected | Pass |

**Count:** 73 Pass; 3 Pass with a gap noted (TC-043: synthetic resumes only; TC-051: no partial-write test; TC-060: no Lighthouse score); 2 Not run (TC-062, TC-067).

---

## 5. Security testing

### 5.1 Automated

| Area | What was tried | Result |
|---|---|---|
| Authentication | No token, expired token, token signed with another key, tampered payload, token without `sub`, token of a deactivated user | All rejected with 401 |
| Authorisation | Every protected endpoint × every role (204 calls), read from the OpenAPI schema | Wrong role → 403 every time; another owner's resource → 404 (TC-022, TC-026, TC-073) |
| Brute force | Six failed logins per email, any letter case | 429 from the sixth (NFR-09) |
| Account enumeration | Wrong password vs unknown email | Same status and body |
| Uploads | Wrong extension, wrong MIME type, `MZ` header renamed to .pdf, truncated PDF, empty file, 6 MB file, `Content-Length` over the limit, path in the file name | All refused before parsing; files stored under random names in a folder outside any static path |
| Injection | `%` and `_` in search terms (`test_like_pattern_escapes_wildcards`); all SQL goes through SQLAlchemy with bound parameters | Wildcards escaped; no string-built SQL |
| XSS | Searched `frontend/src` for `dangerouslySetInnerHTML`, `innerHTML` and `eval(` | None found; React escapes all rendered text |
| Information leaks | Unhandled exception; logs with passwords, tokens and `access_token` query strings | 500 with the standard envelope and no stack trace; secrets redacted |
| Privacy | Account deletion; resume text storage | Nothing left after deletion; resume text never stored |

### 5.2 Repository checks (NFR-10, NFR-22)

Run on 8 Dec 2026 at commit `6439dc7`:

```bash
git ls-files | grep -E "(^|/)\.env"            # → .env.example only
git grep -nIE "(password|secret|api[_-]?key|token)\s*[:=]\s*['\"][^'\"]{8,}"   # → only test fixtures/examples
git grep -nIE "BEGIN (RSA|EC|OPENSSH) PRIVATE|AKIA[0-9A-Z]{16}|eyJ[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{20,}"   # → nothing
git log --all --oneline -- .env                # → nothing: .env was never committed
grep -hvE "^\s*(#|-r|$)" ml/requirements*.txt backend/requirements*.txt | grep -v "=="   # → nothing unpinned
```

All npm versions in `frontend/package.json` are exact, and `package-lock.json` is committed.

**Limit:** this is a pattern scan, not a dedicated secret scanner. Running a tool such as gitleaks before release would be stronger; it is not installed.

### 5.3 Reproducibility (NFR-24)

`python -m datagen.generate` and `python -m evaluation.run` were each run twice. The SHA-256 hash of all generated data files was the same both times. All 195 metric values in `results.json` were identical to the committed Phase 4 file; only the timing fields (`generated_at`, latency and run time) differed, as expected.

---

## 6. Browser checks (TC-059, TC-060)

**Run on 24 Dec 2026** in headless Chromium by the QA suites (`qa/`, see `qa/README.md`), on synthetic data. To repeat them: `python qa/run.py --suites layout,a11y`.

| Check | How | Result |
|---|---|---|
| **NFR-15, layout** (`test_layout.py`) | 29 pages (all public, student, recruiter and admin pages, the five admin tabs, and the 404 page) at 360, 768 and 1440 px. Fails if a page scrolls sideways or a visible control lies outside the screen | 87 of 87 pass. The first run found four pages that scrolled at 360 px (D-11, fixed) |
| **NFR-15, phone** (`test_layout.py`) | The same 29 pages at 360 px with touch emulated: field text of at least 16 px (iOS zooms in below that), buttons and fields at least 44 px tall, no table wider than the screen. In landscape, the menu scrolls to "Log out" and the page behind it stays still | 30 of 30 pass, after fixing D-16. Emulated in Chromium; no real phone or Safari was used |
| **NFR-16, keyboard** (`test_a11y.py`) | Without a mouse: a student logs in, opens a recommendation, saves it, applies with a note and logs out; a recruiter moves an applicant to *under review*; an admin rejects a posting with a reason. Focus must stay visible, and dialogs must give it back | 3 of 3 pass |
| **NFR-16, axe-core 4.14.1** (`test_a11y.py`) | WCAG 2.0 and 2.1 A and AA rules on 26 pages, in light and dark mode. Fails on a serious or critical violation | 52 of 52 pass. The first run found the violations in D-12 (fixed) |
| **NFR-16, Lighthouse ≥ 90** | Lighthouse (Accessibility only) on the landing page, recommendations, internship detail, applicants and the admin panel | **Not run.** axe-core stands in for it, but it gives no score, so the ≥ 90 target is not confirmed |

Automated rules find only some accessibility problems, and these checks did not use a screen reader.

---

## 7. Coverage report

Line coverage from the 8 Dec 2026 run (`python tests/run_all.py`; details on the test dashboard).

| Package | Statements | Missed | Line coverage |
|---|---|---|---|
| `backend/app/core` | 242 | 6 | 97.5 % |
| `backend/app/db` | 53 | 0 | 100 % |
| `backend/app/models` | 295 | 0 | 100 % |
| `backend/app/routers` | 246 | 3 | 98.8 % |
| `backend/app/schemas` | 412 | 1 | 99.8 % |
| `backend/app/services` | 1,085 | 15 | 98.6 % |
| `backend/app/storage` | 21 | 0 | 100 % |
| **Backend total** | **2,354** | **25** | **98.9 %** (target ≥ 70 %) |
| `ml/recsys` (the engine) | 724 | 62 | 91.4 % |
| `ml/datagen` | 419 | 10 | 97.6 % |
| `ml/evaluation` | 570 | 468 | 17.9 % |
| **Recommender total** | **1,713** | **540** | **68.5 %** |
| **Frontend total** (`src/`, tests and `main.jsx` excluded) | **902 lines** | **306** | **66.1 %** (statements 64.0 %, branches 65.1 %, functions 58.8 %) |

Notes:

- **`ml/evaluation` is low by design.** Its command-line runners (`run.py`, `figures.py`, `resume_eval.py`, `labelling.py`) are checked by running them and comparing outputs (TC-068), not by unit tests. The metric functions they use are unit-tested against hand-computed values (`test_metrics_split.py`).
- **Frontend files with little or no coverage:** the route table (`App.jsx`), `Layout`, the student dashboard and `Profile` page shells, `PreferencesSection`, `CompanyProfile`/`CompanyProfileForm`, the `PostingForm` loader, `SkillsTab`/`SkillAdminRow`, `AnalyticsTab` and `ApplicantDetailModal`. The live smoke test exercises the route table, layout, dashboard and analytics against the real API, but it is not counted in coverage, because it runs separately. The behaviour behind these screens is covered by the backend tests. Adding page tests for them is listed in §10.
- The backend's 25 missed lines are mostly defensive branches (clock fallback, health check when the database is down, race-condition guards).

---

## 8. Defects

Defects found by testing, from Phase 6 onwards. Each has a regression test.

| ID | Found by | Defect | Severity | Fix | Regression test |
|---|---|---|---|---|---|
| D-01 | Component test (Phase 6) | The skill picker re-fetched every 200 ms forever: its effect depended on arrays recreated on every render | High (request flood) | The effect depends on `query` only; filtering moved to render | `components` › SkillPicker "does not keep re-fetching" |
| D-02 | Component test (Phase 6) | Typing in the delete-account dialog lost focus after each key: an inline `onClose` restarted the dialog's focus effect | Medium | The latest `onClose` is kept in a ref; the effect runs once | `studentPages` › Delete account |
| D-03 | Component test (Phase 6) | The admin tab's accessible name read "Postings1 pending" | Low (accessibility) | Explicit `aria-label`; the badge is `aria-hidden` | `staffPages` › AdminPanel |
| D-04 | Lint run (Phase 7) | 5 ruff errors in `ml/` (ambiguous name, unused imports, multiple imports per line); ruff was not pinned | Low | Fixed; `ruff==0.12.0` pinned in both dev requirement files | `ruff check` in the exit criteria |
| D-05 | Performance run (Phase 7) | The first perf run hung: the script piped the server's log but never read it, so the server blocked once the pipe filled | Test-tool defect (not in the product) | The log goes to `reports/perf/server.log` | Re-run passed |
| D-06 | Writing the user manual (Phase 8) | FR-A-05 requires renaming a skill; the API supported it and was tested, but the admin Skills tab had no rename control | Medium (a Must requirement not reachable in the UI) | **Rename** button with an inline form on each skill | `morePages` › Admin skills (2 tests) |
| D-07 | QA dashboard, browser test (24 Dec 2026) | After a login, visitors landed on their dashboard instead of the page they had opened: `PublicOnly` redirected before `Login` could | Medium | `PublicOnly` uses the address that `ProtectedRoute` stored | `qa/tests/test_e2e_public.py` `test_protected_page_returns_after_login` |
| D-08 | QA dashboard, browser test | A wrong password in "Delete my account" logged the student out: every 401 except the login's was read as an expired session | Medium | `INVALID_CREDENTIALS` no longer ends the session | `test_e2e_student.py` `test_wrong_password_keeps_the_account_and_the_session` |
| D-09 | QA dashboard, keyboard test | A changed applicant status could go back to "Applied" on the screen when an older list request finished later (the saved status was right) | Medium | `useApi`: `setData` during a load runs that load again | `test_a11y.py` `test_status_change_survives_a_slow_refresh`; `useApi.test.jsx` |
| D-10 | QA dashboard, code reading | Handling the only item on the last page left a blank list (admin Postings and Recruiters, student Saved) | Medium | Go to the previous page | `test_e2e_staff.py`, `test_e2e_student.py` `..._does_not_leave_a_blank_list` |
| D-11 | QA dashboard, layout test (TC-059) | Four pages with tables scrolled sideways at 360 px: hidden `sr-only` text escaped the table's scroller | Medium | The scroller is `relative` | `test_layout.py` `test_page_fits` |
| D-12 | QA dashboard, axe (TC-060) | Resume file input without a label; invalid `<dl>` on Analytics; admin tab names that differed from their visible text | Medium (accessibility) | Label added; one `div` per group; badge text is part of the name | `test_a11y.py` `test_axe` |
| D-13 | QA dashboard, security and rules tests | Numbers too large for their column, or text with a NUL character, gave 500 | Low (nothing saved or leaked) | The database's `DataError` is answered with 422 `VALIDATION_ERROR` and logged | `test_platform.py` `test_values_the_database_cannot_hold_are_422`; `qa/tests/test_security.py` |
| D-14 | QA dashboard, sign-in tests | A session opened in the same second as a password reset stayed valid, because token times were whole seconds | Low | The token's `iat` keeps its fraction | `test_password_reset.py` `test_a_reset_in_the_same_second_as_the_login_still_ends_the_session` |
| D-15 | QA dashboard, sign-in tests | The 404 page had no `<h1>` | Low (accessibility) | `EmptyState` takes a `heading`; the 404 page uses `h1` | `test_e2e_public.py` 404 test (checks the heading level) |
| D-16 | Phone review of every page (TC-059) | On phones, table actions (Withdraw, Edit, Close, Deactivate) were off-screen, the search filters filled the first screen, fields made iOS zoom in, and many buttons were under 44 px | Medium | `table-stack`, a Filters button, and touch sizes in `index.css` (design §10.2) | `test_layout.py` `test_page_suits_a_phone`, `test_phone_menu_reaches_log_out_and_locks_the_page` |

No defects were found in the backend or the recommender in Phase 7. The new access matrix and the new frontend tests all passed on their first run. To check that the access matrix can fail, one endpoint was deliberately weakened and then restored; the matrix caught it (TC-050).

---

## 9. User acceptance testing (UAT)

UAT needs **real users** and has not been run. Results must not be filled in until real sessions take place.

### 9.1 Plan

- **Participants:** 5–8 students (any branch, 2nd–4th year) and, if possible, 1–2 people who hire interns. Nobody who worked on the project.
- **Setup:** the app running locally or with Docker (Phase 8), seeded with the synthetic demo postings. Each participant registers a **new** account. Tell participants the postings are synthetic.
- **Consent:** explain what is recorded (task times, answers, comments; no resume is kept unless they agree), and that they can stop at any time. Use your own anonymised IDs (P1, P2, …). Do not record names in the results.
- **Observer rules:** do not help unless the participant is stuck for 2 minutes; record that as "assisted".
- **NFR-18:** time task S1 to S4 from opening the register page until recommendations appear. Pass if at least 80 % of participants finish in ≤ 5 minutes without help (the threshold is a project choice, not from the SRS).

### 9.2 UAT feedback form

> **Internship Recommendation System — tester feedback**
>
> Participant ID: ______  Date: ______  Role: ☐ Student ☐ Recruiter  Year/branch (students): ______
>
> **Part A — Tasks** (the observer fills in times; the participant ticks how it went)
>
> | # | Task | Time (mm:ss) | ☐ Done alone ☐ Done with help ☐ Not done | Comments |
> |---|---|---|---|---|
> | S1 | Create a student account | | | |
> | S2 | Add your education and at least 3 skills (or upload a resume and confirm the skills) | | | |
> | S3 | Set your preferences (city, work mode, stipend) | | | |
> | S4 | Open your recommendations and pick one you would apply to | | | |
> | S5 | Explain in your own words why it was recommended | | | |
> | S6 | Find what skills you are missing for it | | | |
> | S7 | Search for remote internships with a stipend of at least ₹10,000 | | | |
> | S8 | Save one internship and apply to another | | | |
> | S9 | Check the status of your application, then withdraw it | | | |
> | R1 | *(recruiter)* Create a posting with required skills | | | |
> | R2 | *(recruiter)* Review the applicants of a posting and shortlist one | | | |
>
> **Part B — Usability** (System Usability Scale [1]; 1 = strongly disagree, 5 = strongly agree)
>
> | # | Statement | 1 | 2 | 3 | 4 | 5 |
> |---|---|---|---|---|---|---|
> | 1 | I think that I would like to use this system frequently. | | | | | |
> | 2 | I found the system unnecessarily complex. | | | | | |
> | 3 | I thought the system was easy to use. | | | | | |
> | 4 | I think that I would need the support of a technical person to be able to use this system. | | | | | |
> | 5 | I found the various functions in this system were well integrated. | | | | | |
> | 6 | I thought there was too much inconsistency in this system. | | | | | |
> | 7 | I would imagine that most people would learn to use this system very quickly. | | | | | |
> | 8 | I found the system very cumbersome to use. | | | | | |
> | 9 | I felt very confident using the system. | | | | | |
> | 10 | I needed to learn a lot of things before I could get going with this system. | | | | | |
>
> **Part C — Recommendations**
>
> 1. Of your top 10 recommendations, how many would you consider applying to? ____ / 10
> 2. Were the reasons shown for each recommendation clear? ☐ Yes ☐ Partly ☐ No — what was unclear? ______
> 3. Was the skill-gap list useful? ☐ Yes ☐ Somewhat ☐ No — why? ______
> 4. Did any recommendation seem unfair or out of place? ☐ No ☐ Yes — which and why? ______
>
> **Part D — Open questions**
>
> 1. What did you like most? ______
> 2. What was most confusing or annoying? ______
> 3. What one change would make you use this instead of the portals you use now? ______

**SUS scoring:** for odd items, score = answer − 1; for even items, score = 5 − answer. Sum the ten scores and multiply by 2.5 to get 0–100 [1]. A commonly quoted average is about 68 [2].

### 9.3 Results (to be filled in after real sessions)

| Participant | S1–S4 time | NFR-18 met | Tasks done alone | SUS | Relevant in top 10 | Main comment |
|---|---|---|---|---|---|---|
| *(none yet)* | | | | | | |

---

## 10. Open items

| Item | Needs | Blocks |
|---|---|---|
| Lighthouse accessibility score on five pages (TC-060, §6) | A Lighthouse run in Chrome | NFR-16 sign-off |
| UAT with real users (TC-062, §9) | 5–8 real participants | NFR-18; the report's UAT section |
| Real resumes, hand-labelled, for the parser (TC-043) | Volunteers' anonymised resumes | FR-E-09's real-data figures |
| Human relevance labels (`data/labelling/`) | Human labellers | Evaluation on real judgements (`docs/04_evaluation.md` §7) |
| Fresh-clone Docker test (TC-067) | Docker (Phase 8) | NFR-23 |
| Frontend page tests for the shells and forms listed in §7 | Developer time | Frontend coverage above 66 % (no SRS target) |
| Run a dedicated secret scanner (e.g. gitleaks) | Installing the tool | Stronger NFR-10 evidence |

---

## References

[1] J. Brooke, "SUS: A 'quick and dirty' usability scale," in *Usability Evaluation in Industry*, P. W. Jordan, B. Thomas, B. A. Weerdmeester and I. L. McClelland, Eds. London, U.K.: Taylor & Francis, 1996, pp. 189–194. [VERIFY]

[2] J. Sauro, *A Practical Guide to the System Usability Scale: Background, Benchmarks & Best Practices*. Denver, CO, USA: Measuring Usability LLC, 2011. [VERIFY]
