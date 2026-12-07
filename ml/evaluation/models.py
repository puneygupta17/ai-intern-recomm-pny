"""The six compared models plus an oracle ceiling, behind one interface (design §7.12).

Every ranker receives the same eligible, not-yet-seen candidates, so the comparison measures
ranking quality only.
"""

from __future__ import annotations

from typing import Sequence

import numpy as np

from recsys.collaborative import ItemItemModel, PopularityModel
from recsys.config import RecommenderConfig
from recsys.embedders import TfidfEmbedder
from recsys.features import InternshipFeatures, StudentFeatures, TextBuilder, Vocabulary
from recsys.hybrid import ComponentScores, HybridRecommender


def _order(candidates: Sequence[InternshipFeatures], scores: np.ndarray, k: int) -> list[int]:
    """Top-k ids by score; ties broken by deadline then id (same rule as the hybrid)."""
    idx = sorted(range(len(candidates)), key=lambda n: (-scores[n], candidates[n].deadline, candidates[n].internship_id))
    return [candidates[n].internship_id for n in idx[:k]]


class RandomRanker:
    name = "Random"

    def __init__(self, seed: int = 42):
        self.seed = seed

    def rank(self, s: StudentFeatures, candidates, k):
        rng = np.random.default_rng([self.seed, s.student_id])
        return _order(candidates, rng.random(len(candidates)), k)


class PopularityRanker:
    name = "Popularity"

    def __init__(self, model: PopularityModel):
        self.model = model

    def rank(self, s, candidates, k):
        return _order(candidates, self.model.score([c.internship_id for c in candidates]), k)


class TfidfRanker:
    name = "TF-IDF content"

    def __init__(self, internships: Sequence[InternshipFeatures], vocab: Vocabulary):
        self.tb = TextBuilder(vocab)
        texts = [self.tb.internship_text(i) for i in internships]
        self.emb = TfidfEmbedder(texts)
        self.matrix = dict(zip((i.internship_id for i in internships), self.emb.encode(texts)))

    def rank(self, s, candidates, k):
        p = self.emb.encode([self.tb.profile_text(s)])[0]
        m = np.stack([self.matrix[c.internship_id] for c in candidates])
        return _order(candidates, np.clip(m @ p, 0, 1), k)


class CollaborativeRanker:
    """Item-item CF; students with no history at all fall back to popularity."""

    name = "Collaborative"

    def __init__(self, cf: ItemItemModel, popularity: PopularityModel):
        self.cf, self.pop = cf, popularity

    def rank(self, s, candidates, k):
        ids = [c.internship_id for c in candidates]
        scores = self.cf.score(s.history, ids) if s.history else self.pop.score(ids)
        return _order(candidates, scores, k)


class HybridRanker:
    """The production recommender. `weights` overrides the config (tuning / ablation); single-component
    models (e.g. embedding-only) are HybridRankers with one non-zero weight and no diversification."""

    def __init__(self, rec: HybridRecommender, name: str, weights: dict | None = None, diversify: bool = True):
        self.rec, self.name, self.weights, self.diversify = rec, name, weights, diversify
        self.cache: dict[int, ComponentScores] = {}

    def components(self, s, candidates) -> ComponentScores:
        if s.student_id not in self.cache:
            self.cache[s.student_id] = self.rec.components(s, candidates)
        return self.cache[s.student_id]

    def rank(self, s, candidates, k):
        comps = self.components(s, candidates)
        top, _, _ = self.rec.rank(s, comps, k, weights=self.weights, diversify_results=self.diversify)
        return [comps.candidates[n].internship_id for n in top]


class OracleRanker:
    """Ranks by the generator's HIDDEN noise-free utility: an upper reference, not a real model."""

    name = "Oracle (hidden utility)"

    def __init__(self, utility: np.ndarray, student_ids: Sequence[int], internship_ids: Sequence[int]):
        self.u = utility
        self.srow = {s: r for r, s in enumerate(student_ids)}
        self.icol = {i: c for c, i in enumerate(internship_ids)}

    def rank(self, s, candidates, k):
        row = self.u[self.srow[s.student_id]]
        return _order(candidates, np.array([row[self.icol[c.internship_id]] for c in candidates]), k)


def single(component: str) -> dict:
    return {c: (1.0 if c == component else 0.0) for c in ("semantic", "skill", "preference", "collaborative")}


def weight_grid(step: float = 0.1) -> list[dict]:
    n = round(1 / step)
    out = []
    for a in range(n + 1):
        for b in range(n + 1 - a):
            for c in range(n + 1 - a - b):
                d = n - a - b - c
                out.append({"semantic": a / n, "skill": b / n, "preference": c / n, "collaborative": d / n})
    return out


def make_config(base: RecommenderConfig, weights: dict) -> RecommenderConfig:
    return base.with_weights(weights)
