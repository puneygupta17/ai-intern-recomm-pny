"""Regression tests for the 1 Jan 2027 break test: H15, M19, L33, L34, L37."""

import csv
import math

import pytest

from datagen.generate import OUT_DIR
from datagen.reference import REPO_ROOT
from evaluation import labelling
from recsys.collaborative import ItemItemModel
from recsys.config import RecommenderConfig
from recsys.embedders import CachedEmbedder
from recsys.explain import _preference_text
from recsys.hybrid import HybridRecommender

from .conftest import TODAY, FakeEmbedder, make_internship, make_student

WEIGHTS = {"semantic": 0.35, "skill": 0.35, "preference": 0.15, "collaborative": 0.15}


def _model() -> ItemItemModel:
    """Two students share internships 1+2 and 1+3, so a history of 1..5 says something about 2 and 3."""
    events = [(s, i, 5.0) for s in (1, 2) for i in (1, 2, 3)]
    return ItemItemModel(min_shared_students=2).fit(events, [1, 2, 3, 4, 5, 6, 7])


def test_one_internship_alone_scores_as_in_the_list_h15(config, vocab):
    rec = HybridRecommender(config, FakeEmbedder(), vocab, collaborative=_model())
    student = make_student(history={1: 5.0, 4: 1.0, 5: 1.0, 101: 1.0, 102: 1.0})  # not cold-start
    pool = [make_internship(i, company_id=i) for i in (2, 6)]  # 6 has no collaborative signal, 2 has one
    listed = {x.internship_id: x.final_score for x in rec.recommend(student, pool, TODAY).items}
    alone = rec.recommend(student, [pool[1]], TODAY, signal_pool=[2]).items[0]
    assert alone.final_score == pytest.approx(listed[6])
    assert rec.recommend(student, [pool[1]], TODAY).items[0].final_score != pytest.approx(listed[6])


def test_viewing_a_posting_does_not_change_its_collaborative_score_h15():
    model = _model()
    before = model.score({1: 5.0}, [2])[0]
    assert before > 0
    assert model.score({1: 5.0, 2: 1.0}, [2])[0] == pytest.approx(before)


def test_duration_text_is_singular_for_one_month_l33(vocab):
    assert _preference_text("DURATION", 1, vocab, None) == "1 month matches your preferred duration"
    assert _preference_text("DURATION", 3, vocab, None) == "3 months matches your preferred duration"


@pytest.mark.parametrize("bad", [math.nan, math.inf])
def test_non_finite_numbers_are_rejected_l34(bad):
    with pytest.raises(ValueError):
        RecommenderConfig(weights={**WEIGHTS, "semantic": bad})
    with pytest.raises(ValueError):
        RecommenderConfig(weights=WEIGHTS, required_skill_weight=bad)
    with pytest.raises(ValueError):
        RecommenderConfig(weights=WEIGHTS, interaction_weights={"view": bad})


def test_embedding_cache_is_keyed_by_model_l37(tmp_path):
    first, second = FakeEmbedder(), FakeEmbedder()
    first.model_name, second.model_name = "model-a", "model-b"
    cache = CachedEmbedder(first, tmp_path / "c.npz")
    cache.encode(["python"])
    cache.flush()
    assert CachedEmbedder(second, tmp_path / "c.npz")._key("python") not in cache._cache


def _read(name: str) -> list[dict]:
    with open(REPO_ROOT / "data" / "labelling" / name, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def test_labelling_pools_match_the_current_recommender_m19():
    """The sheet raters fill in must hold what the tuned hybrid recommends now, on the current data."""
    if not (OUT_DIR / "manifest.json").exists():
        pytest.skip("synthetic data not generated (python -m datagen.generate)")
    try:
        sheet, key = labelling.make_rows()
    except OSError as exc:  # the embedding model is not cached
        pytest.skip(f"embedding model unavailable: {exc}")
    assert _read("labelling_key.csv") == [{k: str(v) for k, v in row.items()} for row in key]
    blank = ("pair_id", "student", "student_profile", "internship")  # raters fill in the other columns
    assert [[r[c] for c in blank] for r in _read("labelling_sheet.csv")] == [[r[c] for c in blank] for r in sheet]


def test_a_labelled_sheet_is_never_overwritten_m19(tmp_path, monkeypatch):
    monkeypatch.setattr(labelling, "OUT", tmp_path)
    (tmp_path / "labelling_sheet.csv").write_text("pair_id,relevance_0_to_3,notes\nS01-01,2,\n", encoding="utf-8")
    with pytest.raises(SystemExit):
        labelling.build()
    assert "S01-01,2" in (tmp_path / "labelling_sheet.csv").read_text(encoding="utf-8")
