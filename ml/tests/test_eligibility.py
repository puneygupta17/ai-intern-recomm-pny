"""FR-E-01: each hard rule removes the internship; D16: missing student data fails a restricting rule."""

from datetime import date

import pytest

from recsys.eligibility import Rule, eligibility_failures, filter_eligible

from .conftest import TODAY, make_internship, make_student


def test_eligible_when_no_restrictions():
    assert eligibility_failures(make_student(), make_internship(), TODAY) == []


@pytest.mark.parametrize("student_kw, internship_kw, rule", [
    ({}, {"is_open": False}, Rule.CLOSED),
    ({}, {"deadline": date(2027, 1, 14)}, Rule.DEADLINE),
    ({"degree_id": 2}, {"eligible_degree_ids": frozenset({1})}, Rule.DEGREE),
    ({"branch_id": 2}, {"eligible_branch_ids": frozenset({1})}, Rule.BRANCH),
    ({"year_of_study": 2}, {"eligible_years": frozenset({3, 4})}, Rule.YEAR),
    ({"cgpa": 6.9}, {"min_cgpa": 7.0}, Rule.CGPA),
    ({"applied_ids": frozenset({100})}, {}, Rule.APPLIED),
    ({"dismissed_ids": frozenset({100})}, {}, Rule.DISMISSED),
])
def test_each_rule(student_kw, internship_kw, rule):
    assert rule in eligibility_failures(make_student(**student_kw), make_internship(**internship_kw), TODAY)


def test_deadline_today_is_still_open():
    assert eligibility_failures(make_student(), make_internship(deadline=TODAY), TODAY) == []


def test_cgpa_equal_to_minimum_passes():
    assert eligibility_failures(make_student(cgpa=7.0), make_internship(min_cgpa=7.0), TODAY) == []


@pytest.mark.parametrize("student_kw, internship_kw, rule", [
    ({"cgpa": None}, {"min_cgpa": 6.0}, Rule.CGPA),
    ({"year_of_study": None}, {"eligible_years": frozenset({3})}, Rule.YEAR),
    ({"branch_id": None}, {"eligible_branch_ids": frozenset({1})}, Rule.BRANCH),
])
def test_missing_student_data_fails_restricting_rule(student_kw, internship_kw, rule):
    assert rule in eligibility_failures(make_student(**student_kw), make_internship(**internship_kw), TODAY)


def test_missing_data_is_fine_when_unrestricted():
    s = make_student(cgpa=None, year_of_study=None, branch_id=None, degree_id=None)
    assert eligibility_failures(s, make_internship(), TODAY) == []


def test_filter_keeps_only_eligible():
    ok, bad = make_internship(1), make_internship(2, min_cgpa=9.5)
    assert [i.internship_id for i in filter_eligible(make_student(), [ok, bad], TODAY)] == [1]
