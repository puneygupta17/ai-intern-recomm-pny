"""Create an admin account (FR-A-01, BR-07: admins are never created through the API).

    python scripts/create_admin.py --email admin@example.com --name "Site Admin"

The password is read from the ADMIN_PASSWORD environment variable, or asked for interactively. It is
never taken from the command line, where it would be saved in the shell history.
"""

from __future__ import annotations

import argparse
import getpass
import os
import sys

from sqlalchemy import select

from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models import User


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--email", required=True)
    parser.add_argument("--name", default="Administrator")
    args = parser.parse_args()

    password = os.environ.get("ADMIN_PASSWORD") or getpass.getpass("Admin password (8+ characters): ")
    if len(password) < 8:
        print("error: the password must have at least 8 characters", file=sys.stderr)
        return 1
    email = args.email.strip().lower()
    with SessionLocal() as db:
        if db.scalar(select(User.id).where(User.email == email)) is not None:
            print(f"error: {email} already exists", file=sys.stderr)
            return 1
        db.add(User(email=email, password_hash=hash_password(password), full_name=args.name, role="admin"))
        db.commit()
    print(f"admin {email} created")
    return 0


if __name__ == "__main__":
    sys.exit(main())
