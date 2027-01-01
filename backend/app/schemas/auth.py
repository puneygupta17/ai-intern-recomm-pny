from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, EmailStr, Field, HttpUrl, field_validator, model_validator

from .common import Line, OptionalBlock, OptionalLine, UserOut

# Characters that change the meaning of a mailto: link (recruiters get one with the applicant's address)
MAILTO_SPECIAL = "?&#%"


class CompanyIn(BaseModel):
    name: Line = Field(min_length=2, max_length=150)
    website: HttpUrl | None = None
    description: OptionalBlock = Field(default=None, max_length=2000)


class RegisterIn(BaseModel):
    # "admin" is not accepted: admins are created only by a script (BR-07)
    role: Literal["student", "recruiter"]
    full_name: Line = Field(min_length=2, max_length=100)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    company: CompanyIn | None = None
    job_title: OptionalLine = Field(default=None, max_length=100)

    @field_validator("email")
    @classmethod
    def email_safe_in_a_link(cls, email: str) -> str:
        """Only for new accounts: logging in with an older address still works."""
        if any(c in email.rsplit("@", 1)[0] for c in MAILTO_SPECIAL):
            raise ValueError("the part before @ cannot contain ? & # or %")
        return email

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
    access_token: str | None  # null for the website, which gets it in an HttpOnly cookie instead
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
