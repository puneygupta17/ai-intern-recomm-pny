"""Engine and the per-request session (one transaction per request, design §9.6)."""

from __future__ import annotations

import logging
from typing import Callable, Iterator

from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings

log = logging.getLogger("app.db")

engine = create_engine(get_settings().database_url, pool_pre_ping=True)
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


# ----------------------------------------------------------------------------- file side effects
# Files are not part of the database transaction. Services register what to do with a file once the
# transaction's outcome is known: delete the OLD file after a commit, delete the NEW file after a rollback.
def after_commit(db: Session, fn: Callable[[], None]) -> None:
    db.info.setdefault("after_commit", []).append(fn)


def after_rollback(db: Session, fn: Callable[[], None]) -> None:
    db.info.setdefault("after_rollback", []).append(fn)


def _run(db: Session, key: str) -> None:
    callbacks = db.info.pop(key, [])
    db.info.pop("after_rollback" if key == "after_commit" else "after_commit", None)
    for fn in callbacks:
        try:
            fn()
        except Exception:  # a failed file clean-up must never turn a finished request into an error
            log.exception("post-transaction callback failed")


# SQLAlchemy also fires these events when a SAVEPOINT (begin_nested) is released or rolled back; only the
# outermost transaction decides whether the change is kept, so nested ones are ignored.
@event.listens_for(Session, "after_commit")
def _on_commit(db: Session) -> None:
    if not db.in_nested_transaction():
        _run(db, "after_commit")


@event.listens_for(Session, "after_rollback")
def _on_rollback(db: Session) -> None:
    if not db.in_nested_transaction():
        _run(db, "after_rollback")
