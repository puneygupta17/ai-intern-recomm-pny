"""Small pure functions: transitions, upload checks, downloads, settings, LIKE escaping, CGPA rounding, redaction."""

import io
from decimal import Decimal

import pytest

from app.core.config import Settings
from app.core.downloads import pdf_download
from app.core.errors import FileTooLarge
from app.core.logging import redact
from app.services.application_service import TRANSITIONS, allowed_targets
from app.services.lookups import like_pattern, two_decimals
from app.services.resume_service import clean_filename, read_limited


def test_transition_table_matches_design_9_4():
    assert TRANSITIONS == {
        ("applied", "under_review"): "recruiter", ("applied", "rejected"): "recruiter",
        ("applied", "withdrawn"): "student", ("under_review", "shortlisted"): "recruiter",
        ("under_review", "rejected"): "recruiter", ("under_review", "withdrawn"): "student",
        ("shortlisted", "selected"): "recruiter", ("shortlisted", "rejected"): "recruiter",
    }
    for final in ("selected", "rejected", "withdrawn"):
        assert allowed_targets(final, "recruiter") == allowed_targets(final, "student") == []
    assert allowed_targets("shortlisted", "student") == []  # OI-4


def test_read_limited_stops_one_byte_past_the_limit():
    assert read_limited(io.BytesIO(b"a" * 100), 100) == b"a" * 100
    with pytest.raises(FileTooLarge):
        read_limited(io.BytesIO(b"a" * 101), 100)


def test_clean_filename_drops_paths():
    assert clean_filename("../../etc/passwd.pdf") == "passwd.pdf"
    assert clean_filename("C:\\Users\\me\\cv.pdf") == "cv.pdf"
    assert clean_filename(None) == "resume.pdf" and clean_filename("") == "resume.pdf"


def test_pdf_download_encodes_the_filename():
    r = pdf_download(b"%PDF-1.4", 'my "cv"\r\nX-Evil: 1 é.pdf')
    assert r.body == b"%PDF-1.4" and "x-evil" not in r.headers
    assert r.headers["content-disposition"] == "attachment; filename*=utf-8''my%20%22cv%22%0D%0AX-Evil%3A%201%20%C3%A9.pdf"


@pytest.mark.parametrize("given", ["postgres://u:p@h/db?sslmode=require", "postgresql://u:p@h/db?sslmode=require",
                                   "postgresql+psycopg://u:p@h/db?sslmode=require"])
def test_database_url_always_names_the_driver(given):
    settings = Settings(database_url=given, jwt_secret_key="x" * 16)
    assert settings.database_url == "postgresql+psycopg://u:p@h/db?sslmode=require"


def test_like_pattern_escapes_wildcards():
    assert like_pattern("50%_off") == "%50\\%\\_off%"
    assert like_pattern("a\\b") == "%a\\\\b%"


def test_two_decimals_rounds_half_up_br08():
    assert two_decimals(7.255) == Decimal("7.26") and two_decimals(8.0) == Decimal("8.00")
    assert two_decimals(None) is None


@pytest.mark.parametrize("line", [
    'POST /auth/login password=hunter2 ok',
    '{"email": "a@b.c", "password": "hunter2"}',
    'Authorization: Bearer hunter2',
    'url?access_token=hunter2&x=1',
])
def test_redaction_removes_secrets_nfr14(line):
    out = redact(line)
    assert "hunter2" not in out and "[REDACTED]" in out
