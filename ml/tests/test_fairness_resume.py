"""NFR-11 (fairness whitelist), NFR-19 (TF-IDF fallback) and FR-S-06 / NFR-08 (PDF text extraction)."""

import dataclasses

import pytest
from fpdf import FPDF

from recsys.embedders import TfidfEmbedder, load_embedder
from recsys.features import StudentFeatures, TextBuilder
from recsys.resume import UnreadablePdf, extract_pdf_text

from .conftest import make_student

ALLOWED_STUDENT_FIELDS = {
    "student_id", "degree_id", "branch_id", "year_of_study", "cgpa", "skill_ids", "interest_category_ids",
    "preferred_city_ids", "work_mode", "min_stipend", "preferred_duration_months", "applied_ids",
    "dismissed_ids", "history",
}
FORBIDDEN = ("name", "email", "gender", "sex", "religion", "caste", "photo", "image", "resume", "dob", "age")


def test_student_features_whitelist():
    fields = {f.name for f in dataclasses.fields(StudentFeatures)}
    assert fields == ALLOWED_STUDENT_FIELDS, "adding a recommender input needs a fairness review (NFR-11)"
    assert not [f for f in fields for word in FORBIDDEN if word in f]


def test_profile_text_uses_only_structured_fields(vocab):
    text = TextBuilder(vocab).profile_text(make_student())
    assert text == "Skills: Docker, Python, SQL. Interests: Data Analytics. Studying B.Tech in Computer Science."


def test_tfidf_embedder_unit_vectors():
    e = TfidfEmbedder(["python data analysis", "react frontend", "figma design"])
    v = e.encode(["python analysis", "react"])
    assert v.shape[0] == 2
    assert (abs((v ** 2).sum(axis=1) - 1) < 1e-5).all()


def test_fallback_to_tfidf_when_model_missing(caplog):
    e = load_embedder("this/model-does-not-exist", ["python data", "react ui"])
    assert e.name == "tfidf"
    assert "falling back to TF-IDF" in caplog.text


def _pdf(lines):
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", size=11)
    for line in lines:
        pdf.cell(0, 8, line, new_x="LMARGIN", new_y="NEXT")
    return bytes(pdf.output())


def test_extract_text_from_pdf():
    out = extract_pdf_text(_pdf(["Skills: Python, SQL, ReactJS", "Projects: dashboard in Power BI"]))
    assert "ReactJS" in out.text and out.page_count == 1


def test_pdf_without_text_is_rejected():
    with pytest.raises(UnreadablePdf):
        extract_pdf_text(_pdf([]))


@pytest.mark.parametrize("data", [b"", b"MZ\x90\x00 not a pdf", b"%PDF-1.7 truncated garbage"])
def test_corrupt_or_wrong_type_rejected(data):
    with pytest.raises(UnreadablePdf):
        extract_pdf_text(data)
