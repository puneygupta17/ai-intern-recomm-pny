"""Settings from environment variables / the repo-root .env file (design §9.8)."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=REPO_ROOT / ".env", extra="ignore")

    database_url: str = "postgresql+psycopg://intern_rec:change-me@localhost:5432/intern_rec"
    jwt_secret_key: str = Field(min_length=16)
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60

    upload_dir: Path = REPO_ROOT / "backend" / "uploads"
    max_upload_mb: int = 5

    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    recommender_config: Path = REPO_ROOT / "ml" / "config" / "weights.yaml"
    # "minilm" in normal use; "tfidf" forces the fallback (fast tests, or no model available)
    embedder: str = "minilm"

    # Imported postings expire this many days after the last import that saw them (no scheduler, design §9.5)
    ingest_ttl_days: int = 30

    app_timezone: str = "Asia/Kolkata"
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]

    login_max_failures: int = 5
    login_window_seconds: int = 900

    def resolve(self, p: Path) -> Path:
        """Relative paths in .env are relative to the repo root."""
        return p if p.is_absolute() else REPO_ROOT / p


@lru_cache
def get_settings() -> Settings:
    return Settings()
