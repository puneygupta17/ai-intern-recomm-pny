"""GET /health (NFR-19: reports whether the embedding model or the TF-IDF fallback is in use)."""

from fastapi import APIRouter
from sqlalchemy import text

from app.core.deps import DB, Engine

router = APIRouter(tags=["health"])


@router.get("/health")
def health(db: DB, engine: Engine) -> dict:
    try:
        db.execute(text("SELECT 1"))
        db_status = "ok"
    except Exception:
        db_status = "unavailable"
    return {"status": "ok" if db_status == "ok" else "degraded", "db": db_status, "model": engine.embedder_label}
