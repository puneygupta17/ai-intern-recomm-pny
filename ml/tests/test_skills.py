"""FR-E-09 / FR-S-04: skill normalisation, alias resolution and extraction."""

import pytest

from datagen.reference import load_reference
from recsys.skills import SkillEntry, SkillMatcher, normalise


@pytest.fixture(scope="module")
def matcher():
    return load_reference().matcher()


@pytest.fixture(scope="module")
def ids():
    ref = load_reference()
    return {e.name: i for i, e in ref.skills.items()}


@pytest.mark.parametrize("raw, key", [
    ("React.js", "reactjs"), ("ReactJS", "reactjs"), ("react js", "reactjs"), ("  React_JS ", "reactjs"),
    ("Machine-Learning", "machinelearning"), ("C++", "c++"), ("C#", "c#"), ("Python 3.10", "python3.10"),
])
def test_normalise(raw, key):
    assert normalise(raw) == key


def test_dictionary_size_and_no_collisions():
    ref = load_reference()
    assert len(ref.skills) >= 100  # brief: 100+ skills
    ref.matcher()  # the constructor raises if two skills share a normalised form


@pytest.mark.parametrize("typed, canonical", [
    ("ReactJS", "React"), ("React.js", "React"), ("react", "React"), ("REACT JS", "React"),
    ("sklearn", "Scikit-learn"), ("Golang", "Go"), ("k8s", "Kubernetes"), ("Postgres", "PostgreSQL"),
    ("node.js", "Node.js"), ("NodeJS", "Node.js"), ("ml", "Machine Learning"), ("DSA", "Data Structures and Algorithms"),
])
def test_resolve_aliases(matcher, ids, typed, canonical):
    assert matcher.resolve(typed) == ids[canonical]


def test_resolve_unknown_returns_none(matcher):
    assert matcher.resolve("Pyhton") is None
    assert matcher.resolve("underwater basket weaving") is None


def test_extract_basic(matcher, ids):
    text = "Built dashboards in Power BI and Python (Pandas, NumPy). Deployed with Docker on AWS."
    got = matcher.extract(text)
    assert {ids[n] for n in ["Power BI", "Python", "Pandas", "NumPy", "Docker", "AWS"]} <= got


def test_extract_longest_match_wins(matcher, ids):
    got = matcher.extract("Mobile apps in React Native.")
    assert ids["React Native"] in got and ids["React"] not in got
    got = matcher.extract("Backend in Node.js and ExpressJS")
    assert ids["Node.js"] in got and ids["Express.js"] in got and ids["JavaScript"] not in got


def test_extract_word_boundaries(matcher, ids):
    got = matcher.extract("Experienced with MySQL and HTML5.")
    assert ids["MySQL"] in got and ids["SQL"] not in got  # "SQL" inside "MySQL" is not a separate skill
    assert ids["HTML"] in got and ids["Machine Learning"] not in got  # "ML" inside "HTML" doesn't count


def test_extract_case_sensitive_short_names(matcher, ids):
    assert ids["R"] in matcher.extract("Languages: Python, R, SQL")
    assert ids["C"] in matcher.extract("Languages: C, C++ and Java")
    assert ids["Go"] in matcher.extract("Microservices in Go and Rust.")
    assert ids["Excel"] in matcher.extract("Reporting in Excel.")
    no = matcher.extract("I excel at teamwork. Go-getter attitude. Ref: R.Sharma, grade c")
    assert ids["Excel"] not in no and ids["Go"] not in no and ids["R"] not in no and ids["C"] not in no


def test_extract_cpp_vs_c(matcher, ids):
    got = matcher.extract("Competitive programming in C++")
    assert ids["C++"] in got and ids["C"] not in got


def test_collision_is_rejected():
    with pytest.raises(ValueError):
        SkillMatcher([SkillEntry(1, "React", ("ReactJS",)), SkillEntry(2, "React.js")])
