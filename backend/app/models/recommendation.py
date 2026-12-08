from __future__ import annotations

from decimal import Decimal

from sqlalchemy import BigInteger, Boolean, CheckConstraint, ForeignKey, Index, Integer, Numeric, SmallInteger, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, CreatedAt


class RecommendationLog(CreatedAt, Base):
    """One served recommendation list: an audit snapshot (design §5.4 exception)."""

    __tablename__ = "recommendation_logs"
    __table_args__ = (Index("ix_recommendation_logs_student_created", "student_id", "created_at"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("student_profiles.user_id", ondelete="CASCADE"))
    model_version: Mapped[str] = mapped_column(String(100))
    cold_start: Mapped[bool] = mapped_column(Boolean)
    candidate_count: Mapped[int] = mapped_column(Integer)
    latency_ms: Mapped[int] = mapped_column(Integer)
    reason: Mapped[str | None] = mapped_column(String(32))

    items: Mapped[list[RecommendationLogItem]] = relationship(
        cascade="all, delete-orphan", passive_deletes=True, order_by="RecommendationLogItem.rank")


def _unit(col: str) -> CheckConstraint:
    return CheckConstraint(f"{col} BETWEEN 0 AND 1", name=col)


class RecommendationLogItem(Base):
    __tablename__ = "recommendation_log_items"
    __table_args__ = (CheckConstraint("rank >= 1", name="rank"), _unit("final_score"), _unit("semantic"),
                      _unit("skill"), _unit("preference"), _unit("collaborative"))

    log_id: Mapped[int] = mapped_column(ForeignKey("recommendation_logs.id", ondelete="CASCADE"), primary_key=True)
    rank: Mapped[int] = mapped_column(SmallInteger, primary_key=True)
    internship_id: Mapped[int] = mapped_column(ForeignKey("internships.id", ondelete="CASCADE"))
    final_score: Mapped[Decimal] = mapped_column(Numeric(5, 4))
    semantic: Mapped[Decimal | None] = mapped_column(Numeric(5, 4))  # NULL = not applicable
    skill: Mapped[Decimal | None] = mapped_column(Numeric(5, 4))
    preference: Mapped[Decimal | None] = mapped_column(Numeric(5, 4))
    collaborative: Mapped[Decimal | None] = mapped_column(Numeric(5, 4))  # NULL when cold start
