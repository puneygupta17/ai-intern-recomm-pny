"""The website's login cookie (design §9.1). The mobile app does not use it: it sends a bearer token.

Page scripts cannot read the cookie (HttpOnly), so an injected script cannot steal the session.

A browser attaches cookies by itself, so another site could try to send requests in the user's name (CSRF).
Two things stop that: SameSite=Strict, and the rule that the cookie only counts on a request with the header
"X-Client: web". Another site cannot add that header without permission from our CORS settings.
"""

from __future__ import annotations

from fastapi import Request, Response

from app.core.config import get_settings

SESSION_COOKIE = "irs_session"
COOKIE_PATH = "/api/v1"  # sent to the API only, not with every page and image
CLIENT_HEADER = "X-Client"


def from_website(request: Request) -> bool:
    return request.headers.get(CLIENT_HEADER) == "web"


def session_token(request: Request) -> str | None:
    return request.cookies.get(SESSION_COOKIE) if from_website(request) else None


def set_session(response: Response, token: str, max_age: int) -> None:
    response.set_cookie(SESSION_COOKIE, token, max_age=max_age, path=COOKIE_PATH, httponly=True,
                        secure=get_settings().secure_cookies, samesite="strict")


def clear_session(response: Response) -> None:
    response.delete_cookie(SESSION_COOKIE, path=COOKIE_PATH, httponly=True,
                           secure=get_settings().secure_cookies, samesite="strict")
