"""Engine and the per-request session (one transaction per request, design §9.6)."""

from __future__ import annotations

import logging
import time
from typing import Callable, Iterator

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings
from app.core.logging import db_time_var

log = logging.getLogger("app.db")

POOL_SIZE = 5
MAX_OVERFLOW = 10
# API requests allowed to run at once (app/core/limits.py). Kept below the pool's 15 connections, because a
# request now and then opens a second session (skill_service).
MAX_DB_REQUESTS = POOL_SIZE + MAX_OVERFLOW - 3

CONNECT_TIMEOUT = 10  # seconds to open a connection; a sleeping Neon database needs a few
POOL_TIMEOUT = 10  # seconds to wait for a free connection

# hide_parameters: a database error in the log never quotes the values (e-mail addresses, password hashes)
engine = create_engine(get_settings().database_url, pool_pre_ping=True, pool_size=POOL_SIZE,
                       max_overflow=MAX_OVERFLOW, pool_timeout=POOL_TIMEOUT, hide_parameters=True,
                       connect_args={"connect_timeout": CONNECT_TIMEOUT})
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


# ----------------------------------------------------------------------------- time limit and time spent
def _set_statement_timeout(connection, _record) -> None:
    with connection.cursor() as cursor:
        cursor.execute("SELECT set_config('statement_timeout', %s, false)",
                       (f"{get_settings().db_statement_timeout_seconds}s",))
    connection.commit()  # a rollback would undo the setting


def limit_statement_time(target: Engine) -> None:
    """Called by the web app only: an import, a migration or a clean-up script may need longer."""
    if not event.contains(target, "connect", _set_statement_timeout):
        event.listen(target, "connect", _set_statement_timeout)


@event.listens_for(engine, "before_cursor_execute")
def _start_timer(conn, *_args) -> None:
    conn.info["started"] = time.perf_counter()


@event.listens_for(engine, "after_cursor_execute")
def _add_time(conn, *_args) -> None:
    spent = db_time_var.get()
    if spent is not None:  # inside a request
        spent[0] += 1
        spent[1] += (time.perf_counter() - conn.info["started"]) * 1000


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
