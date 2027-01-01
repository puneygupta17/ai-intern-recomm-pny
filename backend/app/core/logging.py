"""One-line logs with a request ID, and redaction of secrets (design §9.3, NFR-14)."""

from __future__ import annotations

import contextvars
import logging
import re
import time
import uuid

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request

request_id_var: contextvars.ContextVar[str] = contextvars.ContextVar("request_id", default="-")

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


def configure_logging(level: int = logging.INFO) -> None:
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s request_id=%(request_id)s %(message)s"))
    handler.addFilter(RedactingFilter())
    root = logging.getLogger()
    root.handlers[:] = [handler]
    root.setLevel(level)


class RequestContextMiddleware(BaseHTTPMiddleware):
    """Assigns X-Request-ID and logs method, path, status and duration. Never logs bodies or headers."""

    async def dispatch(self, request: Request, call_next):
        rid = request.headers.get("X-Request-ID") or uuid.uuid4().hex[:12]
        if not re.fullmatch(r"[A-Za-z0-9-]{1,64}", rid):
            rid = uuid.uuid4().hex[:12]
        request.state.request_id = rid
        token = request_id_var.set(rid)
        start = time.perf_counter()
        try:
            response = await call_next(request)
            ms = (time.perf_counter() - start) * 1000
            # logged before the context is reset, so the formatter adds this request's ID
            logging.getLogger("app.request").info("%s %s status=%s duration_ms=%.1f",
                                                  request.method, request.url.path, response.status_code, ms)
            response.headers["X-Request-ID"] = rid
            if request.url.path.startswith("/api/"):  # personal data: no browser or proxy may keep a copy
                response.headers.setdefault("Cache-Control", "no-store")
            return response
        finally:
            request_id_var.reset(token)
