from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, Timestamps, one_of

if TYPE_CHECKING:
    from .user import User

APPROVAL_STATUSES = ("pending", "approved", "rejected")


class Company(Timestamps, Base):
    __tablename__ = "companies"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    name: Mapped[str] = mapped_column(String(150), unique=True)
    website: Mapped[str | None] = mapped_column(String(255))
    description: Mapped[str | None] = mapped_column(Text)


class RecruiterProfile(Timestamps, Base):
    __tablename__ = "recruiter_profiles"
    __table_args__ = (one_of("approval_status", APPROVAL_STATUSES),)

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id", ondelete="RESTRICT"))
    job_title: Mapped[str | None] = mapped_column(String(100))
    approval_status: Mapped[str] = mapped_column(String(8), server_default="pending", default="pending")
    rejection_reason: Mapped[str | None] = mapped_column(String(500))
    reviewed_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    user: Mapped[User] = relationship(back_populates="recruiter_profile", foreign_keys=[user_id])
    company: Mapped[Company] = relationship()
