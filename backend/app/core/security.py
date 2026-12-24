"""Password hashing (argon2id), JWTs and login throttling (design §9.1)."""

from __future__ import annotations

import threading
import time
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from app.core.config import get_settings

_hasher = PasswordHasher()  # argon2id with the library's default parameters


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except (VerificationError, InvalidHashError):
        return False


# A real hash to verify against when the email is unknown, so both paths take similar time.
DUMMY_HASH = hash_password("not-a-real-password")


def create_access_token(user_id: int, role: str) -> tuple[str, int]:
    """Returns (token, lifetime in seconds)."""
    s = get_settings()
    now = datetime.now(timezone.utc)
    lifetime = timedelta(minutes=s.access_token_expire_minutes)
    # "iat" keeps its fraction: with whole seconds, a token issued just before a password reset would survive it
    claims = {"sub": str(user_id), "role": role, "iat": now.timestamp(), "exp": now + lifetime}
    return jwt.encode(claims, s.jwt_secret_key, algorithm=s.jwt_algorithm), int(lifetime.total_seconds())


def decode_access_token(token: str) -> dict | None:
    """The claims, or None for a missing, expired or tampered token."""
    s = get_settings()
    try:
        return jwt.decode(token, s.jwt_secret_key, algorithms=[s.jwt_algorithm], options={"require": ["sub", "exp"]})
    except jwt.PyJWTError:
        return None


class LoginThrottle:
    """Sliding window of failed logins per lower-cased email (NFR-09).

    In-memory, so it is per process: fine for the single backend process in this project; several
    processes would need a shared store such as Redis (design §9.1).
    """

    def __init__(self, max_failures: int, window_seconds: int, clock=time.monotonic):
        self.max_failures = max_failures
        self.window = window_seconds
        self.clock = clock
        self._failures: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def _prune(self, key: str) -> deque[float]:
        q = self._failures[key]
        cutoff = self.clock() - self.window
        while q and q[0] < cutoff:
            q.popleft()
        return q

    def is_blocked(self, email: str) -> bool:
        with self._lock:
            return len(self._prune(email.lower())) >= self.max_failures

    def record_failure(self, email: str) -> None:
        with self._lock:
            self._prune(email.lower()).append(self.clock())

    def reset(self, email: str) -> None:
        with self._lock:
            self._failures.pop(email.lower(), None)
