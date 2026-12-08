"""Alembic environment: uses the app's settings and models, so there is one source of truth."""

from __future__ import annotations

from alembic import context
from sqlalchemy import create_engine

from app.core.config import get_settings
from app.db.base import Base
import app.models  # noqa: F401  (registers every table)

target_metadata = Base.metadata


def database_url() -> str:
    # Tests pass their own URL through `alembic -x url=...` or config attributes.
    return context.config.attributes.get("url") or context.get_x_argument(as_dictionary=True).get("url") \
        or get_settings().database_url


def run_migrations_offline() -> None:
    context.configure(url=database_url(), target_metadata=target_metadata, literal_binds=True, compare_type=True)
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    engine = create_engine(database_url())
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata, compare_type=True)
        with context.begin_transaction():
            context.run_migrations()
    engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
