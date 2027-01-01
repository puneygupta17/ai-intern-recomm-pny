"""Domain exceptions and the handlers that turn them into {"error": {code, message, details}} (design §6.2, §9.2)."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import DataError, IntegrityError, OperationalError
from sqlalchemy.exc import TimeoutError as PoolTimeout
from starlette.exceptions import HTTPException as StarletteHTTPException

log = logging.getLogger("app.errors")

MAX_ERROR_DETAILS = 20  # a long list of bad values must not turn into an even longer answer
MAX_DETAIL_LENGTH = 200


class AppError(Exception):
    """Base class: every domain error carries an HTTP status, a stable code and a readable message."""

    status = 400
    code = "BAD_REQUEST"

    def __init__(self, message: str, code: str | None = None, details: Any = None, status: int | None = None):
        super().__init__(message)
        self.message = message
        self.code = code or self.code
        self.details = details
        self.status = status or self.status


class Unauthenticated(AppError):
    status, code = 401, "UNAUTHENTICATED"


class Forbidden(AppError):
    status, code = 403, "FORBIDDEN"


class NotFound(AppError):
    status, code = 404, "NOT_FOUND"

    def __init__(self, what: str = "Resource"):
        super().__init__(f"{what} not found.")


class Conflict(AppError):
    status, code = 409, "CONFLICT"


class Invalid(AppError):
    """Business-rule validation that the request schema cannot express (422)."""

    status, code = 422, "VALIDATION_ERROR"


def _body(code: str, message: str, details: Any = None) -> dict:
    return {"error": {"code": code, "message": message, "details": details}}


def json_error(status: int, code: str, message: str, details: Any = None, request: Request | None = None) -> JSONResponse:
    headers = {}
    if request is not None and getattr(request.state, "request_id", None):
        headers["X-Request-ID"] = request.state.request_id
    return JSONResponse(_body(code, message, details), status_code=status, headers=headers)


def unavailable(request: Request | None = None) -> JSONResponse:
    error = json_error(503, "SERVICE_UNAVAILABLE", "The service is busy right now. Please try again in a moment.",
                       None, request)
    error.headers["Retry-After"] = "5"
    return error


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def app_error(request: Request, exc: AppError):
        return json_error(exc.status, exc.code, exc.message, exc.details, request)

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError):
        details = [{"field": ".".join(str(p) for p in e["loc"] if p != "body")[:MAX_DETAIL_LENGTH],
                    "message": e["msg"][:MAX_DETAIL_LENGTH]}
                   for e in exc.errors()[:MAX_ERROR_DETAILS]]
        return json_error(422, "VALIDATION_ERROR", "Some fields are invalid.", details, request)

    @app.exception_handler(DataError)
    async def value_not_storable(request: Request, exc: DataError):
        """PostgreSQL refused a value: a number too large for its column, or text with a NUL character.
        The transaction is already rolled back (get_db). Logged, in case the value was ours and not the client's."""
        log.warning("value refused by the database request_id=%s", getattr(request.state, "request_id", None),
                    exc_info=exc.orig)
        return json_error(422, "VALIDATION_ERROR", "A value is out of range or contains characters that are not allowed.",
                          None, request)

    @app.exception_handler(OperationalError)
    @app.exception_handler(PoolTimeout)
    async def database_not_available(request: Request, exc: OperationalError | PoolTimeout):
        """The database could not be reached, had no free connection, or stopped a statement that took too long
        (app/db/session.py). The transaction is rolled back, so the client may simply try again."""
        log.error("database not available request_id=%s", getattr(request.state, "request_id", None),
                  exc_info=getattr(exc, "orig", None) or exc)
        return unavailable(request)

    @app.exception_handler(IntegrityError)
    async def conflicting_change(request: Request, exc: IntegrityError):
        """Safety net for two requests that change the same thing at once (a double submit): the database
        refuses the second one. Only the constraint name is logged: the full message quotes the values."""
        diag = getattr(exc.orig, "diag", None)
        log.warning("constraint refused a change request_id=%s constraint=%s",
                    getattr(request.state, "request_id", None), getattr(diag, "constraint_name", None))
        return json_error(409, "CONFLICT", "This was changed by another request. Reload the page and try again.",
                          None, request)

    @app.exception_handler(StarletteHTTPException)
    async def http_error(request: Request, exc: StarletteHTTPException):
        code = {404: "NOT_FOUND", 405: "METHOD_NOT_ALLOWED", 401: "UNAUTHENTICATED"}.get(exc.status_code, "HTTP_ERROR")
        return json_error(exc.status_code, code, str(exc.detail), None, request)

    @app.exception_handler(Exception)
    async def unhandled(request: Request, exc: Exception):
        rid = getattr(request.state, "request_id", None)
        log.exception("unhandled error request_id=%s", rid)  # stack trace goes to the log only
        return json_error(500, "INTERNAL_ERROR", "Something went wrong. Please try again.", {"request_id": rid}, request)


class FileTooLarge(AppError):
    status, code = 413, "FILE_TOO_LARGE"


class UnsupportedMediaType(AppError):
    status, code = 415, "UNSUPPORTED_MEDIA_TYPE"


class RateLimited(AppError):
    status, code = 429, "RATE_LIMITED"
