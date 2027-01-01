# Run the web app

First-time setup (Python environment, databases, `.env`) is in [README.md](README.md#native-setup-development).

Run both commands from the project folder (the one that holds this file).

**Open everything** (database, backend, frontend, browser):

```bash
bash web.sh start
```

**Close everything:**

```bash
bash web.sh stop
```

- App: http://localhost:5173
- API docs: http://localhost:8000/docs
- Logs: `reports/run/backend.log` and `reports/run/frontend.log`
- `stop` also stops PostgreSQL 15, including for any other project that uses it.

## With the synthetic demo data

`web.sh` uses the database in `.env`. To show the demo instead, first load the demo database once (README, native setup, steps 4 and 5), then start like this (stop a running app first):

```bash
DATABASE_URL=postgresql+psycopg://intern_rec:YOUR_PASSWORD@localhost:5432/intern_rec_demo SHOW_SYNTHETIC_POSTINGS=1 bash web.sh start
```
