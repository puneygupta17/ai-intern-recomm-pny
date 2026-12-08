"""POST /auth/register, POST /auth/login, GET /auth/me. Logout is client-side (design §6.4)."""

from fastapi import APIRouter

from app.core.deps import DB, CurrentUser, Throttle
from app.schemas.auth import LoginIn, RegisterIn, TokenOut
from app.schemas.common import UserOut, user_out
from app.services import auth_service

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", status_code=201, response_model=UserOut)
def register(data: RegisterIn, db: DB):
    return user_out(auth_service.register(db, data))


@router.post("/login", response_model=TokenOut)
def login(data: LoginIn, db: DB, throttle: Throttle):
    return auth_service.login(db, throttle, data.email, data.password)


@router.get("/me", response_model=UserOut)
def me(user: CurrentUser):
    return user_out(user)
