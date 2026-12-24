"""Performance check for NFR-01, NFR-02, NFR-03 and NFR-25 (TC-045, TC-046, TC-047, TC-069).

    python tests/perf/perf_check.py --prepare   # once: create + migrate + seed the perf database
    python tests/perf/perf_check.py             # start a server on it, measure, stop it

Run from the repo root with the venv active and PostgreSQL running. DEMO_PASSWORD must be set: it is the
password of the seeded demo accounts (and of the perf admin account created by --prepare).

The data is the SYNTHETIC Phase 4 dataset at the SRS's size (500 students, 1,000 internships), loaded into
its own database, intern_rec_perf, so the development data is not touched. The script starts its own
uvicorn process (MiniLM embedder, as in normal use) so it can read that process's memory with `ps`.
Requests are sequential from one client (NFR-02 says "for a single user"). Times are wall-clock times
measured by the client, so they include HTTP on localhost.

Results go to reports/perf/perf.json (gitignored). The exit code is 0 only if every target is met.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import statistics
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx
from sqlalchemy.engine import make_url

REPO = Path(__file__).resolve().parents[2]
BACKEND = REPO / "backend"
OUT = REPO / "reports" / "perf"
PORT = 8011
BASE = f"http://127.0.0.1:{PORT}/api/v1"
DB_NAME = "intern_rec_perf"
ADMIN_EMAIL = "admin@perf.example"

sys.path.insert(0, str(BACKEND))
from app.core.config import get_settings  # noqa: E402


def perf_db_url() -> str:
    return make_url(get_settings().database_url).set(database=DB_NAME).render_as_string(hide_password=False)


def demo_password() -> str:
    password = os.environ.get("DEMO_PASSWORD", "")
    if len(password) < 8:
        sys.exit("error: set DEMO_PASSWORD (8+ characters), the demo accounts' password")
    return password


# ---------------------------------------------------------------- preparing the database
def prepare() -> None:
    """Create intern_rec_perf if needed, migrate it and seed 500 students / 1,000 internships."""
    url = perf_db_url()
    # The app's role cannot create databases, so this uses the local PostgreSQL superuser's CLI tools
    # (as for intern_rec_test), with the app's role as owner.
    owner = make_url(url).username
    subprocess.run(["dropdb", "--if-exists", DB_NAME], check=True)
    subprocess.run(["createdb", "-O", owner, DB_NAME], check=True)
    env = {**os.environ, "DATABASE_URL": url, "ADMIN_PASSWORD": demo_password(), "HF_HUB_OFFLINE": "1"}
    # seed.py accepts this database because it is local and is not the development database
    for command in ([sys.executable, "-m", "alembic", "-x", f"url={url}", "upgrade", "head"],
                    [sys.executable, "scripts/seed.py", "--students", "500", "--internships", "1000"],
                    [sys.executable, "scripts/create_admin.py", "--email", ADMIN_EMAIL]):
        print("==", command[2] if command[1] == "-m" else Path(command[1]).name, "…", flush=True)  # no URL: it holds the password
        subprocess.run(command, cwd=BACKEND, env=env, check=True, stdout=subprocess.DEVNULL)
    print("prepared", DB_NAME)


# ---------------------------------------------------------------- measuring
def rss_mb(pid: int) -> float:
    """Resident memory of one process in MB, from `ps` (works on macOS and Linux)."""
    out = subprocess.run(["ps", "-o", "rss=", "-p", str(pid)], capture_output=True, text=True).stdout.strip()
    return int(out) / 1024 if out else 0.0


class PeakMemory(threading.Thread):
    """Samples the server's RSS every 100 ms and keeps the highest value."""

    def __init__(self, pid: int):
        super().__init__(daemon=True)
        self.pid, self.peak, self.stopped = pid, 0.0, threading.Event()

    def run(self):
        while not self.stopped.is_set():
            self.peak = max(self.peak, rss_mb(self.pid))
            time.sleep(0.1)


def percentile(values: list[float], p: float) -> float:
    """Nearest-rank percentile (no interpolation): the smallest value with at least p % of values ≤ it."""
    ordered = sorted(values)
    rank = max(1, -(-len(ordered) * p // 100))  # ceil(n * p / 100)
    return ordered[int(rank) - 1]


def timed(client: httpx.Client, method: str, path: str, token: str | None = None, **kw) -> tuple[float, httpx.Response]:
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    start = time.perf_counter()
    r = client.request(method, BASE + path, headers=headers, **kw)
    ms = (time.perf_counter() - start) * 1000
    if r.status_code >= 400:
        raise RuntimeError(f"{method} {path} → {r.status_code}: {r.text[:200]}")
    return ms, r


def summary(name: str, times: list[float], target_ms: float, stat: str = "p95") -> dict:
    value = percentile(times, 95) if stat == "p95" else max(times)
    return {"name": name, "n": len(times), "median_ms": round(statistics.median(times), 1),
            "p95_ms": round(percentile(times, 95), 1), "max_ms": round(max(times), 1),
            "target": f"{stat} < {target_ms:g} ms", "met": value < target_ms}


def two_page_resume() -> bytes:
    """A 2-page text PDF (SYNTHETIC content) for NFR-03."""
    from fpdf import FPDF
    pdf = FPDF()
    pdf.set_font("Helvetica", size=11)
    para = ("Demo Student, B.Tech Computer Science. Projects in Python, SQL, React and Docker; "
            "coursework in Machine Learning, Data Structures and Algorithms, and Operating Systems. ")
    for _ in range(2):
        pdf.add_page()
        pdf.multi_cell(0, 6, para * 14)
    return bytes(pdf.output())


def measure(n: int) -> dict:
    password = demo_password()
    env = {**os.environ, "DATABASE_URL": perf_db_url(), "HF_HUB_OFFLINE": "1", "EMBEDDER": os.environ.get("EMBEDDER", "minilm"),
           "SHOW_SYNTHETIC_POSTINGS": "1"}  # the server hides demo postings otherwise, and there would be nothing to measure
    log = (OUT / "server.log").open("w")  # a file, not a pipe: an unread pipe fills up and blocks the server
    server = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--port", str(PORT), "--log-level", "warning"],
                              cwd=BACKEND, env=env, stdout=log, stderr=subprocess.STDOUT)
    memory = PeakMemory(server.pid)
    memory.start()
    started = time.perf_counter()
    results: dict = {"checks": []}
    try:
        with httpx.Client(timeout=30) as client:
            while True:  # wait for the app (model load + vector index) to answer
                try:
                    if client.get(BASE + "/health").status_code == 200:
                        break
                except httpx.TransportError:
                    pass
                if server.poll() is not None:
                    raise RuntimeError("server exited; see reports/perf/server.log")
                time.sleep(0.2)
            results["startup_s"] = round(time.perf_counter() - started, 1)
            rss_idle = rss_mb(server.pid)

            def login(email: str) -> str:
                return timed(client, "POST", "/auth/login", json={"email": email, "password": password})[1].json()["access_token"]

            students = [login(f"student{i:03d}@demo.example") for i in range(1, 21)]
            recruiter, admin = login("recruiter01@demo.example"), login(ADMIN_EMAIL)
            _, r = timed(client, "GET", "/internships?size=1", students[0])
            results["open_internships"] = r.json()["total"]

            # NFR-01: recommendations, 20 students in turn; the first 5 requests are a warm-up and not counted.
            for token in students[:5]:
                timed(client, "GET", "/students/me/recommendations", token)
            rec = [timed(client, "GET", "/students/me/recommendations", students[i % 20])[0] for i in range(n)]
            results["checks"].append({"req": "NFR-01", **summary("GET /students/me/recommendations", rec, 2000)})

            # NFR-02: other endpoints, single user, sequential.
            first = r.json()["items"][0]["id"]
            _, mine = timed(client, "GET", "/recruiter/internships?size=1", recruiter)
            own = mine.json()["items"][0]["id"]
            endpoints = [
                (students[0], "GET", "/internships?q=python&size=20"),
                (students[0], "GET", f"/internships/{first}?source=search"),
                (students[0], "GET", "/students/me/profile"),
                (students[0], "GET", "/students/me/applications"),
                (students[0], "GET", "/students/me/saved"),
                (students[0], "GET", "/students/me/skill-gap"),
                (recruiter, "GET", "/recruiter/internships"),
                (recruiter, "GET", f"/recruiter/internships/{own}/applicants"),
                (admin, "GET", "/admin/users?size=20"),
                (admin, "GET", "/admin/analytics"),
            ]
            other: list[float] = []
            for token, method, path in endpoints:
                times = [timed(client, method, path, token)[0] for _ in range(max(10, n // 5))]
                other += times
                results["checks"].append({"req": "NFR-02", **summary(f"{method} {path.split('?')[0]}", times, 500)})
            logins = [timed(client, "POST", "/auth/login", json={"email": "student021@demo.example", "password": password})[0]
                      for _ in range(10)]
            results["checks"].append({"req": "NFR-02", **summary("POST /auth/login (argon2id)", logins, 500)})
            results["checks"].append({"req": "NFR-02", **summary("all non-recommendation requests above", other + logins, 500)})

            # NFR-03: 2-page text PDF, upload + extraction, every run under 3 s.
            pdf = two_page_resume()
            uploads = [timed(client, "POST", "/students/me/resume", students[19],
                             files={"file": ("resume.pdf", pdf, "application/pdf")})[0] for _ in range(10)]
            results["checks"].append({"req": "NFR-03", **summary("POST /students/me/resume (2 pages)", uploads, 3000, "max")})
    finally:
        memory.stopped.set()
        memory.join()
        server.terminate()
        try:
            server.wait(timeout=10)
        except subprocess.TimeoutExpired:
            server.kill()
        log.close()

    results["memory"] = {"req": "NFR-25", "idle_after_start_mb": round(rss_idle, 0), "peak_mb": round(memory.peak, 0),
                         "target": "peak < 1536 MB", "met": memory.peak < 1536}
    return results


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--prepare", action="store_true", help="create, migrate and seed intern_rec_perf, then stop")
    parser.add_argument("--requests", type=int, default=100, help="timed recommendation requests (default 100)")
    args = parser.parse_args()
    if args.prepare:
        prepare()
        return 0
    OUT.mkdir(parents=True, exist_ok=True)
    run_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    results = {"run_at": run_at, "machine": f"{platform.machine()}, {os.cpu_count()} cores, Python {platform.python_version()}",
               "data": "SYNTHETIC (Phase 4 generator, seed 42): 500 students, 1,000 internships", **measure(args.requests)}
    (OUT / "perf.json").write_text(json.dumps(results, indent=2))

    print(f"\nserver start-up {results['startup_s']} s · open internships {results['open_internships']}")
    print(f"{'req':<7} {'endpoint':<45} {'n':>4} {'median':>8} {'p95':>8} {'max':>8}  target           met")
    for c in results["checks"]:
        print(f"{c['req']:<7} {c['name']:<45} {c['n']:>4} {c['median_ms']:>8} {c['p95_ms']:>8} {c['max_ms']:>8}  {c['target']:<16} {'yes' if c['met'] else 'NO'}")
    m = results["memory"]
    print(f"NFR-25  server RSS idle {m['idle_after_start_mb']:.0f} MB, peak {m['peak_mb']:.0f} MB  ({m['target']}) {'yes' if m['met'] else 'NO'}")
    met = all(c["met"] for c in results["checks"]) and m["met"]
    print("all targets met" if met else "SOME TARGETS MISSED", "→ reports/perf/perf.json")
    return 0 if met else 1


if __name__ == "__main__":
    sys.exit(main())
