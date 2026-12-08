"""Lookup tables, seeded by migration (design §5.3, SRS assumption A5)."""

from __future__ import annotations

from sqlalchemy import Integer, SmallInteger, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, CreatedAt


class Degree(CreatedAt, Base):
    __tablename__ = "degrees"
    id: Mapped[int] = mapped_column(SmallInteger, primary_key=True)
    name: Mapped[str] = mapped_column(String(80), unique=True)


class Branch(CreatedAt, Base):
    __tablename__ = "branches"
    id: Mapped[int] = mapped_column(SmallInteger, primary_key=True)
    name: Mapped[str] = mapped_column(String(80), unique=True)


class Category(CreatedAt, Base):
    __tablename__ = "categories"
    id: Mapped[int] = mapped_column(SmallInteger, primary_key=True)
    name: Mapped[str] = mapped_column(String(80), unique=True)


class City(CreatedAt, Base):
    __tablename__ = "cities"
    __table_args__ = (UniqueConstraint("name", "state"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(80))
    state: Mapped[str] = mapped_column(String(60))
