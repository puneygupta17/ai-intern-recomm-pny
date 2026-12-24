from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (BigInteger, CheckConstraint, Column, Date, DateTime, ForeignKey, Index, Integer,
                        LargeBinary, Numeric, SmallInteger, String, Table, Text, UniqueConstraint, CHAR, func)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, CreatedAt, Timestamps, one_of
from app.ingest.sources import IMPORT_SOURCES

from .recruiter import RecruiterProfile
from .reference import Branch, Category, City, Degree
from .skill import Skill

INTERNSHIP_WORK_MODES = ("onsite", "remote", "hybrid")
POSTING_STATUSES = ("pending_approval", "open", "rejected", "closed")
# Where a posting came from. "recruiter" = posted on this site; "synthetic" = demo data (scripts/seed.py);
# the others are imported from outside job sources (app/ingest/sources.py; design §10.2, data ingestion).
POSTING_SOURCES = ("recruiter", "synthetic", *IMPORT_SOURCES)
_IMPORTED_SQL = "source IN ({})".format(", ".join(f"'{s}'" for s in IMPORT_SOURCES))
IMPORTANCE = ("required", "preferred")

internship_eligible_degrees = Table(
    "internship_eligible_degrees", Base.metadata,
    Column("internship_id", ForeignKey("internships.id", ondelete="CASCADE"), primary_key=True),
    Column("degree_id", ForeignKey("degrees.id"), primary_key=True),
    Column("created_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
)

internship_eligible_branches = Table(
    "internship_eligible_branches", Base.metadata,
    Column("internship_id", ForeignKey("internships.id", ondelete="CASCADE"), primary_key=True),
    Column("branch_id", ForeignKey("branches.id"), primary_key=True),
    Column("created_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
)


class Internship(Timestamps, Base):
    __tablename__ = "internships"
    __table_args__ = (
        one_of("work_mode", INTERNSHIP_WORK_MODES),
        one_of("source", POSTING_SOURCES),
        CheckConstraint(f"work_mode = 'remote' OR city_id IS NOT NULL OR {_IMPORTED_SQL}", name="city_unless_remote"),
        CheckConstraint(f"NOT ({_IMPORTED_SQL}) OR (external_id IS NOT NULL AND external_url IS NOT NULL)",
                        name="imported_has_link"),
        UniqueConstraint("source", "external_id"),
        CheckConstraint("stipend_monthly >= 0", name="stipend_monthly"),
        CheckConstraint("duration_months BETWEEN 1 AND 12", name="duration_months"),
        CheckConstraint("openings >= 1", name="openings"),
        CheckConstraint("min_cgpa BETWEEN 0 AND 10", name="min_cgpa"),
        one_of("status", POSTING_STATUSES),
        Index("ix_internships_status_deadline", "status", "deadline"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    # The company is derived through the recruiter (3NF, design §5.4)
    posted_by_id: Mapped[int] = mapped_column(
        ForeignKey("recruiter_profiles.user_id", ondelete="RESTRICT"), index=True)
    title: Mapped[str] = mapped_column(String(150))
    description: Mapped[str] = mapped_column(Text)
    category_id: Mapped[int] = mapped_column(ForeignKey("categories.id"), index=True)
    work_mode: Mapped[str] = mapped_column(String(8))
    city_id: Mapped[int | None] = mapped_column(ForeignKey("cities.id"), index=True)
    stipend_monthly: Mapped[int] = mapped_column(Integer)
    duration_months: Mapped[int] = mapped_column(SmallInteger)
    openings: Mapped[int] = mapped_column(SmallInteger, server_default="1", default=1)
    start_date: Mapped[date] = mapped_column(Date)
    deadline: Mapped[date] = mapped_column(Date)
    min_cgpa: Mapped[Decimal | None] = mapped_column(Numeric(4, 2))
    status: Mapped[str] = mapped_column(String(16), server_default="pending_approval", default="pending_approval")
    source: Mapped[str] = mapped_column(String(10), server_default="recruiter", default="recruiter")
    external_id: Mapped[str | None] = mapped_column(String(100))  # the id on the source site
    external_url: Mapped[str | None] = mapped_column(String(500))  # where to apply, for imported postings
    location_text: Mapped[str | None] = mapped_column(String(200))  # free-text place, for imports with no matching city
    rejection_reason: Mapped[str | None] = mapped_column(String(500))
    approved_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    posted_by: Mapped[RecruiterProfile] = relationship()
    category: Mapped[Category] = relationship()
    city: Mapped[City | None] = relationship()
    skills: Mapped[list[InternshipSkill]] = relationship(
        back_populates="internship", cascade="all, delete-orphan", passive_deletes=True)
    eligible_degrees: Mapped[list[Degree]] = relationship(secondary=internship_eligible_degrees, order_by=Degree.id)
    eligible_branches: Mapped[list[Branch]] = relationship(secondary=internship_eligible_branches, order_by=Branch.id)
    eligible_year_rows: Mapped[list[InternshipEligibleYear]] = relationship(
        cascade="all, delete-orphan", passive_deletes=True, order_by="InternshipEligibleYear.year")

    @property
    def is_imported(self) -> bool:
        """Imported postings are applied for on the source site; stipend, duration and start are placeholders."""
        return self.source in IMPORT_SOURCES

    @property
    def eligible_years(self) -> list[int]:
        return [r.year for r in self.eligible_year_rows]

    def skill_ids(self, importance: str) -> list[int]:
        return [s.skill_id for s in self.skills if s.importance == importance]


class InternshipSkill(CreatedAt, Base):
    __tablename__ = "internship_skills"
    __table_args__ = (one_of("importance", IMPORTANCE),)

    internship_id: Mapped[int] = mapped_column(ForeignKey("internships.id", ondelete="CASCADE"), primary_key=True)
    skill_id: Mapped[int] = mapped_column(ForeignKey("skills.id", ondelete="RESTRICT"), primary_key=True, index=True)
    importance: Mapped[str] = mapped_column(String(9))

    internship: Mapped[Internship] = relationship(back_populates="skills")
    skill: Mapped[Skill] = relationship()


class InternshipEligibleYear(CreatedAt, Base):
    __tablename__ = "internship_eligible_years"
    __table_args__ = (CheckConstraint("year BETWEEN 1 AND 5", name="year"),)

    internship_id: Mapped[int] = mapped_column(ForeignKey("internships.id", ondelete="CASCADE"), primary_key=True)
    year: Mapped[int] = mapped_column(SmallInteger, primary_key=True)


class InternshipEmbedding(Timestamps, Base):
    """Persistent cache of internship vectors; rebuildable from `internships` (design §5.4)."""

    __tablename__ = "internship_embeddings"

    internship_id: Mapped[int] = mapped_column(ForeignKey("internships.id", ondelete="CASCADE"), primary_key=True)
    model_name: Mapped[str] = mapped_column(String(100))
    text_hash: Mapped[str] = mapped_column(CHAR(64))
    vector: Mapped[bytes] = mapped_column(LargeBinary)
