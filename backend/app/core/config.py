"""Settings from environment variables / the repo-root .env file (design §9.8)."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[3]
API_PREFIX = "/api/v1"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=REPO_ROOT / ".env", extra="ignore")

    database_url: str = "postgresql+psycopg://intern_rec:change-me@localhost:5432/intern_rec"
    # The website's process only (not scripts or migrations): PostgreSQL stops a statement that runs longer, and the
    # request is answered with 503. Kept below the website's own limit of 30 s (frontend/src/api/client.js).
    db_statement_timeout_seconds: int = Field(default=15, ge=1)
    log_format: Literal["text", "json"] = "text"  # json: one object per line, for a host that can search logs
    jwt_secret_key: str = Field(min_length=16)
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60
    refresh_token_days: int = 60  # mobile app only: log in again after this many days without using the app
    min_android_build: int = 1  # older app builds are asked to update

    # Resumes are kept in the database; only migration 0005 reads this folder, to copy older files in.
    upload_dir: Path = REPO_ROOT / "backend" / "uploads"
    max_upload_mb: int = 5

    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    recommender_config: Path = REPO_ROOT / "ml" / "config" / "weights.yaml"
    # "minilm" in normal use; "tfidf" forces the fallback (fast tests, or no model available)
    embedder: str = "minilm"

    # Imported postings expire this many days after the last import that saw them (no scheduler, design §9.5)
    ingest_ttl_days: int = 30

    # SYNTHETIC demo postings (scripts/seed.py) are hidden from students unless this is on. Leave it off on the
    # real site; it exists for the performance check and local demos, which use databases of their own.
    show_synthetic_postings: bool = False

    app_timezone: str = "Asia/Kolkata"
    # Folder of the built React app, if this process should serve it too (one-container hosting)
    frontend_dist: Path | None = None
    # The interactive API pages (/docs, /redoc). Unset: on, except where this process also serves the website
    # (the public one-container site).
    api_docs: bool | None = None
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]

    # Password reset (design §10.2). The link in the e-mail points at the frontend.
    frontend_base_url: str = "http://localhost:5173"
    password_reset_minutes: int = 30
    password_reset_max_per_hour: int = 3
    # E-mail. With no SMTP_HOST the message is saved as a file in mail_outbox_dir instead (development only).
    smtp_host: str | None = None
    mail_outbox_dir: Path = REPO_ROOT / "backend" / "outbox"  # used when there is no SMTP_HOST
    smtp_port: int = 587
    smtp_username: str | None = None
    smtp_password: str | None = None
    smtp_starttls: bool = True
    mail_from: str = "intern&INTERN <no-reply@localhost>"

    login_max_failures: int = 5
    login_window_seconds: int = 900
    # API requests per minute from one address, over all users behind it (a college often shares one). 0 = no limit
    rate_limit_per_minute: int = Field(default=600, ge=0)

    @field_validator("cors_origins")
    @classmethod
    def no_wildcard_origin(cls, origins: list[str]) -> list[str]:
        """Listed origins may send the login cookie, so "every site" must never be one of them."""
        if "*" in origins:
            raise ValueError("list the allowed origins; * is not accepted")
        return origins

    @field_validator("database_url")
    @classmethod
    def use_psycopg3(cls, url: str) -> str:
        """Hosts such as Neon give postgresql://... or postgres://...; SQLAlchemy needs the driver named."""
        for prefix in ("postgresql://", "postgres://"):
            if url.startswith(prefix):
                return "postgresql+psycopg://" + url[len(prefix):]
        return url

    @property
    def docs_enabled(self) -> bool:
        return self.frontend_dist is None if self.api_docs is None else self.api_docs

    @property
    def secure_cookies(self) -> bool:
        """HTTPS-only cookies, wherever the site has an https address (local development has none)."""
        return self.frontend_base_url.lower().startswith("https://")

    def resolve(self, p: Path) -> Path:
        """Relative paths in .env are relative to the repo root."""
        return p if p.is_absolute() else REPO_ROOT / p


@lru_cache
def get_settings() -> Settings:
    return Settings()
