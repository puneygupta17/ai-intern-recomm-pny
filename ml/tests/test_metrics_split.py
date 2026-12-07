"""Hand-checked metric values and the no-leakage property of the split."""

import math
from datetime import date, datetime

import pandas as pd
import pytest

from evaluation.metrics import average_precision_at_k, catalogue_coverage, ndcg_at_k, precision_at_k, recall_at_k
from evaluation.models import weight_grid
from evaluation.split import make_split

RANKED = [10, 20, 30, 40, 50]
REL = {20: 2, 40: 1, 99: 1}  # 99 is relevant but never recommended


def test_precision_recall():
    assert precision_at_k(RANKED, REL, 5) == pytest.approx(2 / 5)
    assert recall_at_k(RANKED, REL, 5) == pytest.approx(2 / 3)
    assert recall_at_k(RANKED, {}, 5) == 0.0


def test_ndcg_hand_computed():
    dcg = 3 / math.log2(3) + 1 / math.log2(5)
    idcg = 3 / math.log2(2) + 1 / math.log2(3) + 1 / math.log2(4)
    assert ndcg_at_k(RANKED, REL, 10) == pytest.approx(dcg / idcg)
    assert ndcg_at_k([20, 40, 99], REL, 10) == pytest.approx(1.0)


def test_average_precision():
    # hits at ranks 2 and 4: (1/2 + 2/4) / min(3, 10)
    assert average_precision_at_k(RANKED, REL, 10) == pytest.approx((0.5 + 0.5) / 3)


def test_coverage():
    assert catalogue_coverage([[1, 2], [2, 3]], 10) == pytest.approx(0.3)


def test_weight_grid_sums_to_one():
    g = weight_grid(0.1)
    assert len(g) == 286
    assert all(abs(sum(w.values()) - 1) < 1e-9 for w in g)


def test_split_has_no_leakage():
    ts = lambda d: datetime(2027, 1, d)  # noqa: E731
    inter = pd.DataFrame([
        (1, 100, "view", ts(1)), (1, 100, "save", ts(14)),   # pair first seen in train; save after T2
        (1, 200, "view", ts(5)), (1, 200, "apply", ts(6)),   # validation pair (first seen in [T1, T2))
        (1, 300, "view", ts(10)), (1, 300, "apply", ts(11)), # test pair
        (2, 100, "apply", ts(2)),
    ], columns=["student_id", "internship_id", "type", "timestamp"])
    val, test, (t1, t2) = make_split(inter, date(2027, 1, 15), val_days=6, test_days=6)
    assert (t1, t2) == (datetime(2027, 1, 3), datetime(2027, 1, 9))
    assert (val.history["timestamp"] < t1).all() and (test.history["timestamp"] < t2).all()
    assert val.targets == {1: {200: 2}}
    assert test.targets == {1: {300: 2}}  # the later save of 100 is NOT a test target: 100 was seen in train
    assert 300 not in test.seen[1] and 200 in test.seen[1]
