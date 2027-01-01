"""Renewable sessions for the mobile app (mobile design §4).

* The token is random (256 bits) and stored only as a SHA-256 hash.
* Each token works once: a refresh returns a new one. The tokens of one login form a "session".
* If a used token comes back, someone else may hold a copy, so the whole session is ended. The exception is a
  short grace period: a phone that lost the answer on a bad connection may ask again. The token from the lost
  answer is then retired, so a session has one live token, and presenting the retired one ends the session.
* A password reset ends every session. A deactivated account cannot refresh.
"""

from __future__ import annotations

import hashlib
import secrets
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import Forbidden, Unauthenticated
from app.core.security import create_access_token
from app.models import RefreshToken, User
from app.schemas.common import user_out

REUSE_GRACE = timedelta(seconds=60)
SUPERSEDED = datetime(1970, 1, 1, tzinfo=timezone.utc)  # "used long ago": presenting it again ends the session


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _expired() -> Unauthenticated:
    return Unauthenticated("Your session has expired. Please log in again.")


def lock_user(db: Session, user_id: int) -> User | None:
    """Every change to a user's sessions first locks the user row, so changes happen one after another. Without it,
    a refresh running at the same moment as a logout or password reset could add a token that survives it."""
    return db.scalar(select(User).where(User.id == user_id).with_for_update(key_share=True)
                     .execution_options(populate_existing=True))


def _issue(db: Session, user_id: int, session_id: str) -> str:
    """Also clears the user's expired tokens, as there is no scheduler."""
    db.execute(delete(RefreshToken).where(RefreshToken.user_id == user_id, RefreshToken.expires_at <= _now()))
    token = secrets.token_urlsafe(32)
    db.add(RefreshToken(user_id=user_id, session_id=session_id, token_hash=_hash(token),
                        expires_at=_now() + timedelta(days=get_settings().refresh_token_days)))
    db.flush()
    return token


def start(db: Session, user: User) -> str:
    """A new session at login."""
    checked_password = user.password_hash
    current = lock_user(db, user.id)
    if current is None or current.password_hash != checked_password:  # reset while this login was running
        raise _expired()
    return _issue(db, user.id, str(uuid.uuid4()))


def refresh(db: Session, token: str) -> dict:
    now = _now()
    find = select(RefreshToken).where(RefreshToken.token_hash == _hash(token))
    row = db.scalar(find)
    if row is None:
        raise _expired()
    user = lock_user(db, row.user_id)
    row = db.scalar(find.execution_options(populate_existing=True))  # it may have changed while we waited
    if user is None or row is None or row.expires_at <= now:
        raise _expired()
    if row.used_at is not None and now - row.used_at > REUSE_GRACE:
        end(db, token)
        db.commit()  # the error below rolls the request back, but the session must stay ended
        raise _expired()
    if not user.is_active:
        raise Forbidden("This account has been deactivated.", code="ACCOUNT_DEACTIVATED")
    if row.used_at is not None:  # a retry: retire the token whose answer was lost, so the session cannot fork
        db.execute(update(RefreshToken).where(RefreshToken.session_id == row.session_id,
                                              RefreshToken.used_at.is_(None)).values(used_at=SUPERSEDED))
    row.used_at = row.used_at or now
    new_token = _issue(db, user.id, row.session_id)
    access, expires_in = create_access_token(user.id, user.role)
    return {"access_token": access, "token_type": "bearer", "expires_in": expires_in, "user": user_out(user),
            "refresh_token": new_token}


def end(db: Session, token: str) -> None:
    """Log out: delete every token of this session. An unknown token is not an error."""
    row = db.execute(select(RefreshToken.user_id, RefreshToken.session_id)
                     .where(RefreshToken.token_hash == _hash(token))).first()
    if row is not None:
        lock_user(db, row.user_id)
        db.execute(delete(RefreshToken).where(RefreshToken.session_id == row.session_id))


def end_all(db: Session, user_id: int) -> None:
    """The caller must have flushed its own changes to the user: the lock re-reads the row."""
    lock_user(db, user_id)
    db.execute(delete(RefreshToken).where(RefreshToken.user_id == user_id))
