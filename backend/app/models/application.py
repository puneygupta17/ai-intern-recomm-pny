from __future__ import annotations

from datetime import datetime

from sqlalchemy import BigInteger, DateTime, ForeignKey, Index, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, Timestamps, one_of

from .internship import Internship
from .student import StudentProfile

APPLICATION_STATUSES = ("applied", "under_review", "shortlisted", "selected", "rejected", "withdrawn")


class Application(Timestamps, Base):
    __tablename__ = "applications"
    __table_args__ = (
        UniqueConstraint("student_id", "internship_id", name="uq_applications_student_internship"),  # BR-01
        one_of("status", APPLICATION_STATUSES),
        Index("ix_applications_internship_status", "internship_id", "status"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    # CASCADE implements OI-2: deleting a student account deletes their applications
    student_id: Mapped[int] = mapped_column(ForeignKey("student_profiles.user_id", ondelete="CASCADE"))
    internship_id: Mapped[int] = mapped_column(ForeignKey("internships.id", ondelete="RESTRICT"))
    status: Mapped[str] = mapped_column(String(12), server_default="applied", default="applied")
    cover_note: Mapped[str | None] = mapped_column(String(1000))
    applied_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    student: Mapped[StudentProfile] = relationship()
    internship: Mapped[Internship] = relationship()
    history: Mapped[list[ApplicationStatusHistory]] = relationship(
        back_populates="application", cascade="all, delete-orphan", passive_deletes=True,
        order_by="ApplicationStatusHistory.id")


class ApplicationStatusHistory(Base):
    __tablename__ = "application_status_history"
    __table_args__ = (one_of("to_status", APPLICATION_STATUSES),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    application_id: Mapped[int] = mapped_column(ForeignKey("applications.id", ondelete="CASCADE"), index=True)
    from_status: Mapped[str | None] = mapped_column(String(12))
    to_status: Mapped[str] = mapped_column(String(12))
    changed_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    note: Mapped[str | None] = mapped_column(String(500))
    changed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    application: Mapped[Application] = relationship(back_populates="history")


class SavedInternship(Base):
    __tablename__ = "saved_internships"

    student_id: Mapped[int] = mapped_column(ForeignKey("student_profiles.user_id", ondelete="CASCADE"), primary_key=True)
    internship_id: Mapped[int] = mapped_column(ForeignKey("internships.id", ondelete="CASCADE"), primary_key=True)
    saved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

