"""POST /auth/register, /auth/login, /auth/refresh, /auth/logout, /auth/forgot-password, /auth/reset-password, GET /auth/me.

The website (header X-Client: web) keeps its session in an HttpOnly cookie; the mobile app gets tokens in the
response body and renews them with /auth/refresh (design §9.1)."""

from fastapi import APIRouter, BackgroundTasks, Request, Response

from app.core.config import get_settings
from app.core.cookies import clear_session, from_website, set_session
from app.core.deps import DB, ClientIP, CurrentUser, Throttle
from app.core.errors import RateLimited
from app.core.mailer import send_email
from app.core.security import FORGOT_PER_IP, REGISTER_PER_IP
from app.db.session import SessionLocal
from app.schemas.auth import ForgotPasswordIn, LoginIn, MessageOut, RefreshIn, RegisterIn, ResetPasswordIn, TokenOut
from app.schemas.common import UserOut, user_out
from app.services import auth_service, password_reset_service, session_service

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", status_code=201, response_model=UserOut)
def register(data: RegisterIn, db: DB, throttle: Throttle, ip: ClientIP):
    if not throttle.allow("register", ip, REGISTER_PER_IP):
        raise RateLimited("Too many registrations from your network. Please wait 15 minutes and try again.")
    return user_out(auth_service.register(db, data))


@router.post("/login", response_model=TokenOut)
def login(data: LoginIn, request: Request, response: Response, db: DB, throttle: Throttle, ip: ClientIP):
    website = from_website(request)
    session = auth_service.login(db, throttle, data.email, data.password, data.remember and not website, ip)
    if website:  # the token goes into the cookie only, where page scripts cannot read it
        set_session(response, session["access_token"], session["expires_in"])
        session["access_token"] = None
    return session


@router.post("/refresh", response_model=TokenOut)
def refresh(data: RefreshIn, db: DB):
    """Mobile app: a new access token and a new refresh token. The old refresh token stops working."""
    return session_service.refresh(db, data.refresh_token)


@router.post("/logout", status_code=204)
def logout(request: Request, response: Response, db: DB, data: RefreshIn | None = None):
    """Website: remove the login cookie. Mobile app: end the session of this refresh token (204 if unknown too)."""
    if from_website(request):
        clear_session(response)
    if data is not None:
        session_service.end(db, data.refresh_token)


def _mail_reset_link(email: str) -> None:
    """Runs after the response, with its own database session."""
    settings = get_settings()
    with SessionLocal() as db:
        mail = password_reset_service.request_reset(db, settings, email)
        db.commit()  # before sending, so a slow mail server holds no database connection or lock
    if mail is not None:
        subject, body = password_reset_service.email_text(mail[1], settings.password_reset_minutes)
        send_email(mail[0], subject, body)


@router.post("/forgot-password", status_code=202, response_model=MessageOut)
def forgot_password(data: ForgotPasswordIn, background: BackgroundTasks, throttle: Throttle, ip: ClientIP):
    """Always 202 with the same text. The account is looked up after the response too, so neither the answer nor
    its timing shows which emails have accounts."""
    if not throttle.allow("forgot", ip, FORGOT_PER_IP):
        raise RateLimited("Too many requests from your network. Please wait 15 minutes and try again.")
    background.add_task(_mail_reset_link, data.email)
    return MessageOut(message=password_reset_service.FORGOT_MESSAGE)


@router.post("/reset-password", response_model=MessageOut)
def reset_password(data: ResetPasswordIn, db: DB, throttle: Throttle):
    password_reset_service.reset_password(db, throttle, data.token, data.password)
    return MessageOut(message="Your password has been changed. You can log in now.")


@router.get("/me", response_model=UserOut)
def me(user: CurrentUser):
    return user_out(user)
