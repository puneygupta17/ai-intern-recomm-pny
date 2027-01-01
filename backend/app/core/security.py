"""Password hashing (argon2id), JWTs and login throttling (design §9.1)."""

from __future__ import annotations

import threading
import time
from collections import deque
from datetime import datetime, timedelta, timezone

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from app.core.config import get_settings

# argon2id with the OWASP minimum (19 MiB, 2 passes, 1 lane): the library default needs 64 MiB per hash, too much
# for a 512 MB host. A stored hash names its own parameters, so older 64 MiB hashes still verify.
_hasher = PasswordHasher(time_cost=2, memory_cost=19 * 1024, parallelism=1)
# Only this many hashes run at once, so a burst of logins queues instead of using up the memory.
HASH_SLOTS = 2
_hash_slots = threading.BoundedSemaphore(HASH_SLOTS)


def hash_password(password: str) -> str:
    with _hash_slots:
        return _hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    with _hash_slots:
        try:
            return _hasher.verify(password_hash, password)
        except (VerificationError, InvalidHashError):
            return False


def needs_rehash(password_hash: str) -> bool:
    """True for a hash made with other parameters; it is replaced at the next successful login."""
    return _hasher.check_needs_rehash(password_hash)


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


# Limits on top of NFR-09. All use the login window.
EMAIL_CEILING_FACTOR = 10  # failures for one account from all addresses together: 10 x the per-address limit
IP_MAX_FAILURES = 30  # failed logins from one address, over all accounts
REGISTER_PER_IP = 30
FORGOT_PER_IP = 10
RESUMES_PER_USER = 20  # reading a PDF is the most expensive request, and they are read one at a time
MAX_TRACKED_KEYS = 10_000  # the oldest counter is dropped beyond this, so memory stays bounded


class LoginThrottle:
    """Sliding-window counters for failed logins (NFR-09) and for per-address request limits.

    A login is locked per (email, client address), so a stranger cannot lock someone else out; a much higher
    ceiling per email still stops guessing from many addresses. An attempt is counted BEFORE the password is
    checked (reserve), so parallel requests cannot all slip under the limit; success takes it back.
    An empty address means "unknown or local": only the email limits apply.

    In-memory, so it is per process: fine for the single backend process in this project; several
    processes would need a shared store such as Redis (design §9.1).
    """

    def __init__(self, max_failures: int, window_seconds: int, clock=time.monotonic):
        self.max_failures = max_failures
        self.window = window_seconds
        self.clock = clock
        self._events: dict[tuple[str, ...], deque[float]] = {}  # oldest-used key first
        self._lock = threading.Lock()

    def _count(self, key: tuple[str, ...]) -> int:
        q = self._events.get(key)
        if q is None:
            return 0
        cutoff = self.clock() - self.window
        while q and q[0] < cutoff:
            q.popleft()
        if not q:
            del self._events[key]
        return len(q)

    def _add(self, key: tuple[str, ...]) -> None:
        q = self._events.pop(key, None) or deque()
        q.append(self.clock())
        self._events[key] = q  # re-inserted at the end: the most recently used
        while len(self._events) > MAX_TRACKED_KEYS:
            del self._events[next(iter(self._events))]

    def _drop_newest(self, key: tuple[str, ...]) -> None:
        q = self._events.get(key)
        if q:
            q.pop()
            if not q:
                del self._events[key]

    def _take(self, limits: list[tuple[tuple[str, ...], int]]) -> bool:
        """Count one event under every key, or under none if any key is already full."""
        with self._lock:
            if any(self._count(key) >= limit for key, limit in limits):
                return False
            for key, _ in limits:
                self._add(key)
            return True

    def _login_limits(self, email: str, ip: str) -> list[tuple[tuple[str, ...], int]]:
        email = email.lower()
        limits = [(("pair", email, ip), self.max_failures),
                  (("email", email), self.max_failures * EMAIL_CEILING_FACTOR)]
        if ip:
            limits.append((("ip", ip), IP_MAX_FAILURES))
        return limits

    def reserve(self, email: str, ip: str = "") -> bool:
        """Call before checking a password. False means locked; True counts the attempt as a failure for now."""
        return self._take(self._login_limits(email, ip))

    def succeeded(self, email: str, ip: str = "") -> None:
        """The password was right: forget this address's failures and take back the reserved attempt."""
        email = email.lower()
        with self._lock:
            self._events.pop(("pair", email, ip), None)
            self._drop_newest(("email", email))
            self._drop_newest(("ip", ip))

    def is_blocked(self, email: str, ip: str = "") -> bool:
        with self._lock:
            return any(self._count(key) >= limit for key, limit in self._login_limits(email, ip))

    def record_failure(self, email: str, ip: str = "") -> None:
        with self._lock:
            for key, _ in self._login_limits(email, ip):
                self._add(key)

    def reset(self, email: str) -> None:
        """Forget every failure for this email, from all addresses (used after a password reset)."""
        email = email.lower()
        with self._lock:
            for key in [k for k in self._events if k[0] in ("pair", "email") and k[1] == email]:
                del self._events[key]

    def allow(self, action: str, who: str, limit: int) -> bool:
        """At most `limit` requests of one kind from one address or user per window."""
        return not who or self._take([((action, who), limit)])
