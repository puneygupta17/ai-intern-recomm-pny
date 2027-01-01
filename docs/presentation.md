# Presentation, demo and viva preparation

**AI-Based Internship Recommendation System** (website: intern&INTERN)

| Part | Contents | Time |
|---|---|---|
| [1. Slides](#1-slide-outline) | 14 slides with content and speaker notes | about 12 minutes |
| [2. Demo](#2-five-minute-demo) | Preparation, script and backup plan | 5 minutes |
| [3. Viva](#3-thirty-viva-questions) | 30 questions with short answers | — |

> **Say this early and plainly:** the model results come from **synthetic data**. They compare methods with each other and do not predict quality for real students. The survey, interviews, user test and human ratings are **pending**.

Numbers come from [`04_evaluation.md`](04_evaluation.md), [`05_testing.md`](05_testing.md) and [`project_report.md`](project_report.md). If a result changes there, change it here too.

---

## 1. Slide outline

### Slide 1. Title
- AI-Based Internship Recommendation System
- "Internships you can actually apply for, with the reasons shown"
- Name, date, website address

**Say:** This is a web application that recommends internships to students in India and explains every recommendation.

### Slide 2. The problem
- Many listings to read
- Students find out late that they are not eligible
- Rejections rarely say which skills were missing

**Say:** These problems come from domain analysis. A 20-question survey is ready to test them, but it has not been run yet.

### Slide 3. Objectives and scope
- Filter by eligibility first, then rank
- Explain each score and show the skill gap
- Keep ranking fair and data private
- Three roles: student, recruiter, admin
- India only; no payments, messaging or mobile app

**Say:** The aim was a complete, explainable system, not only a model in a notebook.

### Slide 4. Related work and the gap
- Content-based, collaborative and hybrid recommenders
- Cold start: little to say about people without history
- Focus: eligibility before ranking, explanations taken from the real score, reproducible evaluation

**Say:** The methods are established. The contribution is combining them with a hard eligibility filter and an honest explanation.

### Slide 5. How the system is used
- Figure: main flow (report, Figure 1)
- Recruiter posts, admin approves, student applies, recruiter reviews
- Imported postings: the student applies on the company's own site

### Slide 6. Architecture
- Figure: architecture (report, Figure 2)
- React, FastAPI, PostgreSQL (29 tables, 60 endpoints)
- The recommender is a separate package with no database or web code

**Say:** The offline evaluation calls the same recommender code as the website, so I measure what actually runs.

### Slide 7. How a recommendation is made
- Figure: recommendation steps (report, Figure 3)
- Filter → four scores → weighted sum → at most 2 per company → reasons

| Signal | Weight | Question it answers |
|---|---|---|
| Similar students | 0.40 | What did students with similar activity choose? |
| Profile similarity | 0.32 | Does the text describe the same kind of work? |
| Preferences | 0.20 | Do city, work mode, pay and duration fit? |
| Skill match | 0.08 | How many listed skills does the student have? |

**Say:** Under five interactions, the "similar students" signal is dropped and the other weights are rescaled.

### Slide 8. Explanation and fairness
- Figure: [`ui_recommendations.png`](figures/ui_recommendations.png)
- The four contributions add up to the score
- Gender, religion, caste, name and photo are never used in ranking
- Recruiters' ranking leaves out browsing behaviour

**Say:** The explanation is the calculation itself, not a story written afterwards.

### Slide 9. Live demo
- Title only. Switch to the browser (Part 2).

### Slide 10. How it was evaluated
- 500 students, 1,000 internships and 16,583 interactions, **all synthetic**
- Behaviour comes from a hidden formula the recommender never sees
- Split by time: 42 days training, 6 validation, 12 test
- Compared with random, popularity and single-method baselines

### Slide 11. Results (synthetic data)
- Figure: [`fig_models_ndcg.png`](figures/fig_models_ndcg.png)

| Model | NDCG@10 |
|---|---|
| Random | 0.006 |
| TF-IDF | 0.103 |
| **Hybrid (production)** | **0.150** |
| Collaborative only | 0.162 |
| *Oracle (upper reference)* | *0.286* |

- Clearly better than TF-IDF: +0.046, 95 % interval 0.014 to 0.081
- **Tied** with collaborative filtering: −0.012, interval −0.047 to 0.024
- **Weak for new students:** 0.043 against 0.078 for TF-IDF (n = 21)

**Say:** I am not claiming that the hybrid is the most accurate model. It ties with collaborative filtering, covers more of the catalogue, and can explain itself through skills and preferences.

### Slide 12. Testing and performance
- 1,023 automated tests: 1,020 pass, 3 skipped, 0 fail (24 December 2026)
- 78 test cases: 73 pass, 3 pass with a gap, 2 not run
- Recommendations over 1,000 internships: 143 ms at the 95th percentile (target 2 s; laptop, one user, measured 8 December 2026 before the current weights)
- Browser and security tests led to 9 of the 16 recorded defects

**Say:** Backend coverage was already 98.9 %, and browser tests still found real bugs. Coverage does not show that the parts work together.

### Slide 13. Limitations and next steps
- No real users yet: survey, interviews, user test, human ratings and real resumes are pending
- The hosted site uses TF-IDF instead of the MiniLM model, because it has 512 MB of memory. That version was not evaluated
- The Docker setup is written but has never been run
- Next: evaluate with real people, then improve results for new students

### Slide 14. Conclusion
- A working, explained and tested system for three roles
- The hybrid beats the content baselines and ties with collaborative filtering
- Lesson: real postings and real browsers exposed problems that synthetic data and unit tests had hidden
- Thank you, questions, website address

---

## 2. Five-minute demo

The demo runs on a laptop with **synthetic** data and needs no internet. These steps were rehearsed in an automated browser on 24 December 2026 and gave the values shown below. The spoken timing was not measured, so practise it aloud.

### 2.1 Prepare (about 5 minutes before)

You need PostgreSQL running and the Python environment active. Run everything from the repository root.

1. Reset and start the demo site. This deletes and rebuilds only the throwaway database `intern_rec_qa`.

   ```bash
   python qa/env.py prepare && python qa/env.py start
   ```

2. Create the synthetic resume.

   ```bash
   python - <<'PY'
   from fpdf import FPDF
   pdf = FPDF(); pdf.add_page(); pdf.set_font("Helvetica", size=12)
   pdf.multi_cell(0, 8, "Synthetic Student\nSkills: Python, Hugging Face\nSwift learner. Grade C in drawing.")
   pdf.output("reports/qa/demo-resume.pdf")
   PY
   ```

3. Show the password shared by all demo accounts. It changes with every reset.

   ```bash
   python -c "import json; print(json.load(open('reports/qa/env.json'))['password'])"
   ```

4. Open http://127.0.0.1:8012 in two windows and sign in **before** the audience arrives.

   | Window | Account | Leave it on |
   |---|---|---|
   | A, normal | `student021@demo.example` | Dashboard |
   | B, private | `recruiter33@demo.example` | My postings |

5. Zoom the browser to about 125 % and close other tabs.

**Check the date.** The posting in this demo accepts applications until **22 February 2027**, and all the synthetic postings close by 16 March 2027. After 22 February, choose another student and rehearse again. Until 14 January 2027, some synthetic applications show a future date.

### 2.2 Script

| Time | Do | Say |
|---|---|---|
| **0:00** | Window A, Dashboard | "This is a student's account. All people, companies and postings here are synthetic. The student wants an internship they can really get, and a reason for each suggestion." |
| **0:25** | Open **Recommendations** and point at the first card, *AI Engineering Intern* | "Postings this student is not eligible for are already gone. The best match is 42 percent. The card says why: the pay fits, it resembles an internship they applied to, and they have two of three required skills. Hugging Face is missing." |
| **1:05** | Open the posting and scroll to **Score breakdown** | "The score is a sum. Each signal has a value and a weight: 0.06 from skills, 0.12 from profile similarity, 0.16 from preferences and 0.08 from similar students. Together, 0.42. Nothing is hidden." |
| **1:45** | **Profile** → **Upload resume** → `reports/qa/demo-resume.pdf` | "Now I upload a resume. It finds Python and Hugging Face. The file also says 'swift learner' and 'grade C'. The system did not mistake them for the languages Swift and C. Nothing is saved until the student confirms." |
| **2:25** | Click **Add … skill(s)**, then **Recommendations** | "The gap is closed. The score goes from 42 to 45 percent. It is a small change, because skill match has a small weight." |
| **2:50** | Open the posting and click **Apply** | "The student applies. A second application to the same posting is not possible." |
| **3:10** | Window B: reload, then **Applicants** for *AI Engineering Intern* | "This is the recruiter. Our student is first of four, with 63 percent. This score differs from the student's, because it leaves out browsing behaviour. What someone clicked says nothing about how suitable they are." |
| **3:50** | **Move to…** → **Under review** | "Only the allowed next steps are offered, and the server checks them as well." |
| **4:05** | Window A: **Applications** | "The student sees the new status." |
| **4:25** | Show the results chart (slide 11) | "On synthetic data the hybrid clearly beats TF-IDF and ties with collaborative filtering. It is weak for new students. The next step is testing with real people." |
| **4:50** | Stop | "Thank you. I am happy to take questions." |

This demo site uses the TF-IDF fallback instead of MiniLM. Mention it if someone asks about the language model.

### 2.3 If something goes wrong

| Problem | Do this |
|---|---|
| The site does not open | `python qa/env.py start`; check that PostgreSQL is running |
| Different scores or order | Someone used the accounts. Run step 1 again (seconds, not minutes), read the new password and sign in again |
| Signed out | Sessions last 60 minutes. Sign in again |
| Resume upload fails | Skip to **Apply**; the rest does not depend on it |
| Nothing works | Show [`ui_recommendations.png`](figures/ui_recommendations.png) and [`ui_applicants.png`](figures/ui_applicants.png), and explain from those |

The public website is not a good replacement: it shows real imported postings, where students apply on the company's own site, and it can be slow to wake up.

---

## 3. Thirty viva questions

### Problem and approach

**1. What does your project add to existing internship sites?**
It checks eligibility before ranking, builds the explanation from the actual score, and shows the skill gap. My comparison with existing sites is still a draft to verify, and I do not claim to outperform them.

**2. Why a rule-based eligibility filter instead of letting the model learn it?**
Eligibility is a yes-or-no rule. A model could still rank an impossible posting highly. A filter guarantees that this cannot happen, and it can state the exact reason.

**3. What happens if a student leaves a required field empty, such as CGPA?**
If the posting restricts that field, the student counts as not eligible and is asked to complete the profile. Search still shows the posting with the reason. Guessing would break the guarantee.

**4. Which process did you follow, and why?**
Iterative and incremental, in nine phases. Requirements and design came first, because the data model and scoring had to be settled early. The recommender was built and evaluated before the website.

### Recommendation algorithm

**5. Explain the final score.**
It is a weighted sum of four values between 0 and 1: 0.32 semantic, 0.08 skill, 0.20 preference and 0.40 collaborative. The student sees each weight × value, and these add up to the score.

**6. How is skill match calculated?**
Required skills count double and preferred skills count once: matched points divided by possible points. With 2 of 3 required and 1 of 1 preferred, it is (2·2 + 1) / (2·3 + 1) = 5/7 = 0.71. Postings that list fewer than three skills are scaled down, because one match is weak evidence.

**7. How does semantic similarity work?**
MiniLM turns the profile and the posting into vectors, and I take their cosine similarity. Texts with related meaning get close vectors even when the words differ. Negative values become 0.

**8. How does the collaborative part work?**
Two internships are similar if the same students interacted with both. Views count 1, saves 3 and applications 5. A candidate's score is the weighted average similarity to what the student already used. At least two different students must share a pair, so your own clicks cannot create "similar students".

**9. Why item-based and not user-based or matrix factorisation?**
It is easy to explain ("similar to an internship you applied to") and works on a small dataset without training a latent model. I did not test matrix factorisation, so I cannot say that it would be worse.

**10. How do you handle cold start?**
Below five distinct internships, the collaborative weight is dropped and the rest are rescaled to 0.53, 0.13 and 0.33. This works technically, but quality is weak: 0.043 against 0.078 for plain TF-IDF. It is the main weakness I found.

**11. Why are the production weights not the tuned ones?**
Tuning chose 0.0 semantic, 0.2 skill, 0.1 preference and 0.7 collaborative. I fixed preference at 0.20, because students expect their stated choices to matter. The other three keep the ratio of an earlier tuning run. The measured difference is −0.003, and its interval includes zero.

**12. If tuning gives semantic similarity a weight of 0, why keep it?**
Tuning reflects synthetic behaviour, which favours collaborative signals. Semantic similarity needs no history, so new students and new postings depend on it. Real data could justify changing it.

**13. Why at most two postings per company?**
Without the limit, one company could fill the list. It cost about 0.009 NDCG@10 in the ablation. I accepted that for variety.

### Evaluation

**14. Why synthetic data?**
I had no public dataset of internship interactions and no users yet. Synthetic data lets me compare methods under controlled conditions. It cannot show real-world quality.

**15. Is it circular to test your model on data you generated?**
That is the main risk. Behaviour comes from a separate hidden formula with noise, hidden skill levels and personal taste that the recommender never sees. The generator was fixed before any model was evaluated. Some bias remains: taste and company prestige can only be learned from behaviour, which favours collaborative filtering.

**16. What is NDCG@10, and why use it?**
It scores the top ten, giving more credit when the most relevant items are near the top. 1.0 is a perfect order. It suits a ranked list and handles graded relevance: an application counts more than a save.

**17. Your NDCG is only 0.150. Is that bad?**
Each test student has about 2 relevant items among about 553. Random gets 0.006. Even an oracle that knows the hidden formula gets 0.286, because behaviour is noisy. The comparison matters more than the absolute value.

**18. Is the hybrid better than collaborative filtering?**
No. They are statistically tied: the difference is −0.012, with an interval from −0.047 to 0.024. The hybrid covers more of the catalogue (0.519 against 0.449) and can explain itself through skills and preferences.

**19. How did you avoid data leakage?**
The split is by date for all students. Models train only on events before the cut-off, and weights were tuned on validation only. One caveat: I chose the version 3 rules after seeing earlier test results, so the test set is no longer fully independent of them.

**20. Resume extraction has 100 % precision and recall. Is that credible?**
Only for this test. The 60 resumes were generated from the same dictionary that the matcher uses, and I wrote the context rules knowing the trap sentences. I expect lower results on real resumes, which are still to be tested.

### Architecture and database

**21. Why is the recommender a package and not a microservice?**
One process is simpler to run and avoids network calls. The package has no database or web code, so it is tested alone and the evaluation uses the same code. It could become a service later.

**22. Why PostgreSQL, and is the schema normalised?**
The data is relational: students, skills, postings and applications. The 29 tables are in third normal form. For example, a posting's company is found through its recruiter and is not stored twice.

**23. How do postings expire without a scheduled job?**
Every query for open postings also checks that the deadline has not passed. There is no job that could fail or run late.

**24. What happens if the language model cannot load?**
The system falls back to TF-IDF and the health endpoint reports it. The free hosted site always uses this fallback, because MiniLM does not fit in 512 MB.

**25. Will it scale?**
It meets its target with 1,000 internships on a laptop. I did not test many simultaneous users. The likely first limits are the similarity matrix, which grows with the square of the number of postings, and the model state that each server process keeps in memory.

### Security, privacy and fairness

**26. How are passwords and sessions protected?**
Passwords are hashed with argon2id, which is slow and memory-hard. Sessions are signed tokens valid for 60 minutes, and a password reset ends earlier ones. Five failed logins within 15 minutes block further attempts for that email.

**27. Where does the website keep the login token, and why?**
In an HttpOnly cookie, so a script injected into the page cannot read it. The first version used `localStorage`, which scripts can read. Browsers send cookies by themselves, so the server also requires a custom header that other websites cannot add, and the cookie is `SameSite=Strict`. Together these prevent cross-site request forgery.

**28. Why return 404 instead of 403 for another person's data?**
A 403 would confirm that the item exists. A wrong role gets 403; another owner's resource gets 404.

**29. Is your system fair?**
It is fair by design in one sense: gender, religion, caste, name and photo cannot reach the recommender, and a test fails if a field is added to its input. That does not remove all bias. Degree or city can act as substitutes, and I have not measured this.

### Testing and reflection

**30. What would you do differently?**
Three things. Add browser tests earlier, because they found defects that hundreds of smaller tests missed. Try real postings earlier, because they exposed four ranking problems that synthetic data had hidden. Speak to real students before tuning anything.

---

## 4. Last check before presenting

- [ ] Demo reset and rehearsed the same day, aloud and with a timer
- [ ] Both windows signed in; password noted
- [ ] Figures and backup screenshots open
- [ ] Numbers on the slides match the report
- [ ] Any pending item completed since then (survey, user test, Docker, Lighthouse) is updated here
