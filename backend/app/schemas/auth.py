from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, EmailStr, Field, HttpUrl, model_validator

from .common import UserOut


class CompanyIn(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    website: HttpUrl | None = None
    description: str | None = Field(default=None, max_length=2000)


class RegisterIn(BaseModel):
    # "admin" is not accepted: admins are created only by a script (BR-07)
    role: Literal["student", "recruiter"]
    full_name: str = Field(min_length=2, max_length=100)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    company: CompanyIn | None = None
    job_title: str | None = Field(default=None, max_length=100)

    @model_validator(mode="after")
    def company_for_recruiters(self):
        if self.role == "recruiter" and self.company is None:
            raise ValueError("company is required for recruiters")
        return self


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)
    remember: bool = False  # the mobile app asks for a refresh token; the website does not


class TokenOut(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int
    user: UserOut
    refresh_token: str | None = None


class RefreshIn(BaseModel):
    refresh_token: str = Field(min_length=20, max_length=200)


class PasswordIn(BaseModel):
    password: str = Field(min_length=1, max_length=128)


class ForgotPasswordIn(BaseModel):
    email: EmailStr


class ResetPasswordIn(BaseModel):
    token: str = Field(min_length=20, max_length=200)
    password: str = Field(min_length=8, max_length=128)


class MessageOut(BaseModel):
    message: str
