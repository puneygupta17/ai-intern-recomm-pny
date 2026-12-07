"""Content-based score components, each in [0, 1] (design §7.4 a–c)."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .config import RecommenderConfig
from .features import InternshipFeatures, StudentFeatures


# ---------------------------------------------------------------- (a) semantic similarity
def semantic_scores(profile_vec: np.ndarray, internship_matrix: np.ndarray) -> np.ndarray:
    """Cosine similarity of unit vectors, with negatives clipped to 0 (design decision D7)."""
    if internship_matrix.shape[0] == 0:
        return np.zeros(0, dtype=np.float32)
    return np.clip(internship_matrix @ profile_vec, 0.0, 1.0)


# ---------------------------------------------------------------- (b) skill match
@dataclass(frozen=True)
class SkillMatch:
    value: float
    matched_required: frozenset[int]
    missing_required: frozenset[int]
    matched_preferred: frozenset[int]
    missing_preferred: frozenset[int]


def skill_match(student_skills: frozenset[int], i: InternshipFeatures, cfg: RecommenderConfig) -> SkillMatch:
    """Weighted overlap: (w_r·|S∩R| + w_p·|S∩P|) / (w_r·|R| + w_p·|P|)."""
    r, p = i.required_skill_ids, i.preferred_skill_ids
    w_r, w_p = cfg.required_skill_weight, cfg.preferred_skill_weight
    mr, mp = student_skills & r, student_skills & p
    denom = w_r * len(r) + w_p * len(p)  # > 0: every internship has a required skill
    value = (w_r * len(mr) + w_p * len(mp)) / denom
    return SkillMatch(value, frozenset(mr), frozenset(r - mr), frozenset(mp), frozenset(p - mp))


# ---------------------------------------------------------------- (c) preference match
@dataclass(frozen=True)
class PreferenceMatch:
    value: float | None  # None = not applicable (student set no preferences)
    # (type, value) for each sub-score that fully matched; used for explanations
    matched: tuple[tuple[str, object], ...] = ()


def preference_match(s: StudentFeatures, i: InternshipFeatures, cfg: RecommenderConfig) -> PreferenceMatch:
    """Mean of the sub-scores the student has a preference for.

    Applicability depends on the STUDENT only, so every internship gets a value and final scores
    stay comparable across internships (design §10.2, change from §7.4c).
    """
    subs: list[float] = []
    matched: list[tuple[str, object]] = []

    if s.preferred_city_ids:
        # A remote internship is reachable from anywhere, so it satisfies a location preference.
        ok = i.work_mode == "remote" or (i.city_id is not None and i.city_id in s.preferred_city_ids)
        subs.append(1.0 if ok else 0.0)
        if ok and i.work_mode != "remote":
            matched.append(("CITY", i.city_id))

    if s.work_mode != "any":
        if i.work_mode == s.work_mode:
            subs.append(1.0)
            matched.append(("WORK_MODE", i.work_mode))
        elif "hybrid" in (i.work_mode, s.work_mode):
            subs.append(cfg.hybrid_partial_credit)
        else:
            subs.append(0.0)

    if s.min_stipend and s.min_stipend > 0:
        v = min(1.0, i.stipend_monthly / s.min_stipend)
        subs.append(v)
        if v >= 1.0:
            matched.append(("STIPEND", i.stipend_monthly))

    if s.preferred_duration_months:
        gap = abs(i.duration_months - s.preferred_duration_months)
        subs.append(max(0.0, 1.0 - cfg.duration_penalty_per_month * gap))
        if gap == 0:
            matched.append(("DURATION", i.duration_months))

    if not subs:
        return PreferenceMatch(None)
    return PreferenceMatch(sum(subs) / len(subs), tuple(matched))
