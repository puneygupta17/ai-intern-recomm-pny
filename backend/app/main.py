"""App factory: routers under /api/v1, error handlers, middleware, and start-up that loads the
recommendation engine (model or TF-IDF fallback, stored vectors, collaborative model). Design §2.4.

Run:  uvicorn app.main:app --reload   (from backend/, with the venv active)
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import Settings, get_settings
from app.core.errors import FileTooLarge, json_error, install_error_handlers
from app.core.logging import RequestContextMiddleware, configure_logging
from app.core.security import LoginThrottle
from app.core.spa import SpaFiles
from app.db.session import SessionLocal
from app.routers import admin, applications, auth, health, internships, meta, recruiter, students
from app.services.recommendation_service import RecommendationEngine

API_PREFIX = "/api/v1"
API_DESCRIPTION = ("API of the intern&INTERN website. The service covers India only: it lists internships located "
                   "in India, or remote internships that are open to applicants in India.")
MULTIPART_OVERHEAD = 64 * 1024  # room for the multipart boundaries and headers around the file


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        configure_logging()
        engine = RecommendationEngine(settings)
        with SessionLocal() as db:
            engine.start(db)
            db.commit()  # start() may store newly computed internship vectors
        app.state.engine = engine
        yield

    app = FastAPI(title="AI-Based Internship Recommendation System", version="1.0.0",
                  description=API_DESCRIPTION, lifespan=lifespan, docs_url="/docs", openapi_url="/openapi.json")
    app.state.login_throttle = LoginThrottle(settings.login_max_failures, settings.login_window_seconds)

    install_error_handlers(app)

    max_body = settings.max_upload_mb * 1024 * 1024 + MULTIPART_OVERHEAD

    @app.middleware("http")
    async def limit_body_size(request: Request, call_next):
        """Refuse an oversized upload from its Content-Length header, before the body is read. The resume
        service checks the real size again while reading, for clients that send no length."""
        length = request.headers.get("content-length")
        if length is not None and length.isdigit() and int(length) > max_body:
            exc = FileTooLarge(f"The file is larger than {settings.max_upload_mb} MB.")
            return json_error(exc.status, exc.code, exc.message, None, request)
        return await call_next(request)

    app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_credentials=False,
                       allow_methods=["*"], allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
                       expose_headers=["X-Request-ID"])
    app.add_middleware(RequestContextMiddleware)  # added last, so it runs first and every log line has the ID

    for module in (health, meta, auth, students, internships, applications, recruiter, admin):
        app.include_router(module.router, prefix=API_PREFIX)
    if settings.frontend_dist:  # one-container hosting; last, so every API route is matched first
        app.mount("/", SpaFiles(directory=settings.resolve(settings.frontend_dist)), name="frontend")
    logging.getLogger("app").info("app created")
    return app


app = create_app()
