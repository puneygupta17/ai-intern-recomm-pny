from __future__ import annotations

from sqlalchemy import BigInteger, Boolean, ForeignKey, Index, String, false, func, text, true
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, CreatedAt, Timestamps, one_of

SKILL_TYPES = ("language", "framework", "library", "tool", "platform", "concept", "soft")


class Skill(Timestamps, Base):
    __tablename__ = "skills"
    __table_args__ = (one_of("skill_type", SKILL_TYPES),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    name: Mapped[str] = mapped_column(String(80), unique=True)
    name_normalised: Mapped[str] = mapped_column(String(80), unique=True)
    skill_type: Mapped[str] = mapped_column(String(20))
    # Match case-sensitively in resume text ("C", "R", "Go", "Swift"); design §7.7, added in Phase 5.
    case_sensitive: Mapped[bool] = mapped_column(Boolean, server_default=false(), default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, server_default=true(), default=True)

    aliases: Mapped[list[SkillAlias]] = relationship(
        back_populates="skill", cascade="all, delete-orphan", passive_deletes=True, order_by="SkillAlias.alias")


class SkillAlias(CreatedAt, Base):
    """Another spelling of a skill. Aliases are also resume surface forms, so spacing variants that
    normalise to the same key ("Fast API", "FastAPI") are kept. The service guarantees that a normalised
    key never points to two different skills (design §10.2, Phase 5)."""

    __tablename__ = "skill_aliases"
    __table_args__ = (Index("uq_skill_aliases_alias_lower", func.lower(text("alias")), unique=True),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    skill_id: Mapped[int] = mapped_column(ForeignKey("skills.id", ondelete="CASCADE"), index=True)
    alias: Mapped[str] = mapped_column(String(80))
    alias_normalised: Mapped[str] = mapped_column(String(80), index=True)

    skill: Mapped[Skill] = relationship(back_populates="aliases")
