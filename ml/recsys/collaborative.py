"""Item-item collaborative filtering from implicit feedback (design §7.4d).

Build:  R[u, j] = strongest interaction weight of student u on internship j (view 1, save 3, apply 5)
        normalise each column to unit length; Sim = Rᵀ R (cosine between internships, in [0, 1])
        zero every pair that fewer than `min_shared_students` distinct students share, so one
        student's own clicks never count as "similar students"
        zero the diagonal and keep only the top-k neighbours per internship.
Score:  collab(j) = Σ_i r_ui · Sim[i, j] / Σ_(i≠j) r_ui   (a weighted average, so it stays in [0, 1])
The candidate j itself is left out of the divisor, so opening or saving a posting never lowers its own score.
"""

from __future__ import annotations

import time
from typing import Iterable, Mapping, Sequence

import numpy as np
from scipy import sparse


class ItemItemModel:
    def __init__(self, neighbours: int = 50, min_shared_students: int = 2):
        self.neighbours = neighbours
        self.min_shared_students = min_shared_students
        self.item_index: dict[int, int] = {}
        self.sim: np.ndarray = np.zeros((0, 0), dtype=np.float32)
        self.built_at: float | None = None

    def fit(self, interactions: Iterable[tuple[int, int, float]], item_ids: Sequence[int]) -> "ItemItemModel":
        """interactions: (student_id, internship_id, weight); several rows per pair keep the max."""
        self.item_index = {iid: k for k, iid in enumerate(item_ids)}
        users: dict[int, int] = {}
        best: dict[tuple[int, int], float] = {}
        for sid, iid, w in interactions:
            if iid not in self.item_index or w <= 0:
                continue
            u = users.setdefault(sid, len(users))
            key = (u, self.item_index[iid])
            best[key] = max(best.get(key, 0.0), float(w))
        n_items = len(item_ids)
        if not best:
            self.sim = np.zeros((n_items, n_items), dtype=np.float32)
            self.built_at = time.time()
            return self
        rows, cols = zip(*best.keys())
        r = sparse.csr_matrix((list(best.values()), (rows, cols)), shape=(len(users), n_items), dtype=np.float64)
        norms = np.sqrt(np.asarray(r.multiply(r).sum(axis=0))).ravel()
        norms[norms == 0] = 1.0
        rn = r @ sparse.diags(1.0 / norms)
        sim = (rn.T @ rn).toarray().astype(np.float32)
        np.fill_diagonal(sim, 0.0)
        seen = r.sign()
        shared = (seen.T @ seen).toarray()  # distinct students per pair of internships
        sim[shared < self.min_shared_students] = 0.0
        k = self.neighbours
        if 0 < k < n_items - 1:
            # keep the k largest values in each row, zero the rest
            cut = np.argpartition(-sim, k, axis=1)[:, k:]
            np.put_along_axis(sim, cut, 0.0, axis=1)
        self.sim = np.clip(sim, 0.0, 1.0)
        self.built_at = time.time()
        return self

    def _history_vector(self, history: Mapping[int, float]) -> np.ndarray:
        h = np.zeros(len(self.item_index), dtype=np.float32)
        for iid, w in history.items():
            k = self.item_index.get(iid)
            if k is not None and w > 0:
                h[k] = w
        return h

    def score(self, history: Mapping[int, float], candidate_ids: Sequence[int]) -> np.ndarray:
        h = self._history_vector(history)
        total = h.sum()
        out = np.zeros(len(candidate_ids), dtype=np.float32)
        if total == 0:
            return out
        sums = h @ self.sim
        for n, iid in enumerate(candidate_ids):
            k = self.item_index.get(iid)
            if k is not None and total > h[k]:
                out[n] = sums[k] / (total - h[k])  # the diagonal of sim is 0, so h[k] is not in the sum
        return np.clip(out, 0.0, 1.0)

    def top_contributor(self, history: Mapping[int, float], candidate_id: int) -> int | None:
        """The history internship that contributes most to `candidate_id`'s score (for explanations)."""
        j = self.item_index.get(candidate_id)
        if j is None:
            return None
        best_iid, best_val = None, 0.0
        for iid, w in history.items():
            i = self.item_index.get(iid)
            if i is not None and w * self.sim[i, j] > best_val:
                best_iid, best_val = iid, w * self.sim[i, j]
        return best_iid


class PopularityModel:
    """Weighted interaction count per internship, scaled to [0, 1]. A baseline, and the
    collaborative-only model's fallback for students with no history."""

    def __init__(self):
        self.scores: dict[int, float] = {}

    def fit(self, interactions: Iterable[tuple[int, int, float]]) -> "PopularityModel":
        best: dict[tuple[int, int], float] = {}
        for sid, iid, w in interactions:
            best[(sid, iid)] = max(best.get((sid, iid), 0.0), float(w))
        totals: dict[int, float] = {}
        for (_, iid), w in best.items():
            totals[iid] = totals.get(iid, 0.0) + w
        top = max(totals.values(), default=1.0)
        self.scores = {iid: v / top for iid, v in totals.items()}
        return self

    def score(self, candidate_ids: Sequence[int]) -> np.ndarray:
        return np.array([self.scores.get(i, 0.0) for i in candidate_ids], dtype=np.float32)
