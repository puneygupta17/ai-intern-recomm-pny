"""HTTP API and static page of the QA dashboard (contract: qa/CONTRACT.md).

The server can start programs on this machine, so it only answers requests addressed to 127.0.0.1 or localhost
(this stops DNS rebinding), and a POST needs a custom header, which another website cannot send without CORS.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from pathlib import Path
from typing import Annotated, Any

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from starlette.exceptions import HTTPException as StarletteHTTPException

QA = Path(__file__).resolve().parents[1]
REPO = QA.parent
SCREENSHOT_NAME = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.\-]*\.png")
CODES = {403: "FORBIDDEN", 404: "NOT_FOUND", 405: "METHOD_NOT_ALLOWED", 422: "VALIDATION_ERROR"}
SECURITY_HEADERS = {
    "Content-Security-Policy": "default-src 'self'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'; "
                               "object-src 'none'",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
}


class SuiteList(BaseModel):
    """Body of the POST requests; an empty list means every suite."""

    suites: list[str] = []


def error(status: int, message: str) -> JSONResponse:
    """The error shape of the contract."""
    return JSONResponse({"error": {"code": CODES.get(status, "ERROR"), "message": message}}, status)


def create_app(runner: Any, suites: list[dict], with_results: Callable[[dict[str, dict]], list[dict]],
               port: int = 8090, web_dir: Path = QA / "web",
               screenshots_dir: Path = REPO / "reports" / "qa" / "screenshots",
               open_items_file: Path = REPO / "tests" / "open_items.json") -> FastAPI:
    """Build the dashboard app. The arguments let the tests pass a fake runner and temporary folders."""
    app = FastAPI(title="QA dashboard", docs_url=None, redoc_url=None, openapi_url=None)
    suite_ids = [suite["id"] for suite in suites]
    allowed_hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}

    def known(suite_id: str) -> str:
        if suite_id not in suite_ids:
            raise HTTPException(404, "Unknown suite")
        return suite_id

    def chosen(body: SuiteList) -> list[str]:
        unknown = [suite_id for suite_id in body.suites if suite_id not in suite_ids]
        if unknown:
            raise HTTPException(422, "Unknown suite: " + ", ".join(unknown))
        return body.suites or suite_ids

    @app.middleware("http")
    async def protect(request: Request, call_next: Callable) -> Response:
        if request.headers.get("host", "").lower() not in allowed_hosts:
            response: Response = error(403, "This dashboard only answers on 127.0.0.1 and localhost")
        elif request.method == "POST" and request.headers.get("x-qa-dashboard") != "1":
            response = error(403, "The X-QA-Dashboard header is missing")
        else:
            response = await call_next(request)
        response.headers.update(SECURITY_HEADERS)
        is_api = request.url.path.startswith("/api/")
        response.headers["Cache-Control"] = "no-store" if is_api else "no-cache"
        return response

    @app.exception_handler(StarletteHTTPException)
    async def http_error(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        return error(exc.status_code, str(exc.detail))

    @app.exception_handler(RequestValidationError)
    async def invalid_request(_: Request, exc: RequestValidationError) -> JSONResponse:
        return error(422, "; ".join(f"{e['loc'][-1]}: {e['msg']}" for e in exc.errors()))

    @app.get("/api/overview")
    def overview() -> dict:
        results = runner.results()
        rows = []
        for suite in suites:
            result = results.get(suite["id"])
            if result is not None:
                result = {key: value for key, value in result.items() if key != "tests"}
            rows.append({**suite, "result": result})
        return {"suites": rows, "state": runner.state()}

    @app.get("/api/state")
    def state() -> dict:
        return runner.state()

    @app.get("/api/results/{suite_id}")
    def result(suite_id: str) -> dict:
        found = runner.results().get(known(suite_id))
        if found is None:
            raise HTTPException(404, "This suite has no result yet")
        return found

    @app.get("/api/logs/{suite_id}")
    def log(suite_id: str, offset: Annotated[int, Query(ge=0)] = 0) -> dict:
        return runner.log(known(suite_id), offset)

    @app.get("/api/history")
    def history() -> dict:
        return {"items": runner.history()}

    @app.get("/api/testcases")
    def testcases() -> dict:
        return {"items": with_results(runner.results())}

    @app.get("/api/open-items")
    def open_items() -> dict:
        return {"items": json.loads(open_items_file.read_text(encoding="utf-8"))}

    @app.get("/api/screenshots/{name}")
    def screenshot(name: str) -> FileResponse:
        path = screenshots_dir / name
        if not SCREENSHOT_NAME.fullmatch(name) or path.is_symlink() or not path.is_file():
            raise HTTPException(404, "No such screenshot")
        return FileResponse(path, media_type="image/png")

    @app.post("/api/run", status_code=202)
    def run(body: SuiteList) -> dict:
        runner.start(chosen(body))
        return runner.state()

    @app.post("/api/cancel", status_code=202)
    def cancel(body: SuiteList) -> dict:
        runner.cancel(chosen(body))
        return runner.state()

    # Last, so that it does not hide the API routes.
    app.mount("/", StaticFiles(directory=web_dir, html=True, check_dir=False), name="web")
    return app
