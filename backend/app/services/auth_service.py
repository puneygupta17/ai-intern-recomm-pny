"""Registration and login (FR-S-01, FR-S-02, FR-R-01, FR-R-02, BR-07; sequence §4.1)."""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import AppError, Conflict, Forbidden, RateLimited
from app.core.security import (DUMMY_HASH, LoginThrottle, create_access_token, hash_password, needs_rehash,
                               verify_password)
from app.models import Company, RecruiterProfile, StudentProfile, User
from app.schemas.auth import RegisterIn
from app.schemas.common import user_out
from app.services import session_service


class InvalidCredentials(AppError):
    status, code = 401, "INVALID_CREDENTIALS"

    def __init__(self):
        super().__init__("Incorrect email or password.")  # one message: never say which field was wrong


def _email_exists() -> Conflict:
    return Conflict("An account with this email already exists.", code="EMAIL_EXISTS")


def register(db: Session, data: RegisterIn) -> User:
    email = data.email.lower()
    if db.scalar(select(User.id).where(User.email == email)) is not None:
        raise _email_exists()
    db.commit()  # give the database connection back while the password is hashed (it may have to queue)
    # data.role can only be "student" or "recruiter": the schema rejects "admin" (BR-07)
    user = User(email=email, password_hash=hash_password(data.password), full_name=data.full_name.strip(),
                role=data.role)
    if data.role == "student":
        user.student_profile = StudentProfile()
    else:
        name = data.company.name.strip()
        # Recruiters of the same company share one company row; the admin approves each recruiter (FR-A-02).
        # The lock makes two registrations for a new company take turns, so the second one finds its row.
        db.execute(select(func.pg_advisory_xact_lock(func.hashtext(name.lower()))))
        company = db.scalar(select(Company).where(func.lower(Company.name) == name.lower()))
        if company is None:
            company = Company(name=name, website=str(data.company.website) if data.company.website else None,
                              description=data.company.description)
        user.recruiter_profile = RecruiterProfile(company=company, job_title=data.job_title)
    db.add(user)
    try:
        db.flush()
    except IntegrityError as exc:  # the same email registered a moment ago (double submit)
        if getattr(exc.orig.diag, "constraint_name", None) == "uq_users_email":
            raise _email_exists() from exc
        raise
    return user


def login(db: Session, throttle: LoginThrottle, email: str, password: str,
          remember: bool = False, ip: str = "") -> dict:
    email = email.lower()
    if not throttle.reserve(email, ip):  # counted now, so parallel guesses cannot pass the limit
        raise RateLimited("Too many failed login attempts. Please wait 15 minutes and try again.")
    user = db.scalar(select(User).where(User.email == email))
    db.commit()  # give the database connection back while the password is checked (it may have to queue)
    checked_hash = DUMMY_HASH if user is None else user.password_hash  # same work for an unknown email (timing)
    if not verify_password(password, checked_hash) or user is None:
        raise InvalidCredentials()
    new_hash = hash_password(password) if needs_rehash(checked_hash) else None
    # Lock the user until the token is issued. A password reset either finished first (the hash differs now) or
    # waits, and then rejects this token because it is older than password_changed_at.
    user = session_service.lock_user(db, user.id)
    if user is None or (user.password_hash != checked_hash and not verify_password(password, user.password_hash)):
        raise InvalidCredentials()
    throttle.succeeded(email, ip)
    if not user.is_active:
        raise Forbidden("This account has been deactivated.", code="ACCOUNT_DEACTIVATED")
    if new_hash is not None and user.password_hash == checked_hash:
        user.password_hash = new_hash  # move an old hash to the current parameters
        db.flush()
    token, expires_in = create_access_token(user.id, user.role)
    return {"access_token": token, "token_type": "bearer", "expires_in": expires_in, "user": user_out(user),
            "refresh_token": session_service.start(db, user) if remember else None}
