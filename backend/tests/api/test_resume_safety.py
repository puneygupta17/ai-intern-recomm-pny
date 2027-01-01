"""C1, H9, L35: uploading a resume releases the database connection, copes with a busy parser and with
requests that arrive together."""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from sqlalchemy import func, select

from app.db.session import engine
from app.models import Resume, StudentSkill
from app.services import resume_service
from recsys import resume as pdf_parser
from tests.helpers import error_code, make_pdf, ok, skill_id

TEXT = "Skills: Python, SQL, Docker and DBMS. Built a dashboard for the college fest."


def upload(actor, data: bytes):
    return actor.post("/students/me/resume", files={"file": ("cv.pdf", data, "application/pdf")})


def together(monkeypatch, call, count: int = 4) -> list:
    """Run `call` in parallel, with every request past its profile lock at the same moment if it can be."""
    barrier = Barrier(count)
    original = resume_service.load_profile

    def load_and_wait(db, user):
        profile = original(db, user)
        try:
            barrier.wait(timeout=1)  # times out when the requests take turns, which is the correct behaviour
        except Exception:
            pass
        return profile

    monkeypatch.setattr(resume_service, "load_profile", load_and_wait)
    with ThreadPoolExecutor(count) as pool:
        return list(pool.map(lambda _: call(), range(count)))


def test_parallel_first_uploads_do_not_fail(f, db, monkeypatch):
    s = f.student()
    data = make_pdf(TEXT)
    monkeypatch.setattr(pdf_parser, "BUSY_WAIT_SECONDS", 30)
    responses = together(monkeypatch, lambda: upload(s, data))
    assert [r.status_code for r in responses] == [201] * 4
    assert db.scalar(select(func.count()).select_from(Resume)) == 1


def test_parallel_confirms_do_not_fail(f, db, monkeypatch):
    s = f.student(skills=())
    ids = [skill_id("Python"), skill_id("Docker")]
    responses = together(monkeypatch, lambda: s.post("/students/me/resume/confirm", json={"skill_ids": ids}))
    assert [r.status_code for r in responses] == [200] * 4
    assert db.scalar(select(func.count()).select_from(StudentSkill)) == 2


def test_no_database_connection_is_held_while_parsing(f, monkeypatch):
    s = f.student()
    held = []
    original = resume_service.extract_pdf_text

    def spy(data):
        held.append(engine.pool.checkedout())
        return original(data)

    monkeypatch.setattr(resume_service, "extract_pdf_text", spy)
    ok(upload(s, make_pdf(TEXT)), 201)
    assert held == [0]


def test_busy_parser_is_a_429(f, monkeypatch):
    s = f.student()
    monkeypatch.setattr(pdf_parser, "BUSY_WAIT_SECONDS", 0)
    assert pdf_parser._slots.acquire(blocking=False)
    try:
        response = upload(s, make_pdf(TEXT))
    finally:
        pdf_parser._slots.release()
    assert response.status_code == 429 and error_code(response) == "RATE_LIMITED"


def test_endless_pdf_is_a_422(f, monkeypatch):
    s = f.student()
    original = resume_service.extract_pdf_text
    monkeypatch.setattr(resume_service, "extract_pdf_text", lambda data: original(data, timeout=3))
    response = upload(s, b"%PDF-1.4\n1 0 obj 1 0 R endobj\ntrailer << /Root 1 0 R >>\n%%EOF")
    assert response.status_code == 422 and error_code(response) == "UNREADABLE_PDF"


def test_dbms_is_recognised(f):
    s = f.student()
    body = ok(upload(s, make_pdf(TEXT)), 201)
    assert "Database Management Systems" in {k["name"] for k in body["extracted_skills"]}


def test_filename_loses_control_and_invisible_characters():
    assert resume_service.clean_filename("my\x07 c\u200bv\u202e.pdf\r\n") == "my cv.pdf"
    assert resume_service.clean_filename("\u200b\u200b") == "resume.pdf"
