from __future__ import annotations

from sqlalchemy import BigInteger, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, CreatedAt, one_of

INTERACTION_TYPES = ("view", "save", "apply", "dismiss")
INTERACTION_SOURCES = ("recommendation", "search", "saved", "direct")


class Interaction(CreatedAt, Base):
    """Append-only event log (design §5.3). Saved STATE lives in saved_internships."""

    __tablename__ = "interactions"
    __table_args__ = (
        one_of("type", INTERACTION_TYPES),
        one_of("source", INTERACTION_SOURCES),
        Index("ix_interactions_student_created", "student_id", "created_at"),
        Index("ix_interactions_internship", "internship_id"),
        Index("ix_interactions_student_internship_type_created", "student_id", "internship_id", "type", "created_at"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("student_profiles.user_id", ondelete="CASCADE"))
    internship_id: Mapped[int] = mapped_column(ForeignKey("internships.id", ondelete="CASCADE"))
    type: Mapped[str] = mapped_column(String(8))
    source: Mapped[str] = mapped_column(String(16), server_default="direct", default="direct")
