"""Break-test fixes for accounts: parallel logins and resets, rate limits, hashing memory (H1, H3, H4, H9, M2-M5,
M10, L5, L6). Each test fails without its fix."""

import threading
import time
from concurrent.futures import ThreadPoolExecutor

import pytest
from argon2 import PasswordHasher
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.core import deps, security
from app.core.config import get_settings
from app.core.errors import AppError
from app.core.security import LoginThrottle, hash_password, needs_rehash, verify_password
from app.db.session import SessionLocal
from app.models import Company, PasswordResetToken, User
from app.schemas.auth import RegisterIn
from app.services import auth_service, password_reset_service
from tests.helpers import API, PASSWORD, error_code, ok

OLD_HASHER = PasswordHasher()  # the parameters of hashes stored before H1


def login(client, email, password=PASSWORD, **kw):
    return client.post(f"{API}/auth/login", json={"email": email, "password": password}, **kw)


def parallel(count, fn):
    """Run fn(i) in `count` threads that start together."""
    barrier = threading.Barrier(count)

    def run(i):
        barrier.wait()
        return fn(i)
    with ThreadPoolExecutor(count) as pool:
        return list(pool.map(run, range(count)))


# ----------------------------------------------------------------------------- H1
def test_hashing_is_light_and_old_hashes_still_verify():
    assert "m=19456,t=2,p=1" in hash_password(PASSWORD)
    old = OLD_HASHER.hash(PASSWORD)
    assert verify_password(PASSWORD, old) and needs_rehash(old)


def test_only_a_few_hashes_run_at_once(monkeypatch):
    running, peak, lock = [0], [0], threading.Lock()

    class Slow:
        def verify(self, *_):
            with lock:
                running[0] += 1
                peak[0] = max(peak[0], running[0])
            time.sleep(0.02)
            with lock:
                running[0] -= 1
            return True

    monkeypatch.setattr(security, "_hasher", Slow())
    parallel(12, lambda i: verify_password("x", "y"))
    assert peak[0] == security.HASH_SLOTS


def test_an_old_hash_is_replaced_at_login(f, client, db):
    f.register("student", email="old@example.com")
    user = db.scalar(select(User).where(User.email == "old@example.com"))
    user.password_hash = OLD_HASHER.hash(PASSWORD)
    db.commit()
    # two logins at once: the one that loses the race must still succeed
    assert [r.status_code for r in parallel(2, lambda i: login(client, "old@example.com"))] == [200, 200]
    db.refresh(user)
    assert "m=19456" in user.password_hash and user.password_changed_at is None


# ----------------------------------------------------------------------------- H3
def test_parallel_guesses_cannot_pass_the_lock(f, client):
    f.register("student", email="victim@example.com")
    codes = [r.status_code for r in parallel(20, lambda i: login(client, "victim@example.com", f"guess-{i}"))]
    assert codes.count(401) == 5 and codes.count(429) == 15


# ----------------------------------------------------------------------------- H4
def test_a_login_that_read_the_old_password_fails_after_a_reset(f, client, monkeypatch):
    f.register("student", email="asha@example.com")
    sent = []
    monkeypatch.setattr("app.routers.auth.send_email", lambda to, subject, body: sent.append(body))
    client.post(f"{API}/auth/forgot-password", json={"email": "asha@example.com"})
    token = sent[0].split("token=")[1].split()[0]
    real, calls = auth_service.verify_password, []

    def reset_during_the_first_check(password, password_hash):
        result = real(password, password_hash)
        if not calls:
            calls.append(1)
            with SessionLocal() as other:
                password_reset_service.reset_password(other, LoginThrottle(5, 900), token, "a-new-password")
                other.commit()
        return result

    monkeypatch.setattr(auth_service, "verify_password", reset_during_the_first_check)
    with SessionLocal() as session, pytest.raises(AppError) as error:
        auth_service.login(session, LoginThrottle(5, 900), "asha@example.com", PASSWORD)
    assert error.value.status == 401


# ----------------------------------------------------------------------------- H9 (registration)
@pytest.mark.parametrize("role", ["student", "recruiter"])
def test_double_submitted_registration_is_a_conflict_not_an_error(client, db, role):
    body = {"role": role, "full_name": "Twice Over", "email": "twice@example.com", "password": PASSWORD}
    if role == "recruiter":
        body["company"] = {"name": "Double Click Ltd"}
    answers = parallel(6, lambda i: client.post(f"{API}/auth/register", json=body))
    assert sorted(r.status_code for r in answers) == [201] + [409] * 5
    assert {error_code(r) for r in answers if r.status_code == 409} == {"EMAIL_EXISTS"}


def test_parallel_recruiters_of_a_new_company_share_one_row(client, db):
    def register(i):
        with SessionLocal() as session:
            auth_service.register(session, RegisterIn(
                role="recruiter", full_name="Rec Ruiter", email=f"r{i}@example.com", password=PASSWORD,
                company={"name": "Acme" if i % 2 else "ACME"}))
            session.commit()
    parallel(6, register)
    assert db.scalar(select(func.count()).select_from(Company)) == 1


# ----------------------------------------------------------------------------- M2, M3
def visitor(app, ip):
    return TestClient(app, client=(ip, 50000))


def test_a_stranger_cannot_lock_another_address_out(f, client, app):
    f.register("student", email="asha@example.com")
    stranger, owner = visitor(app, "203.0.113.5"), visitor(app, "198.51.100.7")
    for _ in range(5):
        login(stranger, "asha@example.com", "wrong-password")
    assert login(stranger, "asha@example.com").status_code == 429
    ok(login(owner, "asha@example.com"))


def test_guessing_from_many_addresses_still_stops():
    throttle = LoginThrottle(5, 900)
    taken = sum(throttle.reserve("a@example.com", f"203.0.113.{i}") for i in range(80))
    assert taken == 5 * security.EMAIL_CEILING_FACTOR


def test_failed_logins_are_limited_per_address(client, app):
    attacker = visitor(app, "203.0.113.9")
    codes = [login(attacker, f"nobody{i}@example.com", "wrong-password").status_code
             for i in range(security.IP_MAX_FAILURES + 1)]
    assert codes[-2:] == [401, 429]


def test_successful_logins_do_not_use_up_the_address_limit(f, client, app):
    f.register("student", email="asha@example.com")
    college = visitor(app, "203.0.113.20")
    for _ in range(security.IP_MAX_FAILURES + 5):
        ok(login(college, "asha@example.com"))


@pytest.mark.parametrize("path,limit,status", [("register", security.REGISTER_PER_IP, 201),
                                               ("forgot-password", security.FORGOT_PER_IP, 202)])
def test_register_and_forgot_are_limited_per_address(client, app, path, limit, status):
    someone = visitor(app, "203.0.113.30")

    def send(i):
        body = {"email": f"u{i}@example.com"}
        if path == "register":
            body |= {"role": "student", "full_name": "Some One", "password": PASSWORD}
        return someone.post(f"{API}/auth/{path}", json=body).status_code
    assert [send(i) for i in range(limit + 1)] == [status] * limit + [429]


def test_the_address_comes_from_the_proxys_header_only_when_configured(monkeypatch):
    class Request:
        client = type("C", (), {"host": "10.0.0.2"})
        headers = {"cf-connecting-ip": "203.0.113.1", "x-forwarded-for": "6.6.6.6, 203.0.113.2"}

    monkeypatch.setattr(deps, "CLIENT_IP_HEADER", "")
    assert deps.client_ip(Request()) == "10.0.0.2"  # headers are ignored: any client can send them
    monkeypatch.setattr(deps, "CLIENT_IP_HEADER", "cf-connecting-ip")
    assert deps.client_ip(Request()) == "203.0.113.1"
    monkeypatch.setattr(deps, "CLIENT_IP_HEADER", "x-forwarded-for")
    assert deps.client_ip(Request()) == "203.0.113.2"  # the entry the proxy appended, not the client's
    Request.headers = {"x-forwarded-for": "2001:db8:1:2:aaaa::1"}
    assert deps.client_ip(Request()) == "2001:db8:1:2::/64"


# ----------------------------------------------------------------------------- M4
def test_delete_account_password_guesses_are_limited(f, client):
    s = f.register("student")
    codes = [s.post("/students/me/delete-account", json={"password": f"wrong-{i}"}).status_code for i in range(6)]
    assert codes == [401] * 5 + [429]
    assert s.post("/students/me/delete-account", json={"password": PASSWORD}).status_code == 429


# ----------------------------------------------------------------------------- M5
def test_a_retried_refresh_does_not_fork_the_session(f, client):
    f.register("student", email="asha@example.com")

    def refresh(token):
        return client.post(f"{API}/auth/refresh", json={"refresh_token": token})
    first = ok(client.post(f"{API}/auth/login",
                           json={"email": "asha@example.com", "password": PASSWORD, "remember": True}))["refresh_token"]
    lost = ok(refresh(first))["refresh_token"]
    kept = ok(refresh(first))["refresh_token"]  # retry within the grace period
    assert refresh(lost).status_code == 401  # someone holds the other branch: the session ends
    assert refresh(kept).status_code == 401


# ----------------------------------------------------------------------------- M10, L5
def test_parallel_forgot_requests_respect_the_cap_and_leave_one_link(f, client, db):
    f.register("student", email="asha@example.com")

    def ask(i):
        with SessionLocal() as session:
            mail = password_reset_service.request_reset(session, get_settings(), "asha@example.com")
            time.sleep(0.05)
            session.commit()
            return mail
    mails = [m for m in parallel(8, ask) if m]
    assert len(mails) == 3
    assert db.scalar(select(func.count()).select_from(PasswordResetToken)
                     .where(PasswordResetToken.used_at.is_(None))) == 1


def test_forgot_password_does_no_account_work_before_answering(client, monkeypatch):
    queued = []
    monkeypatch.setattr("fastapi.BackgroundTasks.add_task", lambda self, fn, *a: queued.append(a))
    monkeypatch.setattr(password_reset_service, "request_reset",
                        lambda *a: pytest.fail("looked the account up before answering"))
    ok(client.post(f"{API}/auth/forgot-password", json={"email": "anyone@example.com"}), 202)
    assert queued == [("anyone@example.com",)]


# ----------------------------------------------------------------------------- L6
def test_the_throttle_forgets_old_keys_and_stays_bounded(monkeypatch):
    now = [0.0]
    throttle = LoginThrottle(5, 60, clock=lambda: now[0])
    assert not throttle.is_blocked("never-seen@example.com") and not throttle._events
    throttle.record_failure("a@example.com")
    now[0] = 61
    assert not throttle.is_blocked("a@example.com") and not throttle._events
    monkeypatch.setattr(security, "MAX_TRACKED_KEYS", 50)
    for i in range(500):
        throttle.record_failure(f"{i}@example.com")
    assert len(throttle._events) == 50
