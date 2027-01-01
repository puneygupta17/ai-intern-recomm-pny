"""Permanent account deletion (FR-S-17, NFR-12, OI-2: hard delete, applications included)."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import RateLimited
from app.core.security import LoginThrottle, verify_password
from app.models import User
from app.services.auth_service import InvalidCredentials


# Wrong passwords here are limited like logins (NFR-09), so a stolen session cannot be used to guess the password.
_password_checks = LoginThrottle(get_settings().login_max_failures, get_settings().login_window_seconds)


def delete_student_account(db: Session, user: User, password: str) -> None:
    key = f"{user.id}:{user.created_at.isoformat()}"  # the creation time tells apart a reused id
    if not _password_checks.reserve(key):
        raise RateLimited("Too many wrong passwords. Please wait 15 minutes and try again.")
    db.commit()  # give the database connection back while the password is checked (it may have to queue)
    if not verify_password(password, user.password_hash):
        raise InvalidCredentials()
    _password_checks.reset(key)
    # ON DELETE CASCADE removes the profile, skills, preferences, resume and its file, applications (and their
    # history), saved items, interactions and recommendation logs (design §5.6).
    db.delete(user)
