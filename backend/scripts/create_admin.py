"""Create an admin account (FR-A-01, BR-07: admins are never created through the API).

    python scripts/create_admin.py --email admin@example.com --name "Site Admin"

The password is read from the ADMIN_PASSWORD environment variable, or asked for interactively. It is
never taken from the command line, where it would be saved in the shell history.

With --if-missing (container start-up) nothing is asked: without ADMIN_PASSWORD no account is made and the script
still succeeds. It fails if the address belongs to an account that is not an active admin and there is no other one.
"""

from __future__ import annotations

import argparse
import getpass
import os
import sys

from pydantic import EmailStr, TypeAdapter, ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

import app.ingest.cli  # noqa: F401  (first: plain messages for configuration mistakes)
from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models import User


def _existing(db: Session, email: str) -> int | None:
    """The exit code if the address already has an account (after saying what it is), else None."""
    user = db.scalar(select(User).where(User.email == email))
    if user is None:
        return None
    if user.role == "admin" and user.is_active:
        print(f"admin {email} already exists; nothing to do")
        return 0
    other = db.scalar(select(User.id).where(User.role == "admin", User.is_active.is_(True)).limit(1))
    print(f"error: {email} already exists and is not an active admin; no admin was created", file=sys.stderr)
    return 0 if other is not None else 1


def _email_problem(email: str) -> str | None:
    """Why the address could not be used to log in, or None."""
    try:
        TypeAdapter(EmailStr).validate_python(email)  # the login form's own rule
    except ValidationError:
        return f"'{email}' is not an e-mail address that can be used to log in"
    return None


def _password_problem(password: str) -> str | None:
    """Why the password is refused, or None. The limits are those of registration and login."""
    if not 8 <= len(password) <= 128 or not password.strip():
        return "the password must have 8 to 128 characters, not only spaces"
    if password.startswith("change-me"):
        return "the password is still the placeholder from .env.example"
    return None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--email", required=True)
    parser.add_argument("--name", default="Administrator")
    parser.add_argument("--if-missing", action="store_true",
                        help="exit successfully if the admin exists or no ADMIN_PASSWORD is set (container start-up)")
    args = parser.parse_args()
    email, name = args.email.strip().lower(), args.name.strip()
    if problem := _email_problem(email):
        print(f"error: {problem}", file=sys.stderr)
        return 1
    if args.if_missing:
        with SessionLocal() as db:
            if (code := _existing(db, email)) is not None:
                return code
    elif not 2 <= len(name) <= 100:
        print("error: the name must have 2 to 100 characters", file=sys.stderr)
        return 1

    password = os.environ.get("ADMIN_PASSWORD")
    if not password:
        if args.if_missing:
            print("ADMIN_PASSWORD is not set; no admin account was created")
            return 0
        try:
            password = getpass.getpass("Admin password (8+ characters): ")
        except (EOFError, KeyboardInterrupt):
            print("error: no password given (set ADMIN_PASSWORD)", file=sys.stderr)
            return 1
    if problem := _password_problem(password):
        print(f"error: {problem}", file=sys.stderr)
        return 1
    with SessionLocal() as db:
        if db.scalar(select(User.id).where(User.email == email)) is not None:
            print(f"error: {email} already exists", file=sys.stderr)
            return 1
        db.add(User(email=email, password_hash=hash_password(password), full_name=name[:100] or "Administrator",
                    role="admin"))
        db.commit()
    print(f"admin {email} created")
    return 0


if __name__ == "__main__":
    sys.exit(main())
