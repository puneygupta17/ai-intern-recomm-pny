"""Permanent account deletion (FR-S-17, NFR-12, OI-2: hard delete, applications included)."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.core.security import verify_password
from app.models import User
from app.services.auth_service import InvalidCredentials


def delete_student_account(db: Session, user: User, password: str) -> None:
    if not verify_password(password, user.password_hash):
        raise InvalidCredentials()
    # ON DELETE CASCADE removes the profile, skills, preferences, resume and its file, applications (and their
    # history), saved items, interactions and recommendation logs (design §5.6).
    db.delete(user)
