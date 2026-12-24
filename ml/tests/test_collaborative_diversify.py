"""FR-E-02 (collaborative component) and FR-E-05 (diversification)."""

from types import SimpleNamespace

import numpy as np
import pytest

from recsys.collaborative import ItemItemModel, PopularityModel
from recsys.diversify import diversify


def _model():
    # students 1 and 2 both like A(10) and B(11); student 3 likes C(12) only
    inter = [(1, 10, 5), (1, 11, 3), (2, 10, 3), (2, 11, 5), (3, 12, 1)]
    return ItemItemModel(neighbours=50).fit(inter, [10, 11, 12, 13])


def test_similarity_in_unit_range_with_zero_diagonal():
    m = _model()
    assert np.all(m.sim >= 0) and np.all(m.sim <= 1)
    assert np.all(np.diag(m.sim) == 0)


def test_co_liked_items_score_higher():
    m = _model()
    s = m.score({10: 5.0}, [11, 12, 13])
    assert s[0] > s[1] == s[2] == 0.0
    assert 0 <= s.max() <= 1


def test_empty_history_and_unknown_items():
    m = _model()
    assert m.score({}, [10, 11]).tolist() == [0.0, 0.0]
    assert m.score({10: 1.0}, [999]).tolist() == [0.0]


def test_one_students_own_clicks_give_no_similarity():
    m = ItemItemModel().fit([(1, 10, 5), (1, 11, 3)], [10, 11])
    assert not m.sim.any()
    assert ItemItemModel(min_shared_students=1).fit([(1, 10, 5), (1, 11, 3)], [10, 11]).sim.any()


def test_top_contributor():
    m = _model()
    assert m.top_contributor({10: 5.0, 12: 1.0}, 11) == 10


def test_neighbour_pruning_keeps_k_per_row():
    rng = np.random.default_rng(0)
    inter = [(u, int(i), 1.0) for u in range(30) for i in rng.choice(20, 6, replace=False)]
    m = ItemItemModel(neighbours=3).fit(inter, list(range(20)))
    assert (np.count_nonzero(m.sim, axis=1) <= 3).all()


def test_popularity_scaled():
    p = PopularityModel().fit([(1, 10, 5), (2, 10, 1), (1, 11, 1), (1, 10, 1)])
    assert p.score([10, 11, 12]).tolist() == pytest.approx([1.0, 1 / 6, 0.0])


def _items(companies):
    return [SimpleNamespace(rank=r, company=c) for r, c in enumerate(companies)]


def test_diversify_caps_company():
    out = diversify(_items(["A", "A", "A", "B", "C", "A"]), n=4, k=2, company_of=lambda x: x.company)
    assert [x.company for x in out] == ["A", "A", "B", "C"]


def test_diversify_relaxes_cap_when_needed_and_keeps_order():
    out = diversify(_items(["A", "A", "A", "B"]), n=4, k=2, company_of=lambda x: x.company)
    assert [x.rank for x in out] == [0, 1, 2, 3]


def test_diversify_shorter_than_n():
    out = diversify(_items(["A"]), n=10, k=2, company_of=lambda x: x.company)
    assert len(out) == 1
