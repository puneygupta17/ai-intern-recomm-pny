from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (BigInteger, CheckConstraint, Date, ForeignKey, Integer, LargeBinary, Numeric, SmallInteger, String,
                        Column, Table, DateTime, func)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, CreatedAt, Timestamps, one_of

from .reference import Branch, Category, City, Degree
from .skill import Skill

if TYPE_CHECKING:
    from .user import User

STUDENT_WORK_MODES = ("onsite", "remote", "hybrid", "any")
PROFICIENCIES = ("beginner", "intermediate", "advanced")
SKILL_SOURCES = ("manual", "resume")

student_interests = Table(
    "student_interests", Base.metadata,
    Column("student_id", ForeignKey("student_profiles.user_id", ondelete="CASCADE"), primary_key=True),
    Column("category_id", ForeignKey("categories.id"), primary_key=True),
    Column("created_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
)

student_preferred_cities = Table(
    "student_preferred_cities", Base.metadata,
    Column("student_id", ForeignKey("student_profiles.user_id", ondelete="CASCADE"), primary_key=True),
    Column("city_id", ForeignKey("cities.id"), primary_key=True),
    Column("created_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
)


class StudentProfile(Timestamps, Base):
    __tablename__ = "student_profiles"
    __table_args__ = (
        CheckConstraint("year_of_study BETWEEN 1 AND 5", name="year_of_study"),
        CheckConstraint("graduation_year BETWEEN 2000 AND 2100", name="graduation_year"),
        CheckConstraint("cgpa BETWEEN 0 AND 10", name="cgpa"),
        one_of("work_mode", STUDENT_WORK_MODES),
        CheckConstraint("min_stipend >= 0", name="min_stipend"),
        CheckConstraint("preferred_duration_months BETWEEN 1 AND 12", name="preferred_duration_months"),
    )

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    institution: Mapped[str | None] = mapped_column(String(150))
    degree_id: Mapped[int | None] = mapped_column(ForeignKey("degrees.id"))
    branch_id: Mapped[int | None] = mapped_column(ForeignKey("branches.id"))
    year_of_study: Mapped[int | None] = mapped_column(SmallInteger)
    graduation_year: Mapped[int | None] = mapped_column(SmallInteger)
    cgpa: Mapped[Decimal | None] = mapped_column(Numeric(4, 2))
    work_mode: Mapped[str] = mapped_column(String(8), server_default="any", default="any")
    min_stipend: Mapped[int | None] = mapped_column(Integer)
    preferred_duration_months: Mapped[int | None] = mapped_column(SmallInteger)
    available_from: Mapped[date | None] = mapped_column(Date)

    user: Mapped[User] = relationship(back_populates="student_profile")
    degree: Mapped[Degree | None] = relationship()
    branch: Mapped[Branch | None] = relationship()
    skills: Mapped[list[StudentSkill]] = relationship(
        back_populates="student", cascade="all, delete-orphan", passive_deletes=True)
    interests: Mapped[list[Category]] = relationship(secondary=student_interests, order_by=Category.name)
    preferred_cities: Mapped[list[City]] = relationship(secondary=student_preferred_cities, order_by=City.name)
    resume: Mapped[Resume | None] = relationship(
        back_populates="student", cascade="all, delete-orphan", passive_deletes=True)


class StudentSkill(CreatedAt, Base):
    __tablename__ = "student_skills"
    __table_args__ = (one_of("proficiency", PROFICIENCIES), one_of("source", SKILL_SOURCES))

    student_id: Mapped[int] = mapped_column(
        ForeignKey("student_profiles.user_id", ondelete="CASCADE"), primary_key=True)
    skill_id: Mapped[int] = mapped_column(ForeignKey("skills.id", ondelete="RESTRICT"), primary_key=True, index=True)
    proficiency: Mapped[str | None] = mapped_column(String(12))  # not used in scoring in v1
    source: Mapped[str] = mapped_column(String(6))

    student: Mapped[StudentProfile] = relationship(back_populates="skills")
    skill: Mapped[Skill] = relationship()


class Resume(CreatedAt, Base):
    """Metadata of a student's current resume. The extracted text is never stored (NFR-14)."""

    __tablename__ = "resumes"
    __table_args__ = (CheckConstraint("size_bytes BETWEEN 1 AND 5242880", name="size_bytes"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    student_id: Mapped[int] = mapped_column(
        ForeignKey("student_profiles.user_id", ondelete="CASCADE"), unique=True)
    original_filename: Mapped[str] = mapped_column(String(255))
    size_bytes: Mapped[int] = mapped_column(Integer)
    page_count: Mapped[int] = mapped_column(SmallInteger)

    student: Mapped[StudentProfile] = relationship(back_populates="resume")


class ResumeFile(CreatedAt, Base):
    """The PDF itself. A separate table, so reading a profile or resume row never loads the file."""

    __tablename__ = "resume_files"
    __table_args__ = (CheckConstraint("octet_length(content) BETWEEN 1 AND 5242880", name="content_size"),)

    resume_id: Mapped[int] = mapped_column(ForeignKey("resumes.id", ondelete="CASCADE"), primary_key=True)
    content: Mapped[bytes] = mapped_column(LargeBinary)
