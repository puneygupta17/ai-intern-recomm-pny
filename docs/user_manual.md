# User Manual

**AI-Based Internship Recommendation System · version 1.0**

This manual explains how to use the application (the website is called **intern&INTERN**) as a **student**, a **recruiter** or an **admin**. Installation is covered in the [README](../README.md).

> If you are trying the demo, every person, company and posting in it is **synthetic** (made up by a generator). Demo accounts end in `@demo.example`.

---

**India only.** The site lists internships located in India, or remote internships that are open to applicants in India.

## 1. Getting started

### 1.1 Opening the app

- With Docker: **http://localhost:8080**
- In development: **http://localhost:5173**

**Dark mode:** use the sun/moon button in the top bar, or **Dark mode** / **Light mode** at the bottom of the menu once you are logged in. The app follows your device setting until you choose, then remembers your choice in that browser.

### 1.2 Creating an account

1. Click **Create an account**.
2. Under **I am a**, choose **Student** or **Recruiter**. Admin accounts cannot be created here; the system administrator creates them.
3. Enter your full name, email and a password of at least **8 characters**. The **Create account** button stays disabled until the form is complete.
4. Recruiters also enter the **company name**; website, description and job title are optional.

Students go straight to their dashboard. Recruiters must wait for an admin to approve them (§3.1).

### 1.3 Logging in and out

Use **Log in** with your email and password. If the details are wrong, the message is the same whether the email or the password was wrong; this is deliberate, for security. After **5 failed attempts** for one email from your network, logging in to that account is blocked there for 15 minutes. There are also wider limits on failed logins, registrations and reset requests, to stop automated misuse.

Your session lasts **60 minutes**, after which you are asked to log in again. **Log out** is in the top bar.

### 1.4 Forgot your password

1. On the log-in page, click **Forgot password?**.
2. Enter your email and click **Send reset link**. The answer is the same whether or not the email has an account.
3. Open the link in the email (look in spam too). It works **once** and expires after **30 minutes**; asking again cancels earlier links.
4. Enter the new password twice (at least 8 characters) and click **Change password**. You are logged out everywhere else, and a login block on your email is lifted.

At most 3 links an hour are sent for one account. If no email arrives, ask the administrator: on a development copy without a mail server the message is saved as a file on the server instead.

---

## 2. Students

The menu shows **Dashboard**, **Recommendations**, **Search**, **Saved**, **Applications** and **Profile**.

### 2.1 Complete your profile first

Recommendations need at least some **skills** or **interests**. The **Profile completeness** card on the dashboard tells you what to add next.

On **Profile** (*My profile*):

| Section | What to enter | Notes |
|---|---|---|
| **Education** | Institution, degree, branch, year of study, graduation year, CGPA | CGPA must be between 0 and 10 (two decimals). Degree and branch come from fixed lists. Postings can require a degree, branch, year or minimum CGPA, so missing values can make you ineligible. |
| **Skills** | Type in **Add a skill** and pick from the list | Only skills in the dictionary can be added. Common spellings work: typing "reactjs" finds **React**. You can set a level (beginner, intermediate, advanced). Remove a skill with its **×** button. |
| **Interests and preferences** | Interest areas, preferred cities, **Work mode** (onsite, remote, hybrid or **No preference**), **Minimum stipend (₹/month)**, **Preferred duration**, **Available from** | Shown in each recommendation's reasons. |
| **Resume** | **Upload resume** (PDF) | See §2.2. |
| **Danger zone** | **Delete my account** | See §2.8. |

### 2.2 Uploading a resume

1. In **Resume**, click **Upload resume** and choose a **PDF of at most 5 MB** that contains selectable text. A scanned image has no text and is refused, with a message saying so.
2. The app lists the skills it found. Skills already on your profile are marked "(already on profile)".
3. **Nothing is added yet.** Untick any skill that is wrong, then click **Add N skills**. Click **Cancel** to add nothing.

The resume file is kept so that recruiters you apply to can download it. Its text is used only to find skills and is not stored. **Replace resume** uploads a new one; **Delete resume** removes the file, but the skills you confirmed stay on your profile.

### 2.3 Recommendations

**Recommendations** (*Recommended for you*) lists up to 10 internships that you are eligible for, best match first. Each card shows:

- the **match score** (0–100 %);
- **matched skills** (you have them) and **missing skills** (the posting wants them);
- the preferences that match;
- a link to the details, where the **Score breakdown** shows each part of the score.

How the score is built (also shown on the page under **How matching works**):

| Part | Meaning |
|---|---|
| Semantic | How similar your profile text is to the posting, measured with a language model |
| Skill | Overlap between your skills and the posting's; required skills count double |
| Preference | City, work mode, stipend and duration against your preferences |
| Collaborative | What students with similar activity saved and applied to |

Each part's weight is set in a configuration file. In this version the weights are: semantic **0.32**, skill **0.08**, preference **0.20** and collaborative **0.40**. If you have viewed, saved, applied to or dismissed fewer than 5 internships, the collaborative part is left out, the other weights are scaled up to add to 1, and the page says so. No company appears more than twice in your top 10, unless there are not enough other postings.

Actions on each card:

- **Save** keeps the posting in **Saved**; click **Saved** to remove it.
- **Skills and reasons** opens the rest of the card. The best match, at the top, is open from the start.
- **Not interested** removes the posting from your recommendations. It still appears in search.

If you see "complete your profile", add skills or interests. If nothing is eligible, the page points you to **Search**.

**Your skill gap** (*Skills to learn next*) on the dashboard lists the missing skills that come up most often across your top recommendations.

### 2.4 Searching

**Search** (*Search internships*) shows every open, approved posting in India whose deadline has not passed. Filters: keyword, category, city, work mode, minimum stipend, maximum duration, skill, and **eligible only**. Sort by **Newest**, **Deadline soonest** or **Highest stipend**. The filters are kept in the page address, so you can bookmark or share a search.

Postings you are **not eligible** for are still shown, with a "Not eligible" label and the reasons, so you can see what you would need.

### 2.5 Internship details and applying

The details page shows the posting (**About the role**), your eligibility, the skill gap (missing **required** and **preferred** skills), and the score breakdown.

**Save** and **Apply** stay at the bottom of the window. To apply, click **Apply**, write an optional cover note (up to 1,000 characters) and click **Send application**. On a phone this opens as a sheet; drag its top edge down to close it. **Apply** is not available when:

- you are not eligible (the reasons are shown);
- the posting is closed or its deadline has passed;
- you have already applied. You can apply to a posting **once**, even after withdrawing.

### 2.6 Applications

**Applications** (*My applications*) lists each application with the date and current status. Open one to see its status history.

| Status | Meaning |
|---|---|
| Applied | Sent, not yet looked at |
| Under review | The recruiter is reviewing it |
| Shortlisted | You are on the shortlist |
| Selected / Rejected | Final decision |
| Withdrawn | You withdrew it |

You can **Withdraw** only while the status is *applied* or *under review*. You are asked to confirm.

### 2.7 Saved

**Saved** (*Saved internships*) lists the postings you saved. Click **Saved** to remove one.

### 2.8 Deleting your account

In **Profile → Danger zone**, click **Delete my account** and enter your password. This **cannot be undone**: your profile, skills, resume file, activity, recommendation history and applications are deleted at once, and you are logged out.

---

## 3. Recruiters

The menu shows **My postings** and **Company profile**.

### 3.1 Approval

A new recruiter account is **pending** until an admin approves it. Until then, **My postings** shows your approval status and you cannot post. If an admin rejects the account, the reason is shown.

### 3.2 Company profile

Edit your job title and, once your account is approved, the company's website and description in **Company profile**. Changes appear on all your postings. You cannot change the company name yourself; only an admin can.

### 3.3 Creating and editing postings

1. On **My postings**, click **Create a posting**.
2. Fill in the title, description, category, **required skills** (at least one), optional **preferred skills** (each skill in only one of the two lists), city (an Indian city; not needed for remote work, which means remote within India), work mode, monthly stipend, duration, openings, start date and application deadline. Under eligibility you can limit degrees, branches, years of study and set a minimum CGPA.
3. The form lists every problem before anything is sent. For example: the deadline must be on or before the start date and not in the past.
4. A new posting is **pending approval**. Once an admin approves it, it is **open** and students can see it.

Editing an **open** posting keeps it open, and the changes are live at once. Editing a **rejected** posting resubmits it for approval. **Close posting** removes it from search and recommendations; a closed posting cannot be edited, and its applications stay visible.

Posting statuses: *pending approval* → *open* (or *rejected* with a reason) → *closed*. A posting whose deadline has passed is labelled "expired" even if it is still open.

### 3.4 Reviewing applicants

From a posting, open its applicants. They are ranked by **Match**, which uses only job-relevant data: skills, education fields and profile similarity. Names, emails and activity on the site are **not** used, and the page says so.

For each applicant:

- **View** opens the profile, with matched and missing skills.
- The CV button downloads their resume, if they uploaded one.
- **Move to…** lists only the next statuses allowed from the current one: *applied* → *under review* → *shortlisted* → *selected* or *rejected*. Rejection is allowed from any earlier status.

You can only see applicants to **your own** postings.

---

## 4. Admins

Admin accounts are created by the system administrator (`create_admin.py`, or `ADMIN_EMAIL` with Docker). The **Admin panel** has five tabs. Use the mouse or the **arrow keys** to move between tabs. The **Recruiters** and **Postings** tabs show how many items are pending.

| Tab | What you can do |
|---|---|
| **Recruiters** | Review pending recruiters; **Approve** or **Reject** (a reason is required to reject). |
| **Postings** | Review pending postings; **Approve**, or **Reject** with a reason, which the recruiter sees. A posting whose deadline has passed cannot be approved. **Unpublish** closes any open posting at once; students can no longer open it unless they had applied, and a later import does not publish it again. |
| **Users** | Search by name or email; filter by role and status; **Deactivate** or reactivate accounts. A deactivated user is logged out on their next action and cannot log in; reactivating does not restore old sessions or reset links. A deactivated recruiter's postings are hidden until the account is reactivated. You cannot deactivate yourself. |
| **Skills** | **Add skill** with aliases (other spellings); add or remove aliases; **Rename**; **Merge into…** another skill (every profile and posting then points to the surviving skill, with no duplicates); **Deactivate** a skill, which hides it from new choices (students who already have it keep it). |
| **Analytics** | Users by role and status, postings by status, applications by status, the most-demanded skills on open postings, and the share of recommended postings that were applied to. |

---

## 5. Troubleshooting

| Problem | What to do |
|---|---|
| "Please log in" after a while | Your session expired (60 minutes). Log in again. |
| Login blocked | 5 failed attempts block that email from your network for 15 minutes. Wait, or reset the password (§1.4). |
| Forgot your password | Use **Forgot password?** on the log-in page (§1.4). |
| No recommendations | Add skills or interests to your profile. If the page says nothing is eligible, check your education details and use **Search** to see the reasons. |
| Resume refused | It must be a PDF of at most 5 MB with selectable text, not a scan. |
| Cannot apply | Read the reasons next to **Apply**: eligibility, deadline, or already applied. |
| Recruiter cannot post | The account is still pending approval, or was rejected (the reason is shown). |
| A page fails to load | Click **Retry**. If it keeps failing, the server may be down: ask the administrator. |

## 6. Privacy

- Gender, religion, caste and photos are never collected. Names and emails are never used to rank anyone.
- Recruiters see only the applicants to their own postings.
- Deleting your account removes your personal data at once.
