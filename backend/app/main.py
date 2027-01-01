"""App factory: routers under /api/v1, error handlers, middleware, and start-up that loads the
recommendation engine (model or TF-IDF fallback, stored vectors, collaborative model). Design §2.4.

Run:  uvicorn app.main:app --reload   (from backend/, with the venv active)
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import API_PREFIX, Settings, get_settings
from app.core.cookies import CLIENT_HEADER
from app.core.deps import client_ip
from app.core.errors import install_error_handlers
from app.core.limits import BodyLimitMiddleware, InFlightLimitMiddleware, RateLimitMiddleware
from app.core.logging import RequestContextMiddleware, configure_logging
from app.core.metrics import LatencyMonitor
from app.core.security import LoginThrottle
from app.core.spa import SpaFiles, SpaHeadersMiddleware
from app.db.session import MAX_DB_REQUESTS, SessionLocal, limit_statement_time
from app.db.session import engine as db_engine
from app.routers import admin, applications, auth, health, internships, meta, recruiter, students
from app.services.recommendation_service import RecommendationEngine

API_DESCRIPTION = ("API of the intern&INTERN website. The service covers India only: it lists internships located "
                   "in India, or remote internships that are open to applicants in India.")
MULTIPART_OVERHEAD = 64 * 1024  # room for the multipart boundaries and headers around the file


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    limit_statement_time(db_engine)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        configure_logging(log_format=settings.log_format)
        engine = RecommendationEngine(settings)
        with SessionLocal() as db:
            engine.start(db)
            db.commit()  # start() may store newly computed internship vectors
        app.state.engine = engine
        yield

    docs = settings.docs_enabled
    app = FastAPI(title="AI-Based Internship Recommendation System", version="1.0.0",
                  description=API_DESCRIPTION, lifespan=lifespan, openapi_url="/openapi.json",
                  docs_url="/docs" if docs else None, redoc_url="/redoc" if docs else None)
    app.state.login_throttle = LoginThrottle(settings.login_max_failures, settings.login_window_seconds)

    app.state.latency = LatencyMonitor()

    install_error_handlers(app)

    # Middleware added later runs earlier: request ID, then CORS, headers, requests per address, body size, and last
    # the queue
    app.add_middleware(InFlightLimitMiddleware, limit=MAX_DB_REQUESTS, prefix=API_PREFIX + "/")
    app.add_middleware(BodyLimitMiddleware, upload_paths=(API_PREFIX + "/students/me/resume",),
                       max_upload_body=settings.max_upload_mb * 1024 * 1024 + MULTIPART_OVERHEAD,
                       max_upload_mb=settings.max_upload_mb)
    if settings.rate_limit_per_minute:
        app.add_middleware(RateLimitMiddleware, limit=settings.rate_limit_per_minute, prefix=API_PREFIX + "/",
                           address_of=client_ip)
    if settings.frontend_dist:  # no nginx in front, so the API adds the security headers itself
        app.add_middleware(SpaHeadersMiddleware, prefixes=(API_PREFIX + "/", "/openapi.json"))
    app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_credentials=True,
                       allow_methods=["*"],
                       allow_headers=["Authorization", "Content-Type", "X-Request-ID", CLIENT_HEADER],
                       expose_headers=["X-Request-ID"])
    app.add_middleware(RequestContextMiddleware)  # added last, so it runs first and every log line has the ID

    for module in (health, meta, auth, students, internships, applications, recruiter, admin):
        app.include_router(module.router, prefix=API_PREFIX)
    if settings.frontend_dist:  # one-container hosting; last, so every API route is matched first
        app.mount("/", SpaFiles(directory=settings.resolve(settings.frontend_dist)), name="frontend")
    logging.getLogger("app").info("app created")
    return app


app = create_app()
