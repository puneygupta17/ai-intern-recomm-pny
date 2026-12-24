"""Registration and login (FR-S-01, FR-S-02, FR-R-01, FR-R-02, BR-07; sequence §4.1)."""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import AppError, Conflict, Forbidden, RateLimited
from app.core.security import DUMMY_HASH, LoginThrottle, create_access_token, hash_password, verify_password
from app.models import Company, RecruiterProfile, StudentProfile, User
from app.schemas.auth import RegisterIn
from app.schemas.common import user_out
from app.services import session_service


class InvalidCredentials(AppError):
    status, code = 401, "INVALID_CREDENTIALS"

    def __init__(self):
        super().__init__("Incorrect email or password.")  # one message: never say which field was wrong


def register(db: Session, data: RegisterIn) -> User:
    email = data.email.lower()
    if db.scalar(select(User.id).where(User.email == email)) is not None:
        raise Conflict("An account with this email already exists.", code="EMAIL_EXISTS")
    # data.role can only be "student" or "recruiter": the schema rejects "admin" (BR-07)
    user = User(email=email, password_hash=hash_password(data.password), full_name=data.full_name.strip(),
                role=data.role)
    if data.role == "student":
        user.student_profile = StudentProfile()
    else:
        name = data.company.name.strip()
        # Recruiters of the same company share one company row; the admin approves each recruiter (FR-A-02).
        company = db.scalar(select(Company).where(func.lower(Company.name) == name.lower()))
        if company is None:
            company = Company(name=name, website=str(data.company.website) if data.company.website else None,
                              description=data.company.description)
        user.recruiter_profile = RecruiterProfile(company=company, job_title=data.job_title)
    db.add(user)
    db.flush()
    return user


def login(db: Session, throttle: LoginThrottle, email: str, password: str,
          remember: bool = False) -> dict:
    email = email.lower()
    if throttle.is_blocked(email):
        raise RateLimited("Too many failed login attempts. Please wait 15 minutes and try again.")
    user = db.scalar(select(User).where(User.email == email))
    if user is None:
        verify_password(password, DUMMY_HASH)  # same work as a real check, so timing doesn't reveal the email
        throttle.record_failure(email)
        raise InvalidCredentials()
    if not verify_password(password, user.password_hash):
        throttle.record_failure(email)
        raise InvalidCredentials()
    if not user.is_active:
        raise Forbidden("This account has been deactivated.", code="ACCOUNT_DEACTIVATED")
    throttle.reset(email)
    token, expires_in = create_access_token(user.id, user.role)
    return {"access_token": token, "token_type": "bearer", "expires_in": expires_in, "user": user_out(user),
            "refresh_token": session_service.start(db, user) if remember else None}
