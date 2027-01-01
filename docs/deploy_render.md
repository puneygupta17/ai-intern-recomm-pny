# Free deployment: Render + Neon + Brevo

One free Render web service runs the website and the API. Neon holds the database, resumes included. Brevo sends the password-reset e-mails. No domain or card is needed: the address is `https://<name>.onrender.com`, with HTTPS.

Limits were read from the providers' pages on 23 Dec 2026; check them again before relying on them.

| Limit | Effect |
|---|---|
| Render free: 512 MB RAM, 0.1 CPU | The MiniLM model does not fit, so the recommender uses its TF-IDF fallback. Measured peak: 415 MB (macOS, 500 synthetic students, 1,000 postings). The weights were tuned with MiniLM; match quality with TF-IDF inside the hybrid has not been evaluated. |
| Render free: sleeps after 15 idle minutes | The next visitor waits while it starts: Render says about a minute, and the app's own start-up on 0.1 CPU adds to that. |
| Neon free: 1 GB | About 200 resumes at the 5 MB maximum; several thousand at a typical 100–200 KB. |
| Brevo free: 300 e-mails a day | Enough for password resets. |

## First deployment (24 Dec 2026)

Live at https://intern-and-intern.onrender.com. Build and start took 109 s. Checked on the live site: pages, registration, login, resume upload, 229 imported postings, recommendations (about 0.5 s each from India), and a resume that was identical after a restart (new process ready about 45 s later). Memory in light use peaked at 186 MB. Not checked yet: password-reset e-mail and waking from sleep. Brevo may refuse Render's addresses (`525 Unauthorized IP address`): add the ranges from Render's **Connect → Outbound** in Brevo's **Settings → Security → Authorized IPs**.

## Set up

1. **Neon:** create a project in **Singapore** (AWS `ap-southeast-1`) (Postgres 15 to 18; the app was checked end to end on Neon's Postgres 18). Use the **direct** connection string (`postgresql://…`, no `-pooler` in the host), because that is what was tested. It holds a password: paste it only into Render.

   This repository is linked to a Neon project (`neon.ts`, `.neon`). Its connection strings are in `.env.neon`, which Git ignores. `neon init`, `neon checkout` and `neon env pull` write the **live** `DATABASE_URL` into `.env`, which local development and the tests also read: after running one, move the Neon lines to `.env.neon` and restore the local value. To copy the direct string without showing it (macOS, repo root):

   ```bash
   grep '^DATABASE_URL_UNPOOLED=' .env.neon | cut -d= -f2- | tr -d "\"'\n" | pbcopy
   ```

2. **Brevo:** verify a sender address. Under **SMTP & API → SMTP**, copy the login and create an SMTP key.
3. **Render:** choose **New → Blueprint** and pick this GitHub repository. Render reads `render.yaml` and asks for:

   | Variable | Value |
   |---|---|
   | `DATABASE_URL` | the direct Neon connection string, unchanged |
   | `ADMIN_EMAIL`, `ADMIN_PASSWORD` | your admin login (password 8+ characters) |
   | `SMTP_USERNAME`, `SMTP_PASSWORD` | the Brevo SMTP login and SMTP key |
   | `MAIL_FROM` | `intern&INTERN <the address you verified>` |

   Do not add a payment card: without one, Render suspends a service that reaches a free limit instead of charging.
4. **Real postings:** once the site is live, run the imports on your computer from `backend/`, in this order. They read the Neon string from `.env.neon`.

   ```bash
   export DATABASE_URL="$(grep '^DATABASE_URL_UNPOOLED=' ../.env.neon | cut -d= -f2- | tr -d "\"'")"
   ../.venv/bin/python scripts/ingest_greenhouse.py --boards-file greenhouse_boards.txt
   ../.venv/bin/python scripts/ingest_lever.py --sites-file lever_sites.txt
   ../.venv/bin/python scripts/ingest_small_boards.py --boards-file small_boards.txt
   ../.venv/bin/python scripts/ingest_himalayas.py          # run this one last
   unset DATABASE_URL
   ```

   Then use **Manual Deploy → Restart service** in Render, because the recommender reads postings at start-up. Repeat the imports at least every 30 days: imported postings expire 30 days after the last run that saw them.

   **A database filled before 24 December 2026** may hold postings from outside India or without a category. Before the imports above, run these once, each script with `--dry-run` first and read what it would change. `remove_non_india.py` deletes permanently: it names the database and asks before it does. The order is `python -m alembic upgrade head`, `scripts/remove_non_india.py`, `scripts/backfill_imports.py`.

If this fails with "failed to resolve host", your network's DNS cannot find Neon (seen on one home router). Set the computer's DNS server to `1.1.1.1` and try again. Render is not affected.

## Check it

1. Open the address, register a test student and upload a PDF resume.
2. In Render, restart the service, then download the resume again. It must still be there.
3. Use **Forgot password** and check that the e-mail arrives (look in spam too) and its link opens the live site.
4. Delete the test account.

## Good to know

- Every push to `main` goes live. Database migrations run at start-up.
- Back up regularly: `pg_dump "<Neon string>" -Fc -f backup.dump`. `pg_dump` must be at least as new as the server (18 for the linked project). The file contains personal data, so keep it private.
- To return to the full MiniLM version, use a server with 2 GB+ RAM and `docker-compose.yml`.
