"""Plain error messages for the command-line scripts. Import it before the other app modules.

A missing setting, an unreachable or unmigrated database and a wrong file name are mistakes of the person running the
script, so they get one line that says what is wrong instead of a traceback.
"""

from __future__ import annotations

import sys
from types import TracebackType

from pydantic import ValidationError
from sqlalchemy.exc import ArgumentError, SQLAlchemyError


def explain(error: BaseException) -> str | None:
    """The line to show for a configuration mistake, or None for any other error (which keeps its traceback)."""
    if isinstance(error, ValidationError):  # the values are left out: they may be secrets
        wrong = "; ".join(f"{'.'.join(map(str, e['loc'])).upper()}: {e['msg']}" for e in error.errors())
        return f"wrong or missing settings (see .env.example): {wrong}"
    if isinstance(error, ArgumentError):
        return "DATABASE_URL is not a database address (see .env.example)"
    if isinstance(error, SQLAlchemyError):
        first = str(getattr(error, "orig", None) or error).strip().splitlines()[0]
        return f"database: {first} (check DATABASE_URL, and run `python -m alembic upgrade head`)"
    if isinstance(error, OSError):
        return str(error)
    return None


def _report(kind: type[BaseException], error: BaseException, trace: TracebackType | None) -> None:
    message = explain(error)
    if message is None:
        sys.__excepthook__(kind, error, trace)
    else:
        print(f"error: {message}", file=sys.stderr)


sys.excepthook = _report
