"""One-line logs with a request ID, as text or JSON, and redaction of secrets (design §9.3, NFR-14)."""

from __future__ import annotations

import contextvars
import json
import logging
import re
import time
import uuid
from datetime import datetime, timezone

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request

from app.core.config import API_PREFIX
from app.core.metrics import target_ms

request_id_var: contextvars.ContextVar[str] = contextvars.ContextVar("request_id", default="-")
# [number of statements, milliseconds] spent in the database by the current request; filled by app/db/session.py
db_time_var: contextvars.ContextVar[list | None] = contextvars.ContextVar("db_time", default=None)

# password=..., "password": "...", Authorization: Bearer ..., access_token=...
_SECRET = re.compile(
    r"""(?ix)
    (?P<key>password|access_token|token|authorization|jwt_secret_key)
    (?P<sep>["']?\s*[:=]\s*["']?)
    (?:bearer\s+)?
    (?P<value>[^\s"',}&]+)
    """
)


def redact(text: str) -> str:
    return _SECRET.sub(lambda m: f"{m.group('key')}{m.group('sep')}[REDACTED]", text)


class RedactingFilter(logging.Filter):
    """Adds the request ID to every record and removes secrets from the final message."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = request_id_var.get()
        msg = record.getMessage()
        clean = redact(msg)
        if clean != msg:
            record.msg, record.args = clean, None
        return True


class TextFormatter(logging.Formatter):
    def __init__(self) -> None:
        super().__init__("%(asctime)s %(levelname)s %(name)s request_id=%(request_id)s %(message)s")

    def formatException(self, exc_info) -> str:
        return redact(super().formatException(exc_info))


class JsonFormatter(logging.Formatter):
    """One JSON object per line. Values passed as extra={"fields": {...}} become keys that can be searched."""

    def format(self, record: logging.LogRecord) -> str:
        line = {"time": datetime.fromtimestamp(record.created, timezone.utc).isoformat(timespec="milliseconds"),
                "level": record.levelname, "logger": record.name,
                "request_id": getattr(record, "request_id", "-"), "message": record.getMessage(),
                **getattr(record, "fields", {})}
        if record.exc_info:
            line["exception"] = redact(self.formatException(record.exc_info))
        return json.dumps(line, ensure_ascii=False, default=str)


def configure_logging(level: int = logging.INFO, log_format: str = "text") -> None:
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter() if log_format == "json" else TextFormatter())
    handler.addFilter(RedactingFilter())
    root = logging.getLogger()
    root.handlers[:] = [handler]
    root.setLevel(level)
    for name in ("uvicorn", "uvicorn.error"):  # the server's own messages in the same format
        logging.getLogger(name).handlers[:] = []
        logging.getLogger(name).propagate = True


class RequestContextMiddleware(BaseHTTPMiddleware):
    """Assigns X-Request-ID, logs each request with its duration and database time, and records the duration for
    the p95 figures. A request slower than its target is logged as a warning. Never logs bodies, headers or the query."""

    def _finish(self, request: Request, status: int, start: float, db_time: list) -> None:
        ms = (time.perf_counter() - start) * 1000
        # The path template, e.g. /api/v1/internships/{internship_id}; missing if no endpoint was reached
        route = getattr(request.scope.get("route"), "path", None)
        slow = False
        if route and request.url.path.startswith(API_PREFIX + "/"):
            if not route.startswith(API_PREFIX + "/"):  # FastAPI gives the path inside the included router
                route = API_PREFIX + route
            slow = ms >= target_ms(request.method, route)
            request.app.state.latency.record(request.method, route, ms, status)
        fields = {"method": request.method, "path": request.url.path, "route": route, "status": status,
                  "duration_ms": round(ms, 1), "db_ms": round(db_time[1], 1), "db_queries": db_time[0], "slow": slow}
        logging.getLogger("app.request").log(
            logging.WARNING if slow else logging.INFO, "%s %s status=%s duration_ms=%.1f db_ms=%.1f db_queries=%d",
            request.method, request.url.path, status, ms, db_time[1], db_time[0], extra={"fields": fields})

    async def dispatch(self, request: Request, call_next):
        rid = request.headers.get("X-Request-ID") or uuid.uuid4().hex[:12]
        if not re.fullmatch(r"[A-Za-z0-9-]{1,64}", rid):
            rid = uuid.uuid4().hex[:12]
        request.state.request_id = rid
        db_time = [0, 0.0]
        token, db_token = request_id_var.set(rid), db_time_var.set(db_time)
        start = time.perf_counter()
        try:
            try:
                response = await call_next(request)
            except Exception:  # answered with 500 by the error handler, which runs outside this middleware
                self._finish(request, 500, start, db_time)
                raise
            # logged before the context is reset, so the formatter adds this request's ID
            self._finish(request, response.status_code, start, db_time)
            response.headers["X-Request-ID"] = rid
            if request.url.path.startswith("/api/"):  # personal data: no browser or proxy may keep a copy
                response.headers.setdefault("Cache-Control", "no-store")
            return response
        finally:
            request_id_var.reset(token)
            db_time_var.reset(db_token)
