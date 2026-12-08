"""Student profile and resume: FR-S-03 to FR-S-07, FR-S-16, FR-S-17, BR-06, BR-08, NFR-08, NFR-12."""

from pathlib import Path

from sqlalchemy import func, select

from app.core.config import get_settings
from app.models import Application, Interaction, Resume, StudentProfile, User
from tests.helpers import API, PASSWORD, error_code, make_pdf, ok, skill_id

RESUME_TEXT = ("Asha Verma - Computer Science student. Skills: Python, ReactJS, Node JS, Docker and Git. "
               "Built a FastAPI service backed by PostgreSQL. Interests: machine learning.")


def upload(actor, data: bytes, name="resume.pdf", content_type="application/pdf"):
    return actor.post("/students/me/resume", files={"file": (name, data, content_type)})


def upload_dir() -> Path:
    s = get_settings()
    return s.resolve(s.upload_dir)


# ----------------------------------------------------------------------------- profile
def test_profile_starts_empty_and_education_persists(f):
    s = f.register("student")
    p = ok(s.get("/students/me/profile"))
    assert p["skills"] == [] and p["completeness"] == {"has_skills": False, "has_interests": False,
                                                       "has_education": False}
    p = ok(s.put("/students/me/profile", json={"institution": " IIT Test ", "degree_id": 1, "branch_id": 2,
                                               "year_of_study": 3, "graduation_year": 2028, "cgpa": 8.456}))
    assert p["institution"] == "IIT Test" and p["degree"]["name"] == "B.Tech"
    assert p["cgpa"] == 8.46  # BR-08: two decimal places
    assert p["completeness"]["has_education"]


def test_profile_rejects_out_of_range_cgpa_and_unknown_degree(f):
    s = f.register("student")
    assert s.put("/students/me/profile", json={"cgpa": 10.5}).status_code == 422
    r = s.put("/students/me/profile", json={"degree_id": 999})
    assert r.status_code == 422 and r.json()["error"]["details"][0]["field"] == "degree_id"


def test_skills_put_replaces_the_set(f):
    s = f.register("student")
    p = ok(s.put("/students/me/skills", json={"skills": [{"skill_id": skill_id("Python"), "proficiency": "advanced"},
                                                         {"skill_id": skill_id("SQL")}]}))
    assert [x["skill"]["name"] for x in p["skills"]] == ["Python", "SQL"]
    assert p["skills"][0]["proficiency"] == "advanced" and p["skills"][0]["source"] == "manual"
    p = ok(s.put("/students/me/skills", json={"skills": [{"skill_id": skill_id("Docker")}]}))
    assert [x["skill"]["name"] for x in p["skills"]] == ["Docker"]


def test_skills_reject_unknown_duplicate_and_inactive(f):
    s = f.register("student")
    assert s.put("/students/me/skills", json={"skills": [{"skill_id": 99999}]}).status_code == 422
    py = skill_id("Python")
    assert s.put("/students/me/skills", json={"skills": [{"skill_id": py}, {"skill_id": py}]}).status_code == 422
    ok(f.admin().patch(f"/admin/skills/{skill_id('Go')}", json={"is_active": False}))
    assert s.put("/students/me/skills", json={"skills": [{"skill_id": skill_id("Go")}]}).status_code == 422


def test_inactive_skill_already_on_profile_can_stay(f):
    s = f.student(skills=("Python", "Go"))
    ok(f.admin().patch(f"/admin/skills/{skill_id('Go')}", json={"is_active": False}))
    p = ok(s.put("/students/me/skills", json={"skills": [{"skill_id": skill_id("Go")}]}))
    assert [x["skill"]["name"] for x in p["skills"]] == ["Go"]


def test_preferences_persist(f):
    s = f.register("student")
    p = ok(s.put("/students/me/preferences", json={"interest_category_ids": [1, 4], "preferred_city_ids": [3],
                                                   "work_mode": "remote", "min_stipend": 10000,
                                                   "preferred_duration_months": 6, "available_from": "2027-05-01"}))
    assert [c["name"] for c in p["interests"]] == ["Data Science", "Web Development"]
    assert p["preferred_cities"][0]["name"] == "Pune" and p["work_mode"] == "remote"
    assert p["min_stipend"] == 10000 and p["available_from"] == "2027-05-01"
    assert s.put("/students/me/preferences", json={"preferred_city_ids": [12345]}).status_code == 422


def test_skill_autocomplete_matches_names_and_aliases(f):
    s = f.register("student")
    names = [x["name"] for x in ok(s.get("/skills", params={"q": "reactjs"}))["items"]]
    assert names == ["React"]
    page = ok(s.get("/skills", params={"q": "java", "size": 5}))
    assert {"Java", "JavaScript"} <= {x["name"] for x in page["items"]} and page["size"] == 5


# ----------------------------------------------------------------------------- resume
def test_upload_extracts_skills_without_saving_them_then_confirm_adds(f):
    s = f.student(skills=("SQL",))
    body = ok(upload(s, make_pdf(RESUME_TEXT)), 201)
    names = {x["name"] for x in body["extracted_skills"]}
    assert {"Python", "React", "Node.js", "Docker", "Git", "FastAPI", "PostgreSQL", "Machine Learning"} <= names
    assert body["resume"]["original_filename"] == "resume.pdf" and body["resume"]["page_count"] == 1
    # BR-06: nothing is added before confirmation
    assert [x["skill"]["name"] for x in ok(s.get("/students/me/profile"))["skills"]] == ["SQL"]

    p = ok(s.post("/students/me/resume/confirm", json={"skill_ids": [skill_id("Python"), skill_id("React")]}))
    skills = {x["skill"]["name"]: x["source"] for x in p["skills"]}
    assert skills == {"SQL": "manual", "Python": "resume", "React": "resume"}  # added, existing kept


def test_resume_text_is_not_stored_anywhere(f, db):
    s = f.student()
    ok(upload(s, make_pdf(RESUME_TEXT)), 201)
    row = db.scalar(select(Resume))
    assert set(c.name for c in Resume.__table__.columns) == {
        "id", "student_id", "stored_filename", "original_filename", "size_bytes", "page_count", "created_at"}
    assert row.size_bytes > 0 and (upload_dir() / row.stored_filename).is_file()


def test_rejects_non_pdf_by_extension_mime_and_magic_bytes(f):
    s = f.student()
    for r in (upload(s, b"hello", name="cv.txt", content_type="text/plain"),
              upload(s, make_pdf(RESUME_TEXT), name="cv.pdf", content_type="image/png"),
              upload(s, b"GIF89a not really a pdf", name="cv.pdf")):
        assert r.status_code == 415 and error_code(r) == "UNSUPPORTED_MEDIA_TYPE"


def test_rejects_oversized_file(f):
    s = f.student()
    big = b"%PDF-1.4\n" + b"0" * (get_settings().max_upload_mb * 1024 * 1024 + 10)
    r = upload(s, big)
    assert r.status_code == 413 and error_code(r) == "FILE_TOO_LARGE"


def test_rejects_pdf_without_text_layer(f):
    from fpdf import FPDF
    pdf = FPDF()
    pdf.add_page()  # an empty page: valid PDF, no text
    r = upload(f.student(), bytes(pdf.output()))
    assert r.status_code == 422 and error_code(r) == "UNREADABLE_PDF"


def test_replacing_a_resume_deletes_the_old_file(f, db):
    s = f.student()
    ok(upload(s, make_pdf(RESUME_TEXT)), 201)
    first = db.scalar(select(Resume.stored_filename))
    ok(upload(s, make_pdf(RESUME_TEXT + " Java."), name="v2.pdf"), 201)
    db.expire_all()
    second = db.scalar(select(Resume.stored_filename))
    assert first != second
    assert not (upload_dir() / first).exists() and (upload_dir() / second).exists()
    assert ok(s.get("/students/me/resume"))["original_filename"] == "v2.pdf"


def test_download_and_delete_resume(f, db):
    s = f.student()
    data = make_pdf(RESUME_TEXT)
    ok(upload(s, data), 201)
    r = s.get("/students/me/resume/file")
    assert r.status_code == 200 and r.content == data
    assert r.headers["content-type"] == "application/pdf" and r.headers["content-disposition"].startswith("attachment")
    stored = db.scalar(select(Resume.stored_filename))
    ok(s.post("/students/me/resume/confirm", json={"skill_ids": [skill_id("Docker")]}))
    assert s.delete("/students/me/resume").status_code == 204
    assert not (upload_dir() / stored).exists()
    assert s.get("/students/me/resume").status_code == 404
    assert "Docker" in {x["skill"]["name"] for x in ok(s.get("/students/me/profile"))["skills"]}  # FR-S-16
    assert s.delete("/students/me/resume").status_code == 404


def test_delete_account_removes_everything(f, db, client):
    s = f.student()
    posting = f.posting()
    ok(s.post(f"/internships/{posting['id']}/applications", json={}), 201)
    ok(upload(s, make_pdf(RESUME_TEXT)), 201)
    stored = db.scalar(select(Resume.stored_filename))

    r = s.post("/students/me/delete-account", json={"password": "wrong-password"})
    assert r.status_code == 401 and error_code(r) == "INVALID_CREDENTIALS"
    assert s.post("/students/me/delete-account", json={"password": PASSWORD}).status_code == 204

    db.expire_all()
    assert db.get(User, s.id) is None and db.get(StudentProfile, s.id) is None
    for model in (Application, Interaction, Resume):
        assert db.scalar(select(func.count()).select_from(model)) == 0
    assert not (upload_dir() / stored).exists()
    login = client.post(f"{API}/auth/login", json={"email": s.user["email"], "password": PASSWORD})
    assert login.status_code == 401
