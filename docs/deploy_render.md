# Free deployment: Render + Neon + Brevo

One free Render web service runs the website and the API. Neon holds the database, resumes included. Brevo sends the password-reset e-mails. No domain or card is needed: the address is `https://<name>.onrender.com`, with HTTPS.

Limits were read from the providers' pages on 23 Dec 2026; check them again before relying on them.

| Limit | Effect |
|---|---|
| Render free: 512 MB RAM, 0.1 CPU | The MiniLM model does not fit, so the recommender uses its TF-IDF fallback. Measured peak: 415 MB (macOS, 500 synthetic students, 1,000 postings). The weights were tuned with MiniLM; match quality with TF-IDF inside the hybrid has not been evaluated. |
| Render free: sleeps after 15 idle minutes | The next visitor waits while it starts: Render says about a minute, and the app's own start-up on 0.1 CPU adds to that. |
| Neon free: 1 GB | About 200 resumes at the 5 MB maximum; several thousand at a typical 100–200 KB. |
| Brevo free: 300 e-mails a day | Enough for password resets. |

## Set up

1. **Neon:** create a project in **Singapore** (AWS `ap-southeast-1`) with **Postgres 15**. Copy the connection string (`postgresql://…`). It holds a password: paste it only into Render and the import command below.
2. **Brevo:** verify a sender address. Under **SMTP & API → SMTP**, copy the login and create an SMTP key.
3. **Render:** choose **New → Blueprint** and pick this GitHub repository. Render reads `render.yaml` and asks for:

   | Variable | Value |
   |---|---|
   | `DATABASE_URL` | the Neon connection string, unchanged |
   | `ADMIN_EMAIL`, `ADMIN_PASSWORD` | your admin login (password 8+ characters) |
   | `SMTP_USERNAME`, `SMTP_PASSWORD` | the Brevo SMTP login and SMTP key |
   | `MAIL_FROM` | `intern&INTERN <the address you verified>` |

   Do not add a payment card: without one, Render suspends a service that reaches a free limit instead of charging.
4. **Real postings:** once the site is live, run this on your computer from `backend/`. It asks for the Neon string without showing it.

   ```bash
   read -rs "DATABASE_URL?Neon connection string: " && export DATABASE_URL
   ../.venv/bin/python scripts/ingest_greenhouse.py --boards-file greenhouse_boards.txt
   unset DATABASE_URL
   ```

   Then use **Manual Deploy → Restart service** in Render, because the recommender reads postings at start-up. Repeat the import at least every 30 days: imported postings expire 30 days after the last run that saw them.

(`read "NAME?prompt"` is zsh syntax, the macOS default.)

## Check it

1. Open the address, register a test student and upload a PDF resume.
2. In Render, restart the service, then download the resume again. It must still be there.
3. Use **Forgot password** and check that the e-mail arrives (look in spam too) and its link opens the live site.
4. Delete the test account.

## Good to know

- Every push to `main` goes live. Database migrations run at start-up.
- Back up regularly: `pg_dump "<Neon string>" -Fc -f backup.dump`. The file contains personal data, so keep it private.
- To return to the full MiniLM version, use a server with 2 GB+ RAM and `docker-compose.yml`.
