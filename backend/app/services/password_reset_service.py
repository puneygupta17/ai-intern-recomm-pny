"""Forgot / reset password (design §10.2).

* The token is random (256 bits), shown once in the e-mail link, and stored only as a SHA-256 hash.
* It expires after PASSWORD_RESET_MINUTES and works once. Asking again voids the earlier links.
* "Forgot" answers the same way whether or not the e-mail has an account, so it cannot be used to find accounts.
* A reset ends all earlier sessions (User.password_changed_at) and clears the failed-login lock.
"""

from __future__ import annotations

import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import AppError
from app.core.security import LoginThrottle, hash_password
from app.models import PasswordResetToken, User
from app.services import session_service

FORGOT_MESSAGE = "If an account exists for that email, we have sent a link to reset the password."


class InvalidResetToken(AppError):
    status, code = 400, "INVALID_RESET_TOKEN"

    def __init__(self):
        super().__init__("This reset link is invalid or has expired. Please request a new one.")


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _now() -> datetime:
    return datetime.now(timezone.utc)


def request_reset(db: Session, settings: Settings, email: str) -> tuple[str, str] | None:
    """Create a reset token for the account and return (to, link) to be mailed, or None when nothing is sent
    (unknown e-mail, deactivated account, or too many requests in the last hour). The caller answers the same
    way in every case."""
    user = db.scalar(select(User).where(User.email == email.lower()))
    if user is None or not user.is_active:
        return None
    now = _now()
    recent = db.scalar(select(func.count()).select_from(PasswordResetToken).where(
        PasswordResetToken.user_id == user.id, PasswordResetToken.created_at > now - timedelta(hours=1)))
    if recent >= settings.password_reset_max_per_hour:
        return None
    db.execute(update(PasswordResetToken).where(PasswordResetToken.user_id == user.id,
                                                PasswordResetToken.used_at.is_(None)).values(used_at=now))
    token = secrets.token_urlsafe(32)
    db.add(PasswordResetToken(user_id=user.id, token_hash=_hash(token),
                              expires_at=now + timedelta(minutes=settings.password_reset_minutes)))
    db.flush()
    return user.email, f"{settings.frontend_base_url.rstrip('/')}/reset-password?token={token}"


def reset_password(db: Session, throttle: LoginThrottle, token: str, new_password: str) -> None:
    now = _now()
    row = db.scalar(select(PasswordResetToken).where(PasswordResetToken.token_hash == _hash(token)).with_for_update())
    if row is None or row.used_at is not None or row.expires_at <= now:
        raise InvalidResetToken()
    user = db.get(User, row.user_id)
    if user is None or not user.is_active:
        raise InvalidResetToken()
    user.password_hash = hash_password(new_password)
    user.password_changed_at = now
    db.execute(update(PasswordResetToken).where(PasswordResetToken.user_id == user.id,
                                                PasswordResetToken.used_at.is_(None)).values(used_at=now))
    db.flush()
    session_service.end_all(db, user.id)
    throttle.reset(user.email)


def email_text(link: str, minutes: int) -> tuple[str, str]:
    subject = "Reset your intern&INTERN password"
    body = (f"We received a request to reset your password.\n\nSet a new one here (the link works once and "
            f"expires in {minutes} minutes):\n\n{link}\n\nIf you did not ask for this, you can ignore this email: "
            f"your password stays the same.\n")
    return subject, body
