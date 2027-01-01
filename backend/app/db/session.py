"""Engine and the per-request session (one transaction per request, design §9.6)."""

from __future__ import annotations

import logging
from typing import Callable, Iterator

from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings

log = logging.getLogger("app.db")

POOL_SIZE = 5
MAX_OVERFLOW = 10
# API requests allowed to run at once (app/core/limits.py). Kept below the pool's 15 connections, because a
# request now and then opens a second session (skill_service).
MAX_DB_REQUESTS = POOL_SIZE + MAX_OVERFLOW - 3

engine = create_engine(get_settings().database_url, pool_pre_ping=True, pool_size=POOL_SIZE,
                       max_overflow=MAX_OVERFLOW)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db() -> Iterator[Session]:
    """Commit if the request succeeds, roll back on any exception."""
    db = SessionLocal()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


# ----------------------------------------------------------------------------- after-commit work
# For effects outside the database (refreshing the in-memory recommender): they run only once the
# transaction is committed, and are dropped if it is rolled back.
def after_commit(db: Session, fn: Callable[[], None]) -> None:
    db.info.setdefault("after_commit", []).append(fn)


# SQLAlchemy also fires these events when a SAVEPOINT (begin_nested) is released or rolled back; only the
# outermost transaction decides whether the change is kept, so nested ones are ignored.
@event.listens_for(Session, "after_commit")
def _on_commit(db: Session) -> None:
    if db.in_nested_transaction():
        return
    for fn in db.info.pop("after_commit", []):
        try:
            fn()
        except Exception:  # a failed callback must never turn a finished request into an error
            log.exception("post-transaction callback failed")


@event.listens_for(Session, "after_rollback")
def _on_rollback(db: Session) -> None:
    if not db.in_nested_transaction():
        db.info.pop("after_commit", None)
