"""Forgot / reset password (design §10.2): single-use expiring tokens, no account enumeration, sessions ended."""

import re
from datetime import datetime, timedelta, timezone

import jwt
import pytest
from sqlalchemy import select, update

from app.core.mailer import send_email
from app.models import PasswordResetToken, User
from tests.helpers import API, PASSWORD, error_code, ok

NEW_PASSWORD = "a-brand-new-password"


@pytest.fixture
def outbox(monkeypatch):
    sent = []
    monkeypatch.setattr("app.routers.auth.send_email", lambda to, subject, body: sent.append((to, subject, body)))
    return sent


def token_from(mail) -> str:
    return re.search(r"reset-password\?token=([\w-]+)", mail[2]).group(1)


def forgot(client, email):
    return client.post(f"{API}/auth/forgot-password", json={"email": email})


def reset(client, token, password=NEW_PASSWORD):
    return client.post(f"{API}/auth/reset-password", json={"token": token, "password": password})


def login(client, email, password):
    return client.post(f"{API}/auth/login", json={"email": email, "password": password})


def test_full_flow_changes_the_password(f, client, outbox):
    f.student(email="asha@example.com")
    assert ok(forgot(client, "ASHA@example.com"), 202)["message"].startswith("If an account exists")
    assert len(outbox) == 1 and outbox[0][0] == "asha@example.com"
    assert "http://localhost:5173/reset-password?token=" in outbox[0][2]
    ok(reset(client, token_from(outbox[0])))
    assert login(client, "asha@example.com", PASSWORD).status_code == 401
    assert login(client, "asha@example.com", NEW_PASSWORD).status_code == 200


def test_unknown_and_deactivated_accounts_get_the_same_answer_and_no_mail(f, client, outbox, db):
    s = f.student(email="gone@example.com")
    db.execute(update(User).where(User.id == s.id).values(is_active=False))
    db.commit()
    known = forgot(client, "gone@example.com")
    unknown = forgot(client, "nobody@example.com")
    assert known.status_code == unknown.status_code == 202 and known.json() == unknown.json()
    assert outbox == []


def test_token_is_stored_hashed_and_works_once(f, client, outbox, db):
    f.student(email="asha@example.com")
    forgot(client, "asha@example.com")
    token = token_from(outbox[0])
    assert token not in db.scalar(select(PasswordResetToken.token_hash))
    ok(reset(client, token))
    again = reset(client, token, "another-password-1")
    assert again.status_code == 400 and error_code(again) == "INVALID_RESET_TOKEN"


def test_expired_and_unknown_tokens_are_rejected(f, client, outbox, db):
    f.student(email="asha@example.com")
    forgot(client, "asha@example.com")
    db.execute(update(PasswordResetToken).values(expires_at=PasswordResetToken.created_at - timedelta(minutes=1)))
    db.commit()
    for token in (token_from(outbox[0]), "x" * 43):
        r = reset(client, token)
        assert r.status_code == 400 and error_code(r) == "INVALID_RESET_TOKEN"


def test_asking_again_voids_the_earlier_link(f, client, outbox):
    f.student(email="asha@example.com")
    forgot(client, "asha@example.com")
    forgot(client, "asha@example.com")
    assert reset(client, token_from(outbox[0])).status_code == 400
    ok(reset(client, token_from(outbox[1])))


def test_requests_are_limited_per_account_per_hour(f, client, outbox):
    f.student(email="asha@example.com")
    for _ in range(5):
        assert forgot(client, "asha@example.com").status_code == 202
    assert len(outbox) == 3  # PASSWORD_RESET_MAX_PER_HOUR; the answer to the caller never changes


def test_weak_password_is_rejected_and_keeps_the_token(f, client, outbox):
    f.student(email="asha@example.com")
    forgot(client, "asha@example.com")
    token = token_from(outbox[0])
    r = reset(client, token, "short")
    assert r.status_code == 422 and error_code(r) == "VALIDATION_ERROR"
    ok(reset(client, token))


def test_reset_ends_earlier_sessions_and_clears_the_login_lock(f, client, outbox):
    s = f.student(email="asha@example.com")
    assert client.get(f"{API}/auth/me", headers=s.headers).status_code == 200
    for _ in range(5):
        login(client, "asha@example.com", "wrong-password")
    assert login(client, "asha@example.com", PASSWORD).status_code == 429
    forgot(client, "asha@example.com")
    ok(reset(client, token_from(outbox[0])))
    assert client.get(f"{API}/auth/me", headers=s.headers).status_code == 401
    new = ok(login(client, "asha@example.com", NEW_PASSWORD))  # at once: the new session must not be ended too
    assert client.get(f"{API}/auth/me", headers={"Authorization": f"Bearer {new['access_token']}"}).status_code == 200


@pytest.mark.parametrize(("seconds_after_login", "status"), [(0.001, 401), (-0.001, 200)])
def test_a_reset_in_the_same_second_as_the_login_still_ends_the_session(f, client, db, seconds_after_login, status):
    s = f.student()
    issued = jwt.decode(s.token, options={"verify_signature": False})["iat"]
    changed = datetime.fromtimestamp(issued + seconds_after_login, timezone.utc)
    db.execute(update(User).where(User.id == s.user["id"]).values(password_changed_at=changed))
    db.commit()
    assert client.get(f"{API}/auth/me", headers=s.headers).status_code == status


def test_mailer_saves_the_message_to_the_outbox_without_smtp(tmp_path):
    from app.core.config import Settings

    send_email("a@example.com", "Subject", "the link is here", Settings(jwt_secret_key="x" * 16, mail_outbox_dir=tmp_path))
    (saved,) = list(tmp_path.glob("*.txt"))
    assert "To: a@example.com" in saved.read_text() and "the link is here" in saved.read_text()
