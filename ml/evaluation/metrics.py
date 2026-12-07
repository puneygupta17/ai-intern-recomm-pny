"""Ranking metrics. `ranked` is a list of internship ids (best first); `relevance` maps id -> grade
(apply = 2, save = 1). An id missing from `relevance` is not relevant.
"""

from __future__ import annotations

import math
from typing import Mapping, Sequence


def precision_at_k(ranked: Sequence[int], relevance: Mapping[int, int], k: int) -> float:
    return sum(1 for i in ranked[:k] if relevance.get(i, 0) > 0) / k


def recall_at_k(ranked: Sequence[int], relevance: Mapping[int, int], k: int) -> float:
    n_rel = sum(1 for g in relevance.values() if g > 0)
    if n_rel == 0:
        return 0.0
    return sum(1 for i in ranked[:k] if relevance.get(i, 0) > 0) / n_rel


def ndcg_at_k(ranked: Sequence[int], relevance: Mapping[int, int], k: int) -> float:
    """Graded NDCG with gain 2^g − 1 and discount log2(rank + 1)."""
    def dcg(grades):
        return sum((2 ** g - 1) / math.log2(r + 2) for r, g in enumerate(grades))

    ideal = dcg(sorted((g for g in relevance.values() if g > 0), reverse=True)[:k])
    if ideal == 0:
        return 0.0
    return dcg([relevance.get(i, 0) for i in ranked[:k]]) / ideal


def average_precision_at_k(ranked: Sequence[int], relevance: Mapping[int, int], k: int) -> float:
    """AP@k = Σ_{r ≤ k, item r relevant} P@r / min(#relevant, k). MAP is its mean over students."""
    n_rel = sum(1 for g in relevance.values() if g > 0)
    if n_rel == 0:
        return 0.0
    hits, total = 0, 0.0
    for r, i in enumerate(ranked[:k], start=1):
        if relevance.get(i, 0) > 0:
            hits += 1
            total += hits / r
    return total / min(n_rel, k)


def catalogue_coverage(lists: Sequence[Sequence[int]], catalogue_size: int) -> float:
    """Share of the catalogue that appears in at least one recommendation list."""
    return len({i for lst in lists for i in lst}) / catalogue_size
