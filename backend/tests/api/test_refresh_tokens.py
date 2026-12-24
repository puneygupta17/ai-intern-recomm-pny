"""Renewable mobile sessions (FR-M-02, mobile design §4): rotation, reuse detection, revocation."""

import threading
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select, update

from app.db.session import SessionLocal
from app.models import RefreshToken, User
from app.services import session_service
from tests.helpers import API, PASSWORD, error_code, ok


def login(client, email, **extra):
    return ok(client.post(f"{API}/auth/login", json={"email": email, "password": PASSWORD, **extra}))


def refresh(client, token):
    return client.post(f"{API}/auth/refresh", json={"refresh_token": token})


def start(f, client, email="asha@example.com"):
    f.register("student", email=email)
    return login(client, email, remember=True)["refresh_token"]


def age_use(db, minutes=5):
    """Pretend every used token was used some minutes ago, past the grace period."""
    db.execute(update(RefreshToken).where(RefreshToken.used_at.is_not(None))
               .values(used_at=datetime.now(timezone.utc) - timedelta(minutes=minutes)))
    db.commit()


def test_the_website_login_gets_no_refresh_token(f, client, db):
    f.register("student", email="web@example.com")
    assert login(client, "web@example.com")["refresh_token"] is None
    assert db.scalar(select(func.count()).select_from(RefreshToken)) == 0


def test_refresh_gives_a_working_access_token_and_a_new_refresh_token(f, client):
    first = start(f, client)
    body = ok(refresh(client, first))
    assert body["refresh_token"] != first and body["user"]["email"] == "asha@example.com"
    me = client.get(f"{API}/auth/me", headers={"Authorization": f"Bearer {body['access_token']}"})
    assert me.status_code == 200
    ok(refresh(client, body["refresh_token"]))


def test_only_the_hash_is_stored(f, client, db):
    token = start(f, client)
    stored = db.scalar(select(RefreshToken.token_hash))
    assert stored != token and len(stored) == 64


def test_retry_after_a_lost_answer_works_within_the_grace_period(f, client):
    first = start(f, client)
    ok(refresh(client, first))
    ok(refresh(client, first))


def test_reusing_an_old_token_ends_the_whole_session(f, client, db):
    first = start(f, client)
    second = ok(refresh(client, first))["refresh_token"]
    age_use(db)
    r = refresh(client, first)
    assert r.status_code == 401 and error_code(r) == "UNAUTHENTICATED"
    assert refresh(client, second).status_code == 401  # the newest token is dead too


def test_expired_and_unknown_tokens_are_refused(f, client, db):
    token = start(f, client)
    db.execute(update(RefreshToken).values(expires_at=datetime.now(timezone.utc) - timedelta(seconds=1)))
    db.commit()
    assert refresh(client, token).status_code == 401
    assert refresh(client, "x" * 43).status_code == 401
    assert refresh(client, "short").status_code == 422


def test_logout_ends_this_session_only(f, client):
    phone = start(f, client)
    tablet = login(client, "asha@example.com", remember=True)["refresh_token"]
    for _ in range(2):  # the second call finds nothing and is still 204
        assert client.post(f"{API}/auth/logout", json={"refresh_token": phone}).status_code == 204
    assert refresh(client, phone).status_code == 401
    ok(refresh(client, tablet))


def test_password_reset_ends_every_session(f, client, monkeypatch):
    sent = []
    monkeypatch.setattr("app.routers.auth.send_email", lambda to, subject, body: sent.append(body))
    token = start(f, client)
    ok(client.post(f"{API}/auth/forgot-password", json={"email": "asha@example.com"}), 202)
    reset = sent[0].split("token=")[1].split()[0]
    ok(client.post(f"{API}/auth/reset-password", json={"token": reset, "password": "a-new-password"}))
    assert refresh(client, token).status_code == 401


def test_deactivated_account_cannot_refresh(f, client, db):
    token = start(f, client)
    db.execute(update(User).where(User.email == "asha@example.com").values(is_active=False))
    db.commit()
    r = refresh(client, token)
    assert r.status_code == 403 and error_code(r) == "ACCOUNT_DEACTIVATED"


def test_deleting_the_account_deletes_its_sessions(f, client, db):
    s = f.register("student", email="gone@example.com")
    token = login(client, "gone@example.com", remember=True)["refresh_token"]
    assert s.post("/students/me/delete-account", json={"password": PASSWORD}).status_code == 204
    assert db.scalar(select(func.count()).select_from(RefreshToken)) == 0
    assert refresh(client, token).status_code == 401


def test_options_name_the_oldest_supported_app_build(client):
    assert ok(client.get(f"{API}/meta/options"))["min_android_build"] == 1


def test_logging_out_with_an_older_token_ends_the_session(f, client):
    first = start(f, client)
    second = ok(refresh(client, first))["refresh_token"]
    assert client.post(f"{API}/auth/logout", json={"refresh_token": first}).status_code == 204
    assert refresh(client, second).status_code == 401


def test_a_refresh_during_a_logout_leaves_no_live_token(f, client, db):
    """The refresh has not committed when the logout starts: the logout must wait and delete the new token too."""
    token = start(f, client)
    with SessionLocal() as phone, SessionLocal() as other:
        session_service.refresh(phone, token)

        def log_out():
            session_service.end(other, token)
            other.commit()
        thread = threading.Thread(target=log_out)
        thread.start()
        thread.join(0.5)
        assert thread.is_alive()  # waiting for the refresh
        phone.commit()
        thread.join(10)
        assert not thread.is_alive()
    assert db.scalar(select(func.count()).select_from(RefreshToken)) == 0


def test_a_refresh_deletes_the_users_expired_tokens(f, client, db):
    first = start(f, client)
    second = ok(refresh(client, first))["refresh_token"]
    db.execute(update(RefreshToken).where(RefreshToken.used_at.is_not(None))
               .values(expires_at=datetime.now(timezone.utc) - timedelta(days=1)))
    db.commit()
    ok(refresh(client, second))
    assert db.scalar(select(func.count()).select_from(RefreshToken)) == 2
