"""Password hashing, JWTs, login throttling (design §9.1, NFR-09)."""

from datetime import datetime, timedelta, timezone

import jwt

from app.core.config import get_settings
from app.core.security import LoginThrottle, create_access_token, decode_access_token, hash_password, verify_password


def test_argon2id_hash_and_verify():
    h = hash_password("correct-horse-42")
    assert h.startswith("$argon2id$") and "correct-horse-42" not in h
    assert verify_password("correct-horse-42", h)
    assert not verify_password("wrong", h) and not verify_password("x", "not-a-hash")


def test_token_round_trip_and_claims():
    token, lifetime = create_access_token(7, "student")
    claims = decode_access_token(token)
    assert claims["sub"] == "7" and claims["role"] == "student" and lifetime == 3600


def test_expired_wrong_key_and_missing_sub_are_rejected():
    s = get_settings()
    past = datetime.now(timezone.utc) - timedelta(minutes=1)
    expired = jwt.encode({"sub": "1", "exp": past}, s.jwt_secret_key, algorithm=s.jwt_algorithm)
    wrong_key = jwt.encode({"sub": "1", "exp": past + timedelta(hours=2)}, "another-secret-key-that-is-long-enough-1234",
                           algorithm=s.jwt_algorithm)
    no_sub = jwt.encode({"exp": past + timedelta(hours=2)}, s.jwt_secret_key, algorithm=s.jwt_algorithm)
    none_alg = jwt.encode({"sub": "1", "exp": past + timedelta(hours=2)}, None, algorithm="none")
    for token in (expired, wrong_key, no_sub, none_alg):
        assert decode_access_token(token) is None


def test_throttle_sliding_window_is_case_insensitive():
    now = [1000.0]
    t = LoginThrottle(max_failures=3, window_seconds=60, clock=lambda: now[0])
    for _ in range(3):
        assert not t.is_blocked("A@x.com")
        t.record_failure("a@X.com")
    assert t.is_blocked("a@x.com")
    now[0] += 61  # the window slides past every failure
    assert not t.is_blocked("a@x.com")
    t.record_failure("a@x.com")
    t.reset("A@X.COM")
    assert not t.is_blocked("a@x.com")
