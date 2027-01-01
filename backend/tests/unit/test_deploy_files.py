"""Checks on the deployment files and on migration 0002's downgrade. No container is built: these read the files."""

from __future__ import annotations

import importlib.util
import os
import re
import subprocess
from pathlib import Path

import pytest
import yaml
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import text

from app.db.session import engine

ROOT = Path(__file__).resolve().parents[3]
compose = yaml.safe_load((ROOT / "docker-compose.yml").read_text(encoding="utf-8"))
backend = compose["services"]["backend"]


def env_example() -> dict[str, str]:
    lines = (ROOT / ".env.example").read_text(encoding="utf-8").splitlines()
    return dict(line.split("=", 1) for line in lines if line and not line.startswith("#"))


def requirement_pins(path: str) -> dict[str, str]:
    lines = (ROOT / path).read_text(encoding="utf-8").splitlines()
    pairs = (line.split("#")[0].strip().split("==") for line in lines)
    return {re.sub(r"\[.*\]", "", p[0]).lower(): p[1] for p in pairs if len(p) == 2}


def test_example_env_has_no_usable_password():
    env = env_example()
    for name in ("POSTGRES_PASSWORD", "JWT_SECRET_KEY", "ADMIN_PASSWORD", "DEMO_PASSWORD"):
        assert env[name] == "", name
    assert "change-me" not in (ROOT / ".env.example").read_text(encoding="utf-8")


def test_example_env_shows_no_synthetic_data_by_default():
    env = env_example()
    assert env["SEED_DEMO"] == "0" and env["SHOW_SYNTHETIC_POSTINGS"] == "0"


def test_compose_passes_on_the_settings_of_the_example_env():
    not_for_the_backend = {"POSTGRES_USER", "POSTGRES_PASSWORD", "POSTGRES_DB", "POSTGRES_HOST", "POSTGRES_PORT",
                           "EMBEDDING_MODEL",  # the image holds only the default model
                           "APP_PORT", "VITE_API_BASE_URL"}
    assert set(env_example()) - not_for_the_backend - set(backend["environment"]) == set()


@pytest.mark.parametrize("seed_demo", ["0", "1"])
def test_compose_loads_demo_data_past_the_remote_database_guard(tmp_path, seed_demo):
    """Runs the backend command of docker-compose.yml with stand-ins for alembic, python and start.sh."""
    log = tmp_path / "log"
    for name in ("alembic", "python", "start.sh"):
        tool = tmp_path / name
        tool.write_text(f'#!/bin/sh\necho "{name} SEED_DEMO=$SEED_DEMO $*" >> "{log}"\n')
        tool.chmod(0o755)
    shell, flag, script = backend["command"]
    script = script.replace("$$", "$").replace("/app/backend/docker/start.sh", str(tmp_path / "start.sh"))
    script = script.replace("/app/backend", str(tmp_path))
    env = {"PATH": f"{tmp_path}{os.pathsep}{os.environ['PATH']}", "SEED_DEMO": seed_demo,
           "SEED_STUDENTS": "7", "SEED_INTERNSHIPS": "9"}
    subprocess.run([shell, flag, script], env=env, check=True)
    calls = log.read_text().splitlines()
    assert calls[-1].startswith("start.sh SEED_DEMO=0")
    seeding = [c for c in calls if "seed.py" in c]
    if seed_demo == "0":
        assert len(calls) == 1
    else:
        assert "--students 7 --internships 9" in seeding[0] and "--allow-real-database" in seeding[0]


def test_compose_backend_reads_the_visitor_address_from_nginx():
    assert backend["environment"]["CLIENT_IP_HEADER"] == "x-forwarded-for"
    assert "X-Forwarded-For $proxy_add_x_forwarded_for" in (ROOT / "frontend" / "nginx.conf").read_text()


def test_nginx_log_has_no_query_string_or_referer():
    conf = (ROOT / "frontend" / "nginx.conf").read_text(encoding="utf-8")
    log_format = conf[conf.index("log_format no_query"):].split(";")[0]
    assert "$path_only" in log_format and "access.log no_query;" in conf
    assert not re.search(r"\$(request_uri|request\b|args|query_string|http_referer)", log_format)


def test_images_leave_out_local_secrets_and_files():
    ignored = (ROOT / ".dockerignore").read_text(encoding="utf-8").splitlines()
    for pattern in ("**/.env", "**/.env.*", "**/outbox", "**/uploads", "**/local-credentials.txt"):
        assert pattern in ignored, pattern


def test_both_images_install_pinned_versions():
    pins = requirement_pins("deploy/constraints.txt")
    for path in ("ml/requirements.txt", "backend/requirements.txt"):
        for name, version in requirement_pins(path).items():
            assert pins.get(name) == version, name
    for path in ("backend/Dockerfile", "deploy/render/Dockerfile"):
        assert "-c deploy/constraints.txt" in (ROOT / path).read_text(encoding="utf-8"), path


def test_reference_data_downgrade_works_when_students_use_it():
    """The tables go in a transaction that is rolled back, so the test database keeps them."""
    path = ROOT / "backend" / "alembic" / "versions" / "0002_seed_reference_data.py"
    spec = importlib.util.spec_from_file_location("migration_0002", path)
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)
    with engine.connect() as conn:
        transaction = conn.begin()
        user = conn.scalar(text("INSERT INTO users (email, password_hash, role, full_name) "
                                "VALUES ('down@demo.example', 'x', 'student', 'Down') RETURNING id"))
        conn.execute(text("INSERT INTO student_profiles (user_id) VALUES (:u)"), {"u": user})
        conn.execute(text("INSERT INTO student_skills (student_id, skill_id, source) VALUES (:u, 1, 'manual')"),
                     {"u": user})
        with Operations.context(MigrationContext.configure(conn)):
            migration.downgrade()
        assert conn.scalar(text("SELECT count(*) FROM skills")) == 0
        transaction.rollback()
