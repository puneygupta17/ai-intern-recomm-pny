"""M18: single letters, "Go", "react" and "ml" in ordinary text are not skills."""

import pytest

from datagen.reference import load_reference

REF = load_reference()
MATCHER = REF.matcher()


def names(text: str) -> set[str]:
    return {REF.skills[i].name for i in MATCHER.extract(text)}


@pytest.mark.parametrize("text", [
    "R. Sharma, Bengaluru", "Signed: A, B, C", "Grade: A, B, C", "Marks: C", "Plan B and C.", "Class XII (C)",
    "Flat No. 12, C, Block", "Hobbies: swimming, Go, chess.", "Hobbies\nchess, Go, carrom",
    "I react quickly and spring into action", "We have to react to change.", "ML of water, 5 ml", "Add 5 mL of it.",
])
def test_ordinary_text(text):
    assert not names(text) & {"C", "R", "Go", "React", "Machine Learning"}


@pytest.mark.parametrize("text, expected", [
    ("Languages: C, R. Experience with Linux.", {"C", "R"}),
    ("R\nPython", {"R"}),
    ("Skills: python, react, node", {"React"}),
    ("Built the site using react and CSS.", {"React"}),
    ("React to Angular migration", {"React", "Angular"}),
    ("Skills: ML, AI", {"Machine Learning"}),
    ("knowledge of ml and dl", {"Machine Learning"}),
    ("Skills: Go, SQL", {"Go"}),
    ("A, B and C++", {"C++"}),
])
def test_skills_are_still_found(text, expected):
    assert expected <= names(text)
