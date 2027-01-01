"""Code quality of the repository: linters, build, secrets, module boundaries and pinned versions.

Run from the repo root; the QA site is not needed:
    .venv/bin/python -m pytest -q -p no:cacheprovider qa/tests/test_quality.py
"""

from __future__ import annotations

import ast
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
FRONTEND, RECSYS = REPO / "frontend", REPO / "ml" / "recsys"


@pytest.fixture(scope="session", autouse=True)
def site() -> str:
    """Replaces the shared fixture, which requires the running site."""
    return ""


def run(*command: str, cwd: Path = REPO, **env: str) -> str:
    """Run a command, fail the test with its output if it fails, and return what it printed."""
    result = subprocess.run(command, cwd=cwd, env={**os.environ, **env}, capture_output=True, text=True, timeout=120)
    assert result.returncode == 0, f"{' '.join(command)}\n{(result.stdout + result.stderr)[-3000:]}"
    return result.stdout


# ----------------------------------------------------------------------------- linters and build
@pytest.mark.tc("TC-066")
@pytest.mark.parametrize("folder", ["ml", "backend", "tests", "qa"])
def test_ruff(folder):
    run(sys.executable, "-m", "ruff", "check", "--no-cache", folder)


@pytest.mark.tc("TC-066")
def test_eslint():
    run("npm", "run", "lint", cwd=FRONTEND)


def test_frontend_builds(tmp_path):
    run("npx", "vite", "build", "--outDir", str(tmp_path), "--emptyOutDir", cwd=FRONTEND, VITE_API_BASE_URL="/api/v1")
    assert (tmp_path / "index.html").exists()
    assert list(tmp_path.glob("assets/*.js")) and list(tmp_path.glob("assets/*.css"))


# ----------------------------------------------------------------------------- secrets
PRIVATE = (".env", ".env.neon", "local-credentials.txt", "backend/outbox")


@pytest.mark.tc("TC-054")
@pytest.mark.parametrize("path", PRIVATE)
def test_private_files_are_ignored_and_never_committed(path):
    assert run("git", "ls-files", "--", path) == ""
    assert run("git", "log", "--all", "--oneline", "--", path) == "", f"{path} is in the Git history"
    run("git", "check-ignore", "--no-index", "-q", f"{path}/mail.txt" if path.endswith("outbox") else path)


SECRET_PATTERNS = {
    "private key": r"-----BEGIN [A-Z ]*PRIVATE KEY-----",
    "AWS key": r"\bAKIA[0-9A-Z]{16}\b",
    "GitHub token": r"\b(?:gh[pousr]_|github_pat_)[A-Za-z0-9_]{30,}",
    "sk- API key": r"\bsk-[A-Za-z0-9_-]{24,}",
    "Google key": r"\bAIza[A-Za-z0-9_-]{35}",
    "Slack token": r"\bxox[abprs]-[A-Za-z0-9-]{10,}",
    "Neon password or key": r"\b(?:npg|napi)_[A-Za-z0-9]{10,}",
    "Brevo key": r"\bx(?:keysib|smtpsib)-[a-f0-9]{20,}",
    "Render key": r"\brnd_[A-Za-z0-9]{20,}",
    "JWT": r"\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{20,}",
    # example.com is the reserved placeholder domain; 127.0.0.1 and localhost do not match either
    "password of a remote database": r"postgres(?:ql)?(?:\+\w+)?://[^:/\s]+:[^@/\s]+@(?!db\.example\.com)[\w-]+\.[\w.-]*[a-z]{2,}\b",
}


@pytest.mark.tc("TC-054")
def test_no_key_like_text_in_files():
    """Tracked files and new files that are not ignored. A failure names the place, never the value."""
    found = []
    for name in run("git", "ls-files", "-z", "--cached", "--others", "--exclude-standard").split("\0"):
        path = REPO / name
        if not name or not path.is_file():
            continue
        for number, line in enumerate(path.read_text(errors="ignore").splitlines(), start=1):
            found += [f"{name}:{number} ({kind})" for kind, p in SECRET_PATTERNS.items() if re.search(p, line)]
    if found:
        pytest.fail("key-like text in:\n" + "\n".join(found), pytrace=False)


# ----------------------------------------------------------------------------- design rules of ml/recsys
def test_recsys_imports_no_backend_database_or_web_code():
    allowed = {"recsys", "numpy", "scipy", "sklearn", "pandas", "yaml", "pdfplumber", "pdfminer", "sentence_transformers"}
    bad = []
    for path in RECSYS.rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text())):
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.level == 0:
                names = [node.module]
            else:
                continue
            roots = {n.split(".")[0] for n in names}
            banned = roots & {"sqlite3", "http", "urllib", "socket"}  # database and web code of the standard library
            bad += [f"{path.name}:{node.lineno} {r}" for r in (roots - allowed - sys.stdlib_module_names) | banned]
    assert bad == []


@pytest.mark.tc("TC-055")
def test_student_features_have_no_protected_field():
    tree = ast.parse((RECSYS / "features.py").read_text())
    [cls] = [n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "StudentFeatures"]
    fields = {n.target.id for n in cls.body if isinstance(n, ast.AnnAssign)}
    assert {"student_id", "skill_ids", "cgpa"} <= fields
    protected = ("name", "email", "gender", "sex", "religion", "caste", "photo", "resume", "phone", "age", "birth")
    assert [f for f in fields if set(f.split("_")) & set(protected)] == []


# ----------------------------------------------------------------------------- versions and migrations
@pytest.mark.tc("TC-066")
def test_every_python_requirement_is_pinned():
    files = [n for n in run("git", "ls-files", "--cached", "--others", "--exclude-standard").splitlines()
             if re.fullmatch(r"requirements.*\.txt", Path(n).name)]
    assert len(files) >= 5
    loose = []
    for name in files:
        for line in (REPO / name).read_text().splitlines():
            line = line.split("#")[0].strip()
            if line and not re.fullmatch(r"-r \S+|[\w.-]+(\[[\w,-]+\])?==[\w.+!-]+", line):
                loose.append(f"{name}: {line}")
    assert loose == []


@pytest.mark.tc("TC-066")
def test_every_npm_version_of_the_site_is_exact():
    package = json.loads((FRONTEND / "package.json").read_text())
    versions = {**package["dependencies"], **package["devDependencies"]}
    assert {n: v for n, v in versions.items() if not re.fullmatch(r"\d+\.\d+\.\d+", v)} == {}


def test_alembic_has_one_head():
    from alembic.config import Config
    from alembic.script import ScriptDirectory
    config = Config()
    config.set_main_option("script_location", str(REPO / "backend" / "alembic"))
    assert len(ScriptDirectory.from_config(config).get_heads()) == 1
