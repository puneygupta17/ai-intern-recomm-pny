"""The QA environment: the whole site on its own local port and its own throwaway database.

    python qa/env.py prepare   # drop/create intern_rec_qa, migrate, seed SYNTHETIC data, build the site
    python qa/env.py start     # serve site + API on http://127.0.0.1:8012 (runs prepare first if needed;
                               # after a code change it rebuilds the site and restarts the server)
    python qa/env.py stop | status

Run from the repo root with the venv active and PostgreSQL running. The development database and the live
site are never used: the database name is fixed, and a DATABASE_URL that is not on this machine is refused.
Mail goes to files in reports/qa/outbox. The password of the synthetic accounts is random and is kept in
reports/qa/env.json (gitignored).
"""

from __future__ import annotations

import json
import os
import secrets
import signal
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
BACKEND, FRONTEND = REPO / "backend", REPO / "frontend"
OUT = REPO / "reports" / "qa"
STATE, SITE, OUTBOX, PID = OUT / "env.json", OUT / "site", OUT / "outbox", OUT / "server.pid"
DB_NAME, PORT = "intern_rec_qa", 8012
BASE_URL = f"http://127.0.0.1:{PORT}"
API_URL = BASE_URL + "/api/v1"
ADMIN_EMAIL = "admin@qa.example"
LOCAL_HOSTS = ("localhost", "127.0.0.1", "::1")

sys.path.insert(0, str(BACKEND))


def db_url() -> str:
    """The QA database's URL: the .env server and role, with the database name replaced."""
    from sqlalchemy.engine import make_url

    from app.core.config import Settings
    url = make_url(Settings().database_url)
    if url.host not in LOCAL_HOSTS or url.query:
        sys.exit("error: DATABASE_URL is not a plain local database; the QA environment only runs locally")
    return url.set(database=DB_NAME).render_as_string(hide_password=False)


def password() -> str:
    """The shared password of every synthetic QA account."""
    return json.loads(STATE.read_text())["password"]


def server_env() -> dict[str, str]:
    return {**os.environ, "DATABASE_URL": db_url(), "EMBEDDER": "tfidf", "HF_HUB_OFFLINE": "1",
            "SHOW_SYNTHETIC_POSTINGS": "1", "FRONTEND_DIST": str(SITE), "FRONTEND_BASE_URL": BASE_URL,
            "SMTP_HOST": "", "MAIL_OUTBOX_DIR": str(OUTBOX)}


def changed_since(built: Path, *sources: Path) -> bool:
    """True if `built` is missing or a source file is newer, so the tests never check an old version."""
    if not built.exists():
        return True
    files = (f for s in sources for f in (s.rglob("*") if s.is_dir() else [s]) if "__pycache__" not in f.parts)
    return any(f.is_file() and f.stat().st_mtime > built.stat().st_mtime for f in files)


def start_build() -> subprocess.Popen:
    return subprocess.Popen(["npx", "vite", "build", "--outDir", str(SITE), "--emptyOutDir"], cwd=FRONTEND,
                            env={**os.environ, "VITE_API_BASE_URL": "/api/v1"}, stdout=subprocess.DEVNULL)


def finish_build(build: subprocess.Popen) -> None:
    if build.wait() != 0:
        sys.exit("error: the site did not build (cd frontend && npm run build shows why)")


def prepare() -> None:
    from sqlalchemy.engine import make_url
    stop()
    url = db_url()
    OUTBOX.mkdir(parents=True, exist_ok=True)
    secret = secrets.token_urlsafe(12)
    subprocess.run(["dropdb", "--if-exists", DB_NAME], check=True)
    subprocess.run(["createdb", "-O", make_url(url).username, DB_NAME], check=True)
    env = {**server_env(), "DEMO_PASSWORD": secret, "ADMIN_PASSWORD": secret}
    build = start_build()
    for command in ([sys.executable, "-m", "alembic", "-x", f"url={url}", "upgrade", "head"],
                    [sys.executable, "scripts/seed.py", "--students", "100", "--internships", "300"],
                    [sys.executable, "scripts/create_admin.py", "--email", ADMIN_EMAIL]):
        subprocess.run(command, cwd=BACKEND, env=env, check=True, stdout=subprocess.DEVNULL)
    finish_build(build)
    STATE.write_text(json.dumps({"password": secret}))
    print("prepared", DB_NAME)


def healthy() -> bool:
    try:
        with urllib.request.urlopen(API_URL + "/health", timeout=2) as r:
            return r.status == 200
    except OSError:
        return False


def start() -> None:
    old_data = changed_since(STATE, BACKEND / "alembic" / "versions", BACKEND / "scripts" / "seed.py")
    old_site = changed_since(SITE / "index.html", FRONTEND / "src", FRONTEND / "public", FRONTEND / "index.html",
                             FRONTEND / "package.json", FRONTEND / "vite.config.js")
    old_server = changed_since(PID, BACKEND / "app", REPO / "ml" / "recsys", REPO / "ml" / "config")
    if healthy() and not (old_data or old_site or old_server):
        print("running:", BASE_URL)
        return
    stop()
    if old_data:
        prepare()
    elif old_site:
        finish_build(start_build())
    with (OUT / "server.log").open("w") as log:
        server = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--port", str(PORT),
                                   "--log-level", "warning"], cwd=BACKEND, env=server_env(), stdout=log,
                                  stderr=subprocess.STDOUT, start_new_session=True)
    PID.write_text(str(server.pid))
    for _ in range(120):
        if server.poll() is not None:
            break
        if healthy():
            print("running:", BASE_URL)
            return
        time.sleep(0.5)
    sys.exit("error: the QA server did not start; see reports/qa/server.log")


def stop() -> None:
    """Stop only the server this script started (the pid must still be our uvicorn process)."""
    if not PID.exists():
        return
    pid = PID.read_text().strip()
    command = subprocess.run(["ps", "-o", "command=", "-p", pid], capture_output=True, text=True).stdout
    if "app.main:app" in command and str(PORT) in command:
        os.kill(int(pid), signal.SIGTERM)
        for _ in range(50):
            if subprocess.run(["ps", "-o", "stat=", "-p", pid], capture_output=True, text=True).stdout.strip() in ("", "Z"):
                break
            time.sleep(0.1)
    PID.unlink()


if __name__ == "__main__":
    action = sys.argv[1] if len(sys.argv) > 1 else ""
    actions = {"prepare": prepare, "start": start, "stop": stop,
               "status": lambda: print("running" if healthy() else "stopped")}
    if action not in actions:
        sys.exit(__doc__)
    actions[action]()
