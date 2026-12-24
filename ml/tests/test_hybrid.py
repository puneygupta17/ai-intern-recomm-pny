"""FR-E-02 to FR-E-06, FR-E-10, FR-R-08: the end-to-end recommender pipeline."""

from datetime import date

import pytest

from recsys.collaborative import ItemItemModel
from recsys.config import RecommenderConfig
from recsys.hybrid import NO_ELIGIBLE_INTERNSHIPS, PROFILE_INCOMPLETE, HybridRecommender

from .conftest import TODAY, FakeEmbedder, make_internship, make_student


def _rec(config, vocab, collab=None):
    return HybridRecommender(config, FakeEmbedder(), vocab, collaborative=collab, titles={200: "Data Intern"})


def _catalogue():
    return [
        make_internship(1, company_id=1),
        make_internship(2, company_id=1, required_skill_ids=frozenset({5}), preferred_skill_ids=frozenset(),
                        category_id=2, title="Frontend Intern", description="React user interfaces."),
        make_internship(3, company_id=2, required_skill_ids=frozenset({1, 2})),
        make_internship(4, company_id=3, required_skill_ids=frozenset({6}), preferred_skill_ids=frozenset(),
                        category_id=3, title="Design Intern", description="Figma prototypes."),
    ]


def test_profile_incomplete(config, vocab):
    s = make_student(skill_ids=frozenset(), interest_category_ids=frozenset())
    r = _rec(config, vocab).recommend(s, _catalogue(), TODAY)
    assert r.items == [] and r.reason == PROFILE_INCOMPLETE


def test_no_eligible(config, vocab):
    closed = [make_internship(1, deadline=date(2026, 1, 1))]
    r = _rec(config, vocab).recommend(make_student(), closed, TODAY)
    assert r.items == [] and r.reason == NO_ELIGIBLE_INTERNSHIPS


def test_scores_in_range_and_contributions_sum_to_final(config, vocab):
    r = _rec(config, vocab).recommend(make_student(preferred_city_ids=frozenset({1})), _catalogue(), TODAY)
    assert r.reason is None and len(r.items) == 4
    for item in r.items:
        assert 0.0 <= item.final_score <= 1.0
        assert sum(item.contributions.values()) == pytest.approx(item.final_score, abs=1e-3)
        for v in item.components.values():
            assert v is None or 0.0 <= v <= 1.0
    scores = [i.final_score for i in r.items]
    assert scores == sorted(scores, reverse=True)


def test_cold_start_drops_collaborative_and_rescales(config, vocab):
    s = make_student(preferred_city_ids=frozenset({1}))  # no history -> cold start
    rec = _rec(config, vocab)
    w = rec.effective_weights(s, use_collaborative=not rec.is_cold_start(s))
    assert rec.is_cold_start(s)
    assert w["collaborative"] == 0
    assert w["semantic"] == pytest.approx(0.35 / 0.85, abs=1e-9)  # 0.412
    assert sum(w.values()) == pytest.approx(1.0)


def test_cold_start_counts_distinct_internships(config, vocab):
    rec = _rec(config, vocab)
    assert rec.is_cold_start(make_student(history={1: 1.0, 2: 1.0, 3: 1.0, 4: 1.0}))
    assert not rec.is_cold_start(make_student(history={1: 1.0, 2: 1.0, 3: 1.0, 4: 1.0, 5: 3.0}))


def test_no_preferences_drops_preference_weight(config, vocab):
    w = _rec(config, vocab).effective_weights(make_student(), use_collaborative=False)
    assert w["preference"] == 0 and w["collaborative"] == 0
    assert w["semantic"] == pytest.approx(0.5) and w["skill"] == pytest.approx(0.5)


def test_warm_student_uses_collaborative(config, vocab):
    history = {200: 5.0, 201: 3.0, 202: 1.0, 203: 1.0, 204: 1.0}
    inter = [(9, 200, 5), (9, 1, 5), (6, 200, 3), (6, 1, 3), (8, 201, 3), (8, 1, 3), (7, 3, 1)]
    collab = ItemItemModel().fit(inter, [1, 2, 3, 4, 200, 201, 202, 203, 204])
    s = make_student(history=history)
    r = _rec(config, vocab, collab).recommend(s, _catalogue(), TODAY)
    assert not r.cold_start and r.weights["collaborative"] > 0
    top = {i.internship_id: i for i in r.items}
    assert top[1].components["collaborative"] > 0
    texts = [reason.text for reason in top[1].explanation.reasons]
    assert any("Similar to 'Data Intern'" in t for t in texts)


def test_explanation_matches_actual_skill_sets(config, vocab):
    r = _rec(config, vocab).recommend(make_student(), _catalogue(), TODAY)
    item = next(i for i in r.items if i.internship_id == 1)
    e = item.explanation
    assert e.matched_skill_ids == {1, 2, 4} and e.missing_skill_ids == {3}
    assert any(reason.text.startswith("You have 2 of 3 required skills (Python, SQL)") for reason in e.reasons)


def test_diversification_applied(vocab):
    cfg = RecommenderConfig(weights={"semantic": 0.35, "skill": 0.35, "preference": 0.15, "collaborative": 0.15},
                            max_per_company=1, top_n=2)
    items = [make_internship(i, company_id=1) for i in range(1, 4)] + [make_internship(9, company_id=2)]
    r = _rec(cfg, vocab).recommend(make_student(), items, TODAY)
    assert [i.company_id for i in r.items] == [1, 2]


def test_deterministic_tie_break(config, vocab):
    same = [make_internship(i, company_id=i) for i in (5, 3, 4)]
    r = _rec(config, vocab).recommend(make_student(), same, TODAY)
    assert [i.internship_id for i in r.items] == [3, 4, 5]


def test_weights_from_config_change_results(vocab):
    """FR-E-06: changing the config alone changes the ranking."""
    s = make_student(skill_ids=frozenset({5}), interest_category_ids=frozenset({1}))
    cat = _catalogue()
    skill_only = RecommenderConfig(weights={"semantic": 0.0, "skill": 1.0, "preference": 0.0, "collaborative": 0.0})
    r = _rec(skill_only, vocab).recommend(s, cat, TODAY, n=1)
    assert r.items[0].internship_id == 2  # the only internship needing React


def test_model_version_reflects_config(config, vocab):
    a = _rec(config, vocab).model_version
    b = _rec(config.with_weights({"semantic": 0.5, "skill": 0.5, "preference": 0, "collaborative": 0}), vocab).model_version
    assert a != b and a.startswith("hybrid-1.0/fake/w:")


def test_rank_applicants_ignores_behaviour(config, vocab):
    i = make_internship(1)
    strong = make_student(student_id=1, skill_ids=frozenset({1, 2, 3, 4}))
    weak = make_student(student_id=2, skill_ids=frozenset({6}), history={k: 5.0 for k in range(50)})
    ranked = _rec(config, vocab).rank_applicants(i, [weak, strong])
    assert [sid for sid, *_ in ranked] == [1, 2]
    assert all(comps["collaborative"] is None for _, _, comps, _ in ranked)


def test_config_validation():
    with pytest.raises(ValueError):
        RecommenderConfig(weights={"semantic": 0.5, "skill": 0.5, "preference": 0.5, "collaborative": 0.0})
    with pytest.raises(ValueError):
        RecommenderConfig(weights={"semantic": 1.0})


def test_config_loads_from_yaml():
    from datagen.reference import REPO_ROOT

    cfg = RecommenderConfig.from_yaml(REPO_ROOT / "ml" / "config" / "weights.yaml")
    assert sum(cfg.weights.values()) == pytest.approx(1.0)
    assert cfg.top_n == 10 and cfg.max_per_company == 2 and cfg.cold_start_threshold == 5


def test_vector_index_put_and_vocabulary_swap(config, vocab):
    """Backend hooks: preloaded vectors are reused; a renamed skill changes the text, so it is re-embedded."""
    import numpy as np

    from recsys.features import Vocabulary
    i = make_internship(1)
    rec = HybridRecommender(config, FakeEmbedder(), vocab)
    text = rec.text_builder.internship_text(i)
    rec.vectors.put(1, text, np.ones(64, dtype=np.float32))
    assert rec.vectors.has_current(i)
    renamed = Vocabulary(skills={**vocab.skills, 1: "Python 3"}, categories=vocab.categories,
                         degrees=vocab.degrees, branches=vocab.branches, cities=vocab.cities)
    rec.set_vocabulary(renamed)
    assert not rec.vectors.has_current(i)
    rec.vectors.ensure([i])
    assert rec.vectors.has_current(i)


def test_no_collaborative_signal_drops_the_weight(config, vocab):
    collab = ItemItemModel().fit([], [1, 2, 3, 4, 5])
    s = make_student(history={1: 1.0, 2: 1.0, 3: 1.0, 4: 1.0, 5: 1.0})
    r = _rec(config, vocab, collab).recommend(s, _catalogue(), TODAY)
    assert not r.cold_start and r.weights["collaborative"] == 0
    assert all(i.components["collaborative"] is None for i in r.items)
