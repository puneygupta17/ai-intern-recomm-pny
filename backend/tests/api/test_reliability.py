"""Time limits, JSON logs, database time per request and response-time figures (design §10.2, Reliability)."""

from __future__ import annotations

import asyncio
import json
import logging
import sys

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.exc import TimeoutError as PoolTimeout

from app.core.config import get_settings
from app.core.deps import DB
from app.core.limits import InFlightLimitMiddleware
from app.core.logging import JsonFormatter, RedactingFilter
from app.core.metrics import MIN_SAMPLES, SAMPLES_PER_ROUTE, LatencyMonitor, percentile
from app.db.session import SessionLocal, engine, limit_statement_time
from app.models import User
from tests.helpers import API, ok


# ------------------------------------------------------------------ time limits
@pytest.fixture
def one_second_limit(monkeypatch):
    """Connections opened during the test stop a statement after one second."""
    monkeypatch.setattr(get_settings(), "db_statement_timeout_seconds", 1)
    engine.dispose()
    yield
    engine.dispose()


def test_a_slow_statement_is_stopped_with_503_and_nothing_is_saved(app, one_second_limit):
    @app.post("/slow")
    def slow(db: DB):
        db.add(User(email="slow@demo.example", password_hash="x", full_name="Slow", role="student"))
        db.flush()
        db.execute(text("SELECT pg_sleep(5)"))

    with TestClient(app, raise_server_exceptions=False) as c:
        r = c.post("/slow")
        assert r.status_code == 503 and r.json()["error"]["code"] == "SERVICE_UNAVAILABLE"
        assert r.headers["Retry-After"] and r.headers["X-Request-ID"] and "pg_sleep" not in r.text
        assert ok(c.get(f"{API}/health"))["db"] == "ok"  # the connection is usable again
    with SessionLocal() as db:
        assert db.scalar(text("SELECT count(*) FROM users")) == 0


def test_the_limit_survives_a_rollback_and_other_engines_have_none(one_second_limit):
    limited, script = create_engine(engine.url), create_engine(engine.url)
    limit_statement_time(limited)
    with limited.connect() as conn:
        conn.rollback()
        assert conn.scalar(text("SHOW statement_timeout")) == "1s"
    with script.connect() as conn:
        assert conn.scalar(text("SHOW statement_timeout")) == "0"
    limited.dispose()
    script.dispose()


@pytest.mark.parametrize("error", [PoolTimeout("no free connection"),
                                   OperationalError("SELECT 1", {"email": "a@b.example"}, Exception("server closed"))])
def test_an_unreachable_database_is_503(app, error):
    @app.get("/down")
    def down():
        raise error

    with TestClient(app, raise_server_exceptions=False) as c:
        assert c.get("/down").status_code == 503


def test_a_request_does_not_queue_for_ever():
    sent = []

    async def stuck(scope, receive, send):
        await asyncio.sleep(0.3)

    async def send(message):
        sent.append(message)

    async def run():
        gate = InFlightLimitMiddleware(stuck, limit=1, prefix="/api/", max_wait=0.05)
        scope = {"type": "http", "path": "/api/x"}
        await asyncio.gather(gate(scope, None, send), gate(scope, None, send))
        assert not gate._places.locked()  # both places were given back

    asyncio.run(run())
    assert [m["status"] for m in sent if m["type"] == "http.response.start"] == [503]


# ------------------------------------------------------------------ logs
def format_json(message: str, *args, **kwargs) -> dict:
    record = logging.getLogger("t").makeRecord("t", logging.INFO, "f", 1, message, args, kwargs.get("exc_info"),
                                               extra=kwargs.get("extra"))
    RedactingFilter().filter(record)
    line = JsonFormatter().format(record)
    assert "\n" not in line
    return json.loads(line)


def test_json_log_line_has_fields_and_no_secrets():
    line = format_json("login password=%s\nnext", "hunter22", extra={"fields": {"status": 200}})
    assert line["status"] == 200 and line["level"] == "INFO" and line["request_id"] == "-"
    assert "hunter22" not in line["message"] and "[REDACTED]" in line["message"]
    try:
        raise ValueError("token=abc123")
    except ValueError:
        line = format_json("failed", exc_info=sys.exc_info())
    assert "ValueError" in line["exception"] and "abc123" not in line["exception"]


def request_lines(caplog) -> list[dict]:
    return [r.fields for r in caplog.records if r.name == "app.request"]


def test_request_log_has_the_route_and_database_time_but_not_the_query(f, caplog):
    s = f.student()
    caplog.set_level(logging.INFO)
    caplog.clear()
    s.get("/internships/999999?q=private")
    line = request_lines(caplog)[-1]
    assert line["route"] == f"{API}/internships/{{internship_id}}" and line["status"] == 404
    assert line["db_queries"] >= 2 and 0 < line["db_ms"] < line["duration_ms"]
    assert "private" not in json.dumps(line)


def test_a_crash_is_logged_and_counted_as_500(app, client, caplog):
    @app.get(f"{API}/crash")
    def crash():
        raise RuntimeError("boom")

    caplog.set_level(logging.INFO)
    with pytest.raises(RuntimeError):
        client.get(f"{API}/crash")
    assert request_lines(caplog)[-1]["status"] == 500
    row = app.state.latency.report()["routes"][0]
    assert row["route"] == f"{API}/crash" and row["server_errors"] == 1


# ------------------------------------------------------------------ response times
def test_percentile_is_the_nearest_rank():
    assert percentile([float(n) for n in range(100, 0, -1)], 0.95) == 95
    assert percentile([7.0], 0.95) == 7 and percentile([1.0, 2.0], 0.5) == 1


def test_monitor_keeps_the_newest_requests_and_judges_only_enough_of_them():
    monitor = LatencyMonitor()
    for _ in range(MIN_SAMPLES - 1):
        monitor.record("GET", "/a", 900, 200)
    assert monitor.report()["routes"][0]["within_target"] is None
    monitor.record("GET", "/a", 900, 200)
    assert monitor.report()["routes"][0]["within_target"] is False
    for _ in range(SAMPLES_PER_ROUTE):
        monitor.record("GET", "/a", 10, 200)
    row = monitor.report()["routes"][0]
    assert row["requests"] == SAMPLES_PER_ROUTE and row["p95_ms"] == 10 and row["within_target"] is True


def test_admin_sees_response_times_per_endpoint(f):
    s = f.student()
    for _ in range(3):
        s.get("/students/me/recommendations")
    for n in range(3):
        s.get(f"/internships/{n + 1000}")
        s.get(f"/no-such-page-{n}")  # unknown addresses are not listed, so they cannot fill the memory
    rows = {(r["method"], r["route"]): r for r in ok(f.admin().get("/admin/performance"))["routes"]}
    recommendations = rows["GET", f"{API}/students/me/recommendations"]
    assert recommendations["requests"] == 3 and recommendations["target_ms"] == 2000
    assert rows["GET", f"{API}/internships/{{internship_id}}"]["requests"] == 3
    assert not any("no-such-page" in route for _, route in rows)
