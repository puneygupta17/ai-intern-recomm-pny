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
- Backups, releases and logs: see the next sections.
- To return to the full MiniLM version, use a server with 2 GB+ RAM and `docker-compose.yml`.

## Daily backup to the PUNEY_1 drive

1. Install the tools once: `brew install postgresql@18` (`pg_dump` must be at least as new as the server, which is 18). It does not replace PostgreSQL 15 and does not need to be started.
2. From the repo root, with the drive plugged in: `python3 deploy/backup_db.py install`. It makes the first backup at once, then one a day: at 13:00, or when the drive is next plugged in. macOS asks once whether **Intern Backup** may use files on a removable volume: click **Allow**. macOS may ask again after a repeated `install`.
3. `python3 deploy/backup_db.py status` must show a new backup. If it does not, read `backup.log` in the settings folder named below.
4. `python3 deploy/backup_db.py key` shows the encryption key. **Save it in a password manager.** It exists only on this Mac; without it no backup can be read.

Backups are in `/Volumes/PUNEY_1/InternBackups` and are deleted after 14 days. They are encrypted, because the drive itself is not. The key, the connection string and the log are in `~/Library/Application Support/InternBackups`; run `install` again after changing the Neon password or the script. A notification appears when a backup fails, or when the drive has been missing for more than 2 days. `python3 deploy/backup_db.py status` shows the newest one.

**To restore**, never write over the live database. Create a new, empty database or project in Neon, then:

```bash
python3 deploy/backup_db.py decrypt /Volumes/PUNEY_1/InternBackups/intern_rec_….dump.enc
cd ~/Library/Application\ Support/InternBackups
/opt/homebrew/opt/postgresql@18/bin/pg_restore --no-owner --exit-on-error --dbname "<string of the NEW database>" restore.dump
rm restore.dump
```

Check it, set `DATABASE_URL` in Render to the new string, and delete again any account that was deleted after the backup was made.

## Tests before each release, and automatic rollback

GitHub Actions runs the test suites on every push (`.github/workflows/ci.yml`). By default Render still deploys by itself, without waiting for them. To let the tests decide, after the workflow has passed once on `main`:

1. Render → the service → **Settings → Auto-Deploy → Off**.
2. Render → **Account Settings → API Keys**: create a key. It gives access to the whole Render account.
3. GitHub → the repository → **Settings → Secrets and variables → Actions**: add the **secret** `RENDER_API_KEY` and the **variable** `RENDER_SERVICE_ID` (`srv-…`, in the address of the service's page).

From then on a push to `main` is tested, deployed and checked on the live site. If the check fails, the previous version returns and the run turns red; GitHub e-mails you. A release that contains a database migration is not rolled back: fix it with a new commit. To undo this, delete the variable and turn Auto-Deploy on.

## Logs and response times

- Render's log shows one JSON object per request. Search for `"slow": true`, `"status": 500` or a `request_id` (the one in an error message or the `X-Request-ID` header). `db_ms` is the part spent in the database.
- **Admin → Analytics → Response times** shows the p95 of each endpoint since the server last started. It starts again after a sleep or a release.
