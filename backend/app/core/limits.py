"""Three limits that protect the single server process: how many requests one address may send, how large a
request body may be, and how many API requests may use the database at once (design §10.2).

All are plain ASGI middleware, so they see the bytes as they arrive and act before any thread or database
connection is taken.
"""

from __future__ import annotations

import asyncio
import tempfile
import time
from collections.abc import Callable

from starlette.requests import Request
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.errors import FileTooLarge, RateLimited, json_error, unavailable

MAX_JSON_BODY = 256 * 1024  # far above the largest real form (a posting with a 5,000 character description)
_SPOOL_IN_MEMORY = 1024 * 1024  # a larger body waits in a temporary file, not in memory
_CHUNK = 64 * 1024


RATE_WINDOW = 60  # seconds
MAX_QUEUE_WAIT = 10  # seconds a request may wait for its turn


class RateLimitMiddleware:
    """At most `limit` API requests per minute from one address; more are refused with 429 and Retry-After.

    Counts are kept per clock minute, one number per address, and all are dropped when the next minute starts,
    so memory stays small. They are per process, like the login limits (design §9.1). `address_of` returns an
    empty string for an address that is not limited (this machine).
    """

    def __init__(self, app: ASGIApp, limit: int, prefix: str, address_of: Callable[[Request], str],
                 clock: Callable[[], float] = time.time) -> None:
        self.app, self.limit, self.prefix, self.address_of, self.clock = app, limit, prefix, address_of, clock
        self._window = 0
        self._counts: dict[str, int] = {}

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or not scope["path"].startswith(self.prefix):
            await self.app(scope, receive, send)
            return
        address = self.address_of(Request(scope))
        if address:
            now = self.clock()
            if int(now // RATE_WINDOW) != self._window:
                self._window, self._counts = int(now // RATE_WINDOW), {}
            self._counts[address] = self._counts.get(address, 0) + 1
            if self._counts[address] > self.limit:
                error = json_error(RateLimited.status, RateLimited.code,
                                   "Too many requests from your network. Please wait a minute and try again.")
                error.headers["Retry-After"] = str(RATE_WINDOW - int(now % RATE_WINDOW))
                await error(scope, receive, send)
                return
        await self.app(scope, receive, send)


class BodyLimitMiddleware:
    """Refuses a request body that is too large with 413, counting the bytes actually received, so a chunked
    request with no Content-Length is limited too.

    The whole body is read before the application is called. A slow upload therefore never holds one of the
    places handed out by InFlightLimitMiddleware.
    """

    def __init__(self, app: ASGIApp, upload_paths: tuple[str, ...], max_upload_body: int, max_upload_mb: int,
                 max_body: int = MAX_JSON_BODY) -> None:
        self.app, self.upload_paths, self.max_body = app, upload_paths, max_body
        self.max_upload_body, self.max_upload_mb = max_upload_body, max_upload_mb

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        upload = scope["path"].rstrip("/") in self.upload_paths
        limit = self.max_upload_body if upload else self.max_body
        message = f"The file is larger than {self.max_upload_mb} MB." if upload else "The request is too large."

        async def refuse() -> None:
            error = json_error(FileTooLarge.status, FileTooLarge.code, message)
            await error(scope, receive, send)

        length = dict(scope["headers"]).get(b"content-length", b"")
        if length.isdigit() and int(length) > limit:
            await refuse()
            return

        with tempfile.SpooledTemporaryFile(max_size=_SPOOL_IN_MEMORY) as body:
            received, more, disconnected = 0, True, None
            while more:
                part = await receive()
                if part["type"] != "http.request":  # the client went away
                    disconnected = part
                    break
                chunk = part.get("body", b"")
                received += len(chunk)
                if received > limit:
                    await refuse()
                    return
                body.write(chunk)
                more = part.get("more_body", False)
            body.seek(0)
            replayed = False

            async def replay() -> Message:
                nonlocal replayed, disconnected
                if not replayed:
                    chunk = body.read(_CHUNK)
                    replayed = body.tell() >= received
                    return {"type": "http.request", "body": chunk, "more_body": not replayed or disconnected is not None}
                if disconnected is not None:
                    part, disconnected = disconnected, None
                    return part
                return await receive()

            await self.app(scope, replay, send)


class InFlightLimitMiddleware:
    """Lets at most `limit` API requests run at once; the rest wait here, holding neither a thread nor a
    database connection. A request that waits longer than `max_wait` seconds is answered with 503.

    Without this, a burst of requests deadlocks: every worker thread waits for a database connection, while
    the requests that hold the connections wait for a free thread to finish and give them back.

    The place is freed when the response starts. By then the database session is closed, and any
    background task (sending an e-mail) runs without holding a place.
    """

    def __init__(self, app: ASGIApp, limit: int, prefix: str, max_wait: float = MAX_QUEUE_WAIT) -> None:
        self.app, self.prefix, self.max_wait = app, prefix, max_wait
        self._places = asyncio.Semaphore(limit)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or not scope["path"].startswith(self.prefix):
            await self.app(scope, receive, send)
            return
        try:
            await asyncio.wait_for(self._places.acquire(), self.max_wait)
        except TimeoutError:
            await unavailable()(scope, receive, send)
            return
        held = True

        def release() -> None:
            nonlocal held
            if held:
                held = False
                self._places.release()

        async def send_and_release(message: Message) -> None:
            if message["type"] == "http.response.start":
                release()
            await send(message)

        try:
            await self.app(scope, receive, send_and_release)
        finally:
            release()
