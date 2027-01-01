"""HybridRecommender: the recommendation pipeline of design §7 (FR-E-01 to FR-E-07, FR-E-10).

    recommend(student, internships, today)
        1. completeness check           → PROFILE_INCOMPLETE
        2. eligibility filter (hard)    → NO_ELIGIBLE_INTERNSHIPS
        3. four component scores in [0, 1]
        4. effective weights (cold start / no preferences → drop and rescale)
        5. final = Σ w·c, sort (final desc, deadline asc, id asc)
        6. diversify top N (≤ k per company)
        7. explanations from the computed values

The class has no database or web code: the backend and the offline evaluation call the same methods.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Mapping, Sequence

import numpy as np

from .collaborative import ItemItemModel
from .config import COMPONENTS, RecommenderConfig
from .diversify import diversify
from .eligibility import filter_eligible
from .embedders import Embedder
from .explain import Explanation, build_explanation
from .features import InternshipFeatures, StudentFeatures, TextBuilder, Vocabulary
from .scorers import PreferenceMatch, SkillMatch, preference_match, semantic_scores, skill_match

CODE_VERSION = "1.0"
PROFILE_INCOMPLETE = "PROFILE_INCOMPLETE"
NO_ELIGIBLE_INTERNSHIPS = "NO_ELIGIBLE_INTERNSHIPS"


@dataclass
class ComponentScores:
    """All four components for a list of candidates; weights are applied later, so tuning
    can try many weight settings without recomputing anything."""

    candidates: list[InternshipFeatures]
    semantic: np.ndarray
    skill: list[SkillMatch]
    preference: list[PreferenceMatch]
    collaborative: np.ndarray | None  # None when the student is cold-start or no model is fitted
    has_preferences: bool
    cold_start: bool

    def matrix(self) -> np.ndarray:
        """candidates × 4 array in COMPONENTS order; non-applicable components are 0."""
        m = np.zeros((len(self.candidates), len(COMPONENTS)), dtype=np.float64)
        m[:, 0] = self.semantic
        m[:, 1] = [s.value for s in self.skill]
        m[:, 2] = [p.value if p.value is not None else 0.0 for p in self.preference]
        if self.collaborative is not None:
            m[:, 3] = self.collaborative
        return m


@dataclass(frozen=True)
class ScoredInternship:
    internship_id: int
    company_id: int
    rank: int
    final_score: float
    components: dict[str, float | None]
    contributions: dict[str, float]
    explanation: Explanation | None


@dataclass(frozen=True)
class RecommendationResult:
    items: list[ScoredInternship]
    reason: str | None
    cold_start: bool
    model_version: str
    candidate_count: int
    weights: dict[str, float]


class InternshipVectorIndex:
    """In-memory cache of internship embeddings (design §7.10). Re-embeds an internship only
    when its text changes."""

    def __init__(self, embedder: Embedder, text_builder: TextBuilder):
        self.embedder = embedder
        self.text_builder = text_builder
        self._vectors: dict[int, np.ndarray] = {}
        self._texts: dict[int, str] = {}

    def ensure(self, internships: Sequence[InternshipFeatures]) -> None:
        todo = []
        for i in internships:
            text = self.text_builder.internship_text(i)
            if self._texts.get(i.internship_id) != text:
                todo.append((i.internship_id, text))
        if todo:
            vecs = self.embedder.encode([t for _, t in todo])
            for (iid, text), v in zip(todo, vecs):
                self._vectors[iid] = v
                self._texts[iid] = text

    def put(self, internship_id: int, text: str, vector: np.ndarray) -> None:
        """Load a vector computed earlier (the backend's internship_embeddings table)."""
        self._vectors[internship_id] = np.asarray(vector, dtype=np.float32)
        self._texts[internship_id] = text

    def has_current(self, i: InternshipFeatures) -> bool:
        """True if a vector exists for exactly this internship's current text."""
        return self._texts.get(i.internship_id) == self.text_builder.internship_text(i)

    def vector(self, internship_id: int) -> np.ndarray:
        return self._vectors[internship_id]

    def matrix(self, internships: Sequence[InternshipFeatures]) -> np.ndarray:
        self.ensure(internships)
        if not internships:
            return np.zeros((0, 1), dtype=np.float32)
        return np.stack([self._vectors[i.internship_id] for i in internships])


class HybridRecommender:
    def __init__(
        self,
        config: RecommenderConfig,
        embedder: Embedder,
        vocab: Vocabulary,
        collaborative: ItemItemModel | None = None,
        titles: Mapping[int, str] | None = None,
    ):
        self.config = config
        self.embedder = embedder
        self.vocab = vocab
        self.text_builder = TextBuilder(vocab)
        self.vectors = InternshipVectorIndex(embedder, self.text_builder)
        self.collaborative = collaborative
        self.titles = dict(titles or {})  # internship titles, for collaborative explanations

    # ------------------------------------------------------------------ helpers
    def set_vocabulary(self, vocab: Vocabulary) -> None:
        """Use new display names (e.g. after an admin renames a skill). Internship texts that change
        are re-embedded on their next use, because the vector index compares texts."""
        self.vocab = vocab
        self.text_builder = TextBuilder(vocab)
        self.vectors.text_builder = self.text_builder

    @property
    def model_version(self) -> str:
        return f"hybrid-{CODE_VERSION}/{self.embedder.name}/w:{self.config.version_hash()}"

    def is_cold_start(self, s: StudentFeatures) -> bool:
        """FR-E-03: fewer than `cold_start_threshold` DISTINCT internships interacted with (D9)."""
        distinct = sum(1 for w in s.history.values() if w > 0)
        return distinct < self.config.cold_start_threshold

    def effective_weights(self, s: StudentFeatures, use_collaborative: bool) -> dict[str, float]:
        """Drop components that can't be computed, then rescale the rest to sum to 1 (D8)."""
        w = dict(self.config.weights)
        if not use_collaborative:
            w["collaborative"] = 0.0
        if not s.has_preferences:
            w["preference"] = 0.0
        total = sum(w.values())
        if total == 0:  # every remaining weight was configured as 0; fall back to semantic + skill
            w = {"semantic": 0.5, "skill": 0.5, "preference": 0.0, "collaborative": 0.0}
            total = 1.0
        return {k: v / total for k, v in w.items()}

    # ------------------------------------------------------------------ scoring
    def components(
        self, s: StudentFeatures, candidates: Sequence[InternshipFeatures], signal_pool: Sequence[int] = (),
    ) -> ComponentScores:
        """`signal_pool` holds ids of other eligible internships that are not being scored. It only decides
        whether the collaborative weight applies, so one internship scored alone (the detail page) gets
        the same weights, and so the same score, as inside the full list."""
        candidates = list(candidates)
        profile_vec = self.embedder.encode([self.text_builder.profile_text(s)])[0]
        sem = semantic_scores(profile_vec, self.vectors.matrix(candidates)) if candidates else np.zeros(0)
        skills = [skill_match(s.skill_ids, i, self.config) for i in candidates]
        prefs = [preference_match(s, i, self.config) for i in candidates]
        cold = self.is_cold_start(s)
        collab = None
        if not cold and self.collaborative is not None:
            collab = self.collaborative.score(s.history, [i.internship_id for i in candidates])
            # no signal for any eligible internship: drop the weight instead of scoring all 0
            if not collab.any() and not self.collaborative.score(s.history, signal_pool).any():
                collab = None
        return ComponentScores(candidates, sem, skills, prefs, collab, s.has_preferences, cold)

    def rank(
        self, s: StudentFeatures, comps: ComponentScores, n: int, weights: Mapping[str, float] | None = None,
        diversify_results: bool = True,
    ) -> tuple[list[int], np.ndarray, dict[str, float]]:
        """Order candidates. Returns (positions into comps.candidates for the top n, all final scores,
        weights used). `weights` overrides the configured ones (tuning / ablation)."""
        if weights is None:
            w = self.effective_weights(s, use_collaborative=comps.collaborative is not None)
        else:
            w = dict(weights)
            if comps.collaborative is None:
                w["collaborative"] = 0.0
            if not comps.has_preferences:
                w["preference"] = 0.0
            total = sum(w.values()) or 1.0
            w = {k: v / total for k, v in w.items()}
        wvec = np.array([w[c] for c in COMPONENTS])
        final = comps.matrix() @ wvec
        cands = comps.candidates
        order = sorted(range(len(cands)), key=lambda k: (-final[k], cands[k].deadline, cands[k].internship_id))
        if diversify_results:
            top = diversify(order, n, self.config.max_per_company, lambda k: cands[k].company_id)
        else:
            top = order[:n]
        return top, final, w

    # ------------------------------------------------------------------ public API
    def recommend(
        self, s: StudentFeatures, internships: Sequence[InternshipFeatures], today: date,
        n: int | None = None, explain: bool = True, signal_pool: Sequence[int] = (),
    ) -> RecommendationResult:
        n = n or self.config.top_n
        cold = self.is_cold_start(s)
        if not s.is_scorable:
            return RecommendationResult([], PROFILE_INCOMPLETE, cold, self.model_version, 0, {})
        candidates = filter_eligible(s, internships, today)
        if not candidates:
            return RecommendationResult([], NO_ELIGIBLE_INTERNSHIPS, cold, self.model_version, 0, {})

        comps = self.components(s, candidates, signal_pool)
        top, final, w = self.rank(s, comps, n)

        items = []
        for rank, k in enumerate(top, start=1):
            i = candidates[k]
            c = {
                "semantic": float(comps.semantic[k]),
                "skill": comps.skill[k].value,
                "preference": comps.preference[k].value,
                "collaborative": float(comps.collaborative[k]) if comps.collaborative is not None else None,
            }
            contrib = {name: w[name] * (c[name] or 0.0) for name in COMPONENTS if w[name] > 0}
            expl = None
            if explain:
                src_title = src_action = None
                if contrib.get("collaborative", 0) > 0 and self.collaborative is not None:
                    src = self.collaborative.top_contributor(s.history, i.internship_id)
                    if src is not None:
                        src_title = self.titles.get(src)
                        src_action = self._action_for_weight(s.history.get(src, 0))
                expl = build_explanation(i, c, w, contrib, comps.skill[k], comps.preference[k], self.vocab,
                                         s.min_stipend, src_title, src_action)
            items.append(ScoredInternship(i.internship_id, i.company_id, rank, float(final[k]), c, contrib, expl))
        return RecommendationResult(items, None, cold, self.model_version, len(candidates), w)

    def _action_for_weight(self, weight: float) -> str:
        iw = self.config.interaction_weights
        if weight >= iw.get("apply", 5.0):
            return "applied to"
        if weight >= iw.get("save", 3.0):
            return "saved"
        return "viewed"

    def rank_applicants(
        self, internship: InternshipFeatures, applicants: Sequence[StudentFeatures]
    ) -> list[tuple[int, float, dict[str, float | None], SkillMatch]]:
        """FR-R-08 (design §7.8): semantic + skill + preference only. Behaviour data (collaborative)
        is never used to rank people. Returns (student_id, score, components, skill_match), best first."""
        if not applicants:
            return []
        ivec = self.vectors.matrix([internship])[0]
        pvecs = self.embedder.encode([self.text_builder.profile_text(s) for s in applicants])
        sem = np.clip(pvecs @ ivec, 0.0, 1.0)
        out = []
        for k, s in enumerate(applicants):
            w = self.effective_weights(s, use_collaborative=False)
            sk = skill_match(s.skill_ids, internship, self.config)
            pr = preference_match(s, internship, self.config)
            comps = {"semantic": float(sem[k]), "skill": sk.value, "preference": pr.value, "collaborative": None}
            score = sum(w[c] * (comps[c] or 0.0) for c in COMPONENTS)
            out.append((s.student_id, score, comps, sk))
        out.sort(key=lambda t: (-t[1], t[0]))
        return out
