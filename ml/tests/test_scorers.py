"""FR-E-02: component scores (design §7.4)."""

import numpy as np
import pytest

from recsys.scorers import preference_match, semantic_scores, skill_match

from .conftest import make_internship, make_student


def test_skill_match_worked_example(config):
    # design §7.4b: R = {Python, SQL, Pandas}, P = {Docker}, S = {Python, SQL, Docker} -> 5/7
    m = skill_match(frozenset({1, 2, 4}), make_internship(), config)
    assert m.value == pytest.approx(5 / 7)
    assert m.matched_required == {1, 2} and m.missing_required == {3}
    assert m.matched_preferred == {4} and m.missing_preferred == frozenset()


def test_skill_match_bounds(config):
    i = make_internship()
    assert skill_match(frozenset(), i, config).value == 0.0
    assert skill_match(frozenset({1, 2, 3, 4}), i, config).value == 1.0


def test_semantic_clips_negatives():
    m = np.array([[1.0, 0.0], [-1.0, 0.0], [0.6, 0.8]], dtype=np.float32)
    out = semantic_scores(np.array([1.0, 0.0], dtype=np.float32), m)
    assert out.tolist() == pytest.approx([1.0, 0.0, 0.6])


def test_preference_not_applicable_without_preferences(config):
    assert preference_match(make_student(), make_internship(), config).value is None


def test_preference_city_and_remote(config):
    s = make_student(preferred_city_ids=frozenset({1}))
    assert preference_match(s, make_internship(city_id=1), config).value == 1.0
    assert preference_match(s, make_internship(city_id=2), config).value == 0.0
    remote = preference_match(s, make_internship(work_mode="remote", city_id=None), config)
    assert remote.value == 1.0 and remote.matched == ()  # satisfies location, but no "in Pune" claim


def test_preference_work_mode_partial_credit(config):
    s = make_student(work_mode="remote")
    assert preference_match(s, make_internship(work_mode="remote", city_id=None), config).value == 1.0
    assert preference_match(s, make_internship(work_mode="hybrid"), config).value == 0.5
    assert preference_match(s, make_internship(work_mode="onsite"), config).value == 0.0


def test_preference_stipend_and_duration(config):
    s = make_student(min_stipend=20000, preferred_duration_months=3)
    p = preference_match(s, make_internship(stipend_monthly=10000, duration_months=5), config)
    # stipend 10000/20000 = 0.5; duration 1 - 0.25*2 = 0.5 -> mean 0.5
    assert p.value == pytest.approx(0.5)
    p2 = preference_match(s, make_internship(stipend_monthly=25000, duration_months=3), config)
    assert p2.value == 1.0 and {k for k, _ in p2.matched} == {"STIPEND", "DURATION"}


def test_skill_match_damped_when_posting_lists_few_skills(config):
    one = make_internship(required_skill_ids=frozenset({1}), preferred_skill_ids=frozenset())
    assert skill_match(frozenset({1}), one, config).value == pytest.approx(1 / 3)
    three = make_internship(preferred_skill_ids=frozenset())
    assert skill_match(frozenset({1, 2, 3}), three, config).value == 1.0


def test_preference_skips_unknown_stipend_and_duration(config):
    s = make_student(min_stipend=20000, preferred_duration_months=6, preferred_city_ids=frozenset({1}))
    i = make_internship(city_id=1, stipend_monthly=0, stipend_known=False, duration_known=False)
    p = preference_match(s, i, config)
    assert p.value == 1.0 and p.matched == (("CITY", 1),)


def test_preference_neutral_when_only_unknown_fields_apply(config):
    s = make_student(min_stipend=20000)
    i = make_internship(stipend_monthly=0, stipend_known=False)
    assert preference_match(s, i, config).value == 0.5
