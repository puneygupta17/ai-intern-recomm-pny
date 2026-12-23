# Run the web app

Run both commands from the project folder:

```bash
cd /Volumes/PUNEY_1/ai-intern-recomm-pny
```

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
