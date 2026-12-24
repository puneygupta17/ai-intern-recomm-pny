"""FR-E-09: short skill names that are also English words must only count when used as skills."""

import pytest
from fpdf import FPDF

from datagen.reference import load_reference
from recsys.resume import extract_pdf_text

REF = load_reference()
MATCHER = REF.matcher()


def names(text: str) -> set[str]:
    return {REF.skills[i].name for i in MATCHER.extract(text)}


AMBIGUOUS = {"C", "R", "Go", "Swift", "Dart", "Ruby", "Rust", "Apache Spark", "Excel"}


@pytest.mark.parametrize("text", [
    "Swift learner who adapts to new environments.", "Go getter with a positive attitude.",
    "Spark of creativity in every project.", "Represented Section C in the finals.", "Vitamin C awareness drive.",
    "Guided by Dr. R Kumar.", "Hostel: Block R, Pune", "Grade: C", "Hobbies: Dart games, cricket.",
    "Excel in academics and sports.", "Worked in the R&D cell.", "Go home knowing you made a difference.",
    "I excel at teamwork.", "Ruby Sharma\nPune", "Passed with grade\nC in drawing.",
])
def test_english_is_not_a_skill(text):
    assert not names(text) & AMBIGUOUS


@pytest.mark.parametrize("text, expected", [
    ("Languages: Python, R, SQL", {"R"}),
    ("Languages: C, C++ and Java", {"C"}),
    ("C/C++", {"C"}),
    ("Microservices in Go and Rust.", {"Go", "Rust"}),
    ("Reporting in Excel.", {"Excel"}),
    ("Proficient in R for statistics", {"R"}),
    ("• Swift\n• Dart\n• Ruby", {"Swift", "Dart", "Ruby"}),
    ("- Go\n- Spark", {"Go", "Apache Spark"}),
    ("Skills: Python R SQL", {"R"}),
    ("PYTHON JAVA REACT EXCEL GIT", {"Excel"}),
    ("SKILLS: SPARK, SWIFT, RUST", {"Apache Spark", "Swift", "Rust"}),
    ("Pipelines built with Spark Streaming", {"Apache Spark"}),
    ("Experience with Go is a plus", {"Go"}),
    ("Internship work involved Dart, Vue.", {"Dart"}),
    ("Internship work involved Excel, Content Writing.", {"Excel"}),
    ("C programming and Apache Spark coursework", {"C", "Apache Spark"}),
])
def test_real_skill_use_is_kept(text, expected):
    assert expected <= names(text)


@pytest.mark.parametrize("text", [
    "Machine \nLearning", "Machine  Learning", "Machine-\nLearning", "Natural Language \n Processing",
])
def test_skill_split_across_spaces_or_lines(text):
    assert names(text) & {"Machine Learning", "Natural Language Processing"}


def test_full_stop_does_not_join_two_sentences():
    assert "React Native" not in names("Built the UI in React. Native speaker of Hindi.")


def _tight_pdf(words: list[str], gap: float) -> bytes:
    """Words placed by position with no space characters, as LaTeX does."""
    pdf = FPDF(unit="pt")
    pdf.add_page()
    pdf.set_font("Helvetica", size=10)
    x = 40.0
    for w in words:
        pdf.text(x, 60, w)
        x += pdf.get_string_width(w) + gap
    return bytes(pdf.output())


def test_tightly_spaced_pdf_keeps_words_apart():
    data = _tight_pdf("Experience with machine learning and computer vision".split(), gap=2.2)
    assert {"Machine Learning", "Computer Vision"} <= names(extract_pdf_text(data).text)


def test_two_column_pdf_keeps_wrapped_skills():
    pdf = FPDF(unit="pt")
    pdf.add_page()
    pdf.set_font("Helvetica", size=10)
    for x, lines in ((40, ["Machine", "Learning"]), (300, ["Built a dashboard for", "the college fest."])):
        for n, line in enumerate(lines):
            pdf.text(x, 60 + 14 * n, line)
    assert "Machine Learning" in names(extract_pdf_text(bytes(pdf.output())).text)
