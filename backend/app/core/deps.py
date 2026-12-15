"""FastAPI dependencies: database session, current user, role checks (design §6.1, §9.1)."""

from __future__ import annotations

from datetime import date
from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.clock import today
from app.core.errors import Forbidden, Unauthenticated
from app.core.security import LoginThrottle, decode_access_token
from app.db.session import get_db
from app.models import User
from app.services.recommendation_service import RecommendationEngine
from app.storage.resume_store import ResumeStore

_bearer = HTTPBearer(auto_error=False)

# scope="function": commit/rollback runs when the endpoint returns, BEFORE the response is sent. With the
# default ("request") scope a failed commit would still have returned 200 (checked on FastAPI 0.165).
# Endpoints therefore build their response objects themselves, while the session is open.
DB = Annotated[Session, Depends(get_db, scope="function")]


def get_today() -> date:
    """'Today' in APP_TIMEZONE; tests override this dependency to fix the date."""
    return today()


def get_current_user(db: DB, creds: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)]) -> User:
    """Re-reads the user on every request, so a deactivated account is rejected at once (FR-A-04)."""
    if creds is None:
        raise Unauthenticated("Please log in.")
    claims = decode_access_token(creds.credentials)
    if claims is None:
        raise Unauthenticated("Your session is invalid or has expired. Please log in again.")
    try:
        user = db.get(User, int(claims["sub"]))
    except (TypeError, ValueError):
        user = None
    if user is None:
        raise Unauthenticated("Your session is invalid or has expired. Please log in again.")
    if not user.is_active:
        raise Forbidden("This account has been deactivated.", code="ACCOUNT_DEACTIVATED")
    # A password reset ends every session that was opened before it (tokens carry whole-second "iat")
    if user.password_changed_at is not None and claims.get("iat", 0) < int(user.password_changed_at.timestamp()):
        raise Unauthenticated("Your password was changed. Please log in again.")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_role(*roles: str):
    def check(user: CurrentUser) -> User:
        if user.role not in roles:
            raise Forbidden("You do not have permission to do this.")
        return user
    return check


def require_approved_recruiter(user: Annotated[User, Depends(require_role("recruiter"))]) -> User:
    if user.recruiter_profile is None or user.recruiter_profile.approval_status != "approved":
        raise Forbidden("Your recruiter account is waiting for admin approval.", code="RECRUITER_NOT_APPROVED")
    return user


Student = Annotated[User, Depends(require_role("student"))]
Recruiter = Annotated[User, Depends(require_role("recruiter"))]
ApprovedRecruiter = Annotated[User, Depends(require_approved_recruiter)]
Admin = Annotated[User, Depends(require_role("admin"))]


def get_engine(request: Request) -> RecommendationEngine:
    """The recommendation engine created at start-up (app.state.engine)."""
    return request.app.state.engine


def get_resume_store(request: Request):
    return request.app.state.resume_store


def get_login_throttle(request: Request):
    return request.app.state.login_throttle


Today = Annotated[date, Depends(get_today)]
Engine = Annotated[RecommendationEngine, Depends(get_engine)]
Store = Annotated[ResumeStore, Depends(get_resume_store)]
Throttle = Annotated[LoginThrottle, Depends(get_login_throttle)]
