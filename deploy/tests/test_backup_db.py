"""deploy/backup_db.py: a real dump and restore of a small database, and what it must never do."""

from __future__ import annotations

import getpass
import os
import stat
from datetime import datetime, timedelta
from urllib.parse import urlsplit

import backup_db as b
import psycopg
import pytest

NOW = datetime(2027, 1, 10, 13, 0, 0)


@pytest.fixture
def database():
    """Two databases of its own: one to back up, one to restore into. Creating them needs more rights than the
    app's own user has; on the development Mac that is the user who installed PostgreSQL."""
    url = os.environ.get("TEST_DATABASE_URL") or f"postgresql://{getpass.getuser()}@localhost:5432/postgres"
    url = url.replace("postgresql+psycopg://", "postgresql://").rsplit("/", 1)[0]
    names = [f"backup_{os.getpid()}_{kind}_test" for kind in ("from", "to")]
    with psycopg.connect(f"{url}/postgres", autocommit=True) as admin:
        for name in names:
            admin.execute(f'CREATE DATABASE "{name}"')
        try:
            with psycopg.connect(f"{url}/{names[0]}") as conn:
                for table in b.MUST_CONTAIN:
                    conn.execute(f"CREATE TABLE {table} (id int, data bytea)")
                conn.execute("INSERT INTO resume_files VALUES (1, %s)", (bytes(range(256)),))
            yield [f"{url}/{name}" for name in names]
        finally:
            for name in names:
                admin.execute(f'DROP DATABASE "{name}"')


KEY = "only-for-tests"


@pytest.fixture(autouse=True)
def own_folders(monkeypatch, tmp_path):
    """Nothing here may touch the real drive, key or connection string."""
    monkeypatch.setattr(b, "SETTINGS", tmp_path / "settings")
    monkeypatch.setattr(b, "BACKUPS", tmp_path / "drive")
    monkeypatch.setattr(b, "drive_connected", lambda: True)


def test_a_backup_is_encrypted_and_can_be_restored(database):
    source, target = database
    saved = b.back_up(source, b.BACKUPS, KEY, NOW)
    content = saved.read_bytes()
    assert [p.name for p in b.BACKUPS.iterdir()] == ["intern_rec_20270110_130000.dump.enc"]
    assert b"PGDMP" not in content and b"resume_files" not in content
    b.save_private("key", KEY)
    dump = b.decrypt(saved)
    assert stat.S_IMODE(dump.stat().st_mode) == 0o600
    b.call([b.tool("pg_restore"), "--no-owner", "--exit-on-error", "--dbname", urlsplit(target).path[1:], dump],
           env=b.connection(target))
    with psycopg.connect(target) as conn:
        assert conn.execute("SELECT data FROM resume_files").fetchone()[0] == bytes(range(256))
    b.save_private("key", "wrong")
    with pytest.raises(b.BackupError):
        b.decrypt(saved)


def test_old_backups_go_only_after_a_success_and_other_files_stay(database):
    b.BACKUPS.mkdir()
    old, recent = (b.BACKUPS / f"intern_rec_{NOW - timedelta(days=d):%Y%m%d_%H%M%S}.dump.enc" for d in (15, 13))
    mine = b.BACKUPS / "intern_rec_before_exam.dump.enc"
    for path in (old, recent, mine):
        path.write_text("x")
    with pytest.raises(b.BackupError):
        b.back_up(database[0] + "_missing", b.BACKUPS, KEY, NOW)
    assert old.exists()
    b.back_up(database[0], b.BACKUPS, KEY, NOW)
    assert not old.exists() and recent.exists() and mine.exists()


def test_a_backup_without_an_important_table_is_refused(database):
    with psycopg.connect(database[0]) as conn:
        conn.execute("DROP TABLE applications")
    with pytest.raises(b.BackupError, match="applications"):
        b.back_up(database[0], b.BACKUPS, KEY, NOW)
    assert not b.BACKUPS.exists()


def test_a_lost_key_is_never_replaced_while_backups_exist():
    key = b.saved_key()
    assert len(key) > 30 and b.saved_key() == key
    b.BACKUPS.mkdir()
    (b.BACKUPS / "intern_rec_20270109_130000.dump.enc").write_text("x")
    (b.SETTINGS / "key").unlink()
    with pytest.raises(b.BackupError, match="saved key"):
        b.saved_key()


def test_scheduled_run_is_once_a_day_and_reports_a_missing_drive_only_after_two_days(monkeypatch):
    made = []
    monkeypatch.setattr(b, "saved_url", lambda: "url")
    monkeypatch.setattr(b, "back_up", lambda *args: made.append(args))
    b.run_scheduled()
    b.run_scheduled()
    assert len(made) == 1
    monkeypatch.setattr(b, "drive_connected", lambda: False)
    b.save_private("last_success", (datetime.now() - timedelta(days=1)).isoformat())
    b.run_scheduled()
    b.save_private("last_success", (datetime.now() - timedelta(days=3)).isoformat())
    with pytest.raises(b.BackupError, match="not plugged in"):
        b.run_scheduled()
    assert len(made) == 1


def test_the_password_is_passed_in_the_environment_only(monkeypatch):
    monkeypatch.setattr(b, "address_of", lambda host: "192.0.2.1")
    login = ":".join(["me", "p%40ss"])
    env = b.connection(f"postgresql://{login}@ep-x.neon.tech/db?sslmode=require&channel_binding=require")
    assert env["PGPASSWORD"] == "p@ss" and env["PGSSLMODE"] == "require"
    assert env["PGHOST"] == "ep-x.neon.tech" and env["PGHOSTADDR"] == "192.0.2.1"


def test_status_warns_about_an_old_backup():
    assert b.status() == 1
    b.BACKUPS.mkdir()
    for days, code in ((3, 1), (0, 0)):
        (b.BACKUPS / f"intern_rec_{datetime.now() - timedelta(days=days):%Y%m%d_%H%M%S}.dump.enc").write_text("x")
        assert b.status() == code
