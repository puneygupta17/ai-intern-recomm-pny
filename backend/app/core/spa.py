"""Serves the built React app from the API process, for hosts that run one container (design §10.2, Render).

Used only when FRONTEND_DIST is set. Under Docker Compose nginx does this job; keep these rules and headers
the same as frontend/nginx.conf.
"""

from __future__ import annotations

from starlette.exceptions import HTTPException
from starlette.responses import Response
from starlette.staticfiles import StaticFiles
from starlette.types import Scope

SECURITY_HEADERS = {
    "Content-Security-Policy": (
        "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; "
        "connect-src 'self'; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'"),
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "same-origin",
    "X-Frame-Options": "DENY",
}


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
