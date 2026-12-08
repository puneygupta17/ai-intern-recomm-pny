"""Permanent account deletion (FR-S-17, NFR-12, OI-2: hard delete, applications included)."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import verify_password
from app.db.session import after_commit
from app.models import Resume, User
from app.services.auth_service import InvalidCredentials
from app.storage.resume_store import ResumeStore


def delete_student_account(db: Session, user: User, password: str, store: ResumeStore) -> None:
    if not verify_password(password, user.password_hash):
        raise InvalidCredentials()
    stored = db.scalar(select(Resume.stored_filename).where(Resume.student_id == user.id))
    # ON DELETE CASCADE removes the profile, skills, preferences, resume row, applications (and their
    # history), saved items, interactions and recommendation logs (design §5.6).
    db.delete(user)
    if stored:
        after_commit(db, lambda: store.delete(stored))  # the file goes only if the deletion is committed
