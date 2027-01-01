"""Serves the built React app from the API process, for hosts that run one container (design §10.2, Render).

Used only when FRONTEND_DIST is set. Under Docker Compose nginx does this job; keep these rules and headers
the same as frontend/nginx.conf.
"""

from __future__ import annotations

from starlette.datastructures import MutableHeaders
from starlette.exceptions import HTTPException
from starlette.responses import Response
from starlette.staticfiles import StaticFiles
from starlette.types import ASGIApp, Message, Receive, Scope, Send

SECURITY_HEADERS = {
    "Content-Security-Policy": (
        "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; "
        "connect-src 'self'; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'"),
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "same-origin",
    "X-Frame-Options": "DENY",
    "Strict-Transport-Security": "max-age=31536000",  # browsers ignore it over plain http
}


class SpaHeadersMiddleware:
    """Adds SECURITY_HEADERS to API responses too, as nginx does with `always`. /docs is left out: the
    Content-Security-Policy would block the Swagger page."""

    def __init__(self, app: ASGIApp, prefixes: tuple[str, ...]) -> None:
        self.app, self.prefixes = app, prefixes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or not scope["path"].startswith(self.prefixes):
            await self.app(scope, receive, send)
            return

        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                MutableHeaders(scope=message).update(SECURITY_HEADERS)
            await send(message)

        await self.app(scope, receive, send_with_headers)


class SpaFiles(StaticFiles):
    """Static files, with index.html for every other path (/recommendations, /admin, ...: client-side routes)."""

    async def get_response(self, path: str, scope: Scope) -> Response:
        if path.split("/")[0] == "api":  # an unknown API address is a JSON 404, never a web page
            raise HTTPException(status_code=404)
        try:
            response = await super().get_response(path, scope)
        except HTTPException as exc:
            if exc.status_code != 404 or path.startswith("assets/"):
                raise
            response = await super().get_response("index.html", scope)
        response.headers.update(SECURITY_HEADERS)
        # Build assets have a hash in their name and never change; everything else is checked on each visit
        response.headers["Cache-Control"] = "public, max-age=31536000" if path.startswith("assets/") else "no-cache"
        return response
