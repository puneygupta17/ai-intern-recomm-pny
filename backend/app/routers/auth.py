"""POST /auth/register, /auth/login, /auth/refresh, /auth/logout, /auth/forgot-password, /auth/reset-password, GET /auth/me.

The website logs out by dropping its token (design §6.4); refresh and logout serve the mobile app."""

from fastapi import APIRouter, BackgroundTasks

from app.core.config import get_settings
from app.core.deps import DB, CurrentUser, Throttle
from app.core.mailer import send_email
from app.schemas.auth import ForgotPasswordIn, LoginIn, MessageOut, RefreshIn, RegisterIn, ResetPasswordIn, TokenOut
from app.schemas.common import UserOut, user_out
from app.services import auth_service, password_reset_service, session_service

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", status_code=201, response_model=UserOut)
def register(data: RegisterIn, db: DB):
    return user_out(auth_service.register(db, data))


@router.post("/login", response_model=TokenOut)
def login(data: LoginIn, db: DB, throttle: Throttle):
    return auth_service.login(db, throttle, data.email, data.password, data.remember)


@router.post("/refresh", response_model=TokenOut)
def refresh(data: RefreshIn, db: DB):
    """Mobile app: a new access token and a new refresh token. The old refresh token stops working."""
    return session_service.refresh(db, data.refresh_token)


@router.post("/logout", status_code=204)
def logout(data: RefreshIn, db: DB):
    """Mobile app: end this session. 204 for an unknown token too."""
    session_service.end(db, data.refresh_token)


@router.post("/forgot-password", status_code=202, response_model=MessageOut)
def forgot_password(data: ForgotPasswordIn, db: DB, background: BackgroundTasks):
    """Always 202 with the same text. The e-mail is sent after the response, so timing does not give accounts away."""
    settings = get_settings()
    mail = password_reset_service.request_reset(db, settings, data.email)
    if mail is not None:
        subject, body = password_reset_service.email_text(mail[1], settings.password_reset_minutes)
        background.add_task(send_email, mail[0], subject, body)
    return MessageOut(message=password_reset_service.FORGOT_MESSAGE)


@router.post("/reset-password", response_model=MessageOut)
def reset_password(data: ResetPasswordIn, db: DB, throttle: Throttle):
    password_reset_service.reset_password(db, throttle, data.token, data.password)
    return MessageOut(message="Your password has been changed. You can log in now.")


@router.get("/me", response_model=UserOut)
def me(user: CurrentUser):
    return user_out(user)
