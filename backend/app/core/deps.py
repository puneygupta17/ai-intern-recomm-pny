"""FastAPI dependencies: database session, current user, role checks (design §6.1, §9.1)."""

from __future__ import annotations

import ipaddress
import os
from datetime import date
from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.clock import today
from app.core.cookies import session_token
from app.core.errors import Forbidden, Unauthenticated
from app.core.security import LoginThrottle, decode_access_token
from app.db.session import get_db
from app.models import User
from app.services.recommendation_service import RecommendationEngine

_bearer = HTTPBearer(auto_error=False)

# scope="function": commit/rollback runs when the endpoint returns, BEFORE the response is sent. With the
# default ("request") scope a failed commit would still have returned 200 (checked on FastAPI 0.165).
# Endpoints therefore build their response objects themselves, while the session is open.
DB = Annotated[Session, Depends(get_db, scope="function")]


# Which header holds the visitor's address. Only a header that a proxy in front of us sets itself may be named:
# on Render, Cloudflare overwrites CF-Connecting-IP (a client's own value never arrives; X-Forwarded-For keeps
# whatever the client sent). Behind our nginx, set CLIENT_IP_HEADER=x-forwarded-for: nginx appends the address.
CLIENT_IP_HEADER = os.environ.get(
    "CLIENT_IP_HEADER", "cf-connecting-ip" if os.environ.get("RENDER") == "true" else "")


def client_ip(request: Request) -> str:
    """The visitor's address for rate limits; an IPv6 address counts as its /64 network. Empty for this machine
    or an unreadable address, which are not limited by address."""
    candidates = []
    if CLIENT_IP_HEADER:
        candidates.append(request.headers.get(CLIENT_IP_HEADER, "").split(",")[-1])  # the last entry is the proxy's
    if request.client is not None:
        candidates.append(request.client.host)
    for value in candidates:
        try:
            address = ipaddress.ip_address(value.strip())
        except ValueError:
            continue
        if address.is_loopback:
            return ""
        if address.version == 6:
            return str(ipaddress.ip_network(f"{address}/64", strict=False))
        return str(address)
    return ""


def get_today() -> date:
    """'Today' in APP_TIMEZONE; tests override this dependency to fix the date."""
    return today()


def get_current_user(request: Request, db: DB,
                     creds: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)]) -> User:
    """The token comes from the Authorization header (mobile app) or the login cookie (website).

    Re-reads the user on every request, so a deactivated account is rejected at once (FR-A-04)."""
    token = creds.credentials if creds else session_token(request)
    if not token:
        raise Unauthenticated("Please log in.")
    claims = decode_access_token(token)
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
    # A password reset or a deactivation ends every session opened before it ("iat" is in seconds, with a fraction)
    if user.password_changed_at is not None and claims.get("iat", 0) < user.password_changed_at.timestamp():
        raise Unauthenticated("Your session has ended. Please log in again.")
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


def get_login_throttle(request: Request):
    return request.app.state.login_throttle


ClientIP = Annotated[str, Depends(client_ip)]
Today = Annotated[date, Depends(get_today)]
Engine = Annotated[RecommendationEngine, Depends(get_engine)]
Throttle = Annotated[LoginThrottle, Depends(get_login_throttle)]
