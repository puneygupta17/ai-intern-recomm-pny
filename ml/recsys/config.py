"""Recommender configuration loaded from ml/config/weights.yaml (FR-E-06).

All tunable numbers live here, so changing behaviour never requires a code change.
"""

from __future__ import annotations

import hashlib
import json
import math
from dataclasses import asdict, dataclass, field, replace
from pathlib import Path

import yaml

COMPONENTS: tuple[str, ...] = ("semantic", "skill", "preference", "collaborative")


@dataclass(frozen=True)
class RecommenderConfig:
    weights: dict[str, float]
    required_skill_weight: float = 2.0
    preferred_skill_weight: float = 1.0
    hybrid_partial_credit: float = 0.5
    unknown_preference_value: float = 0.5
    min_skills_for_full_match: int = 3
    duration_penalty_per_month: float = 0.25
    cold_start_threshold: int = 5
    top_n: int = 10
    max_per_company: int = 2
    interaction_weights: dict[str, float] = field(
        default_factory=lambda: {"view": 1.0, "save": 3.0, "apply": 5.0}
    )
    cf_neighbours: int = 50
    cf_min_shared_students: int = 2
    cf_rebuild_after_seconds: int = 900
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"

    def __post_init__(self) -> None:
        if set(self.weights) != set(COMPONENTS):
            raise ValueError(f"weights must have exactly the keys {COMPONENTS}")
        # NaN and infinity pass every range check below (all comparisons with NaN are False)
        numbers = [*self.weights.values(), *self.interaction_weights.values(), self.required_skill_weight,
                   self.preferred_skill_weight, self.hybrid_partial_credit, self.unknown_preference_value,
                   self.duration_penalty_per_month]
        if not all(math.isfinite(x) for x in numbers):
            raise ValueError("weights and other numbers must be finite (no NaN or infinity)")
        if any(w < 0 for w in self.weights.values()):
            raise ValueError("weights must be non-negative")
        if abs(sum(self.weights.values()) - 1.0) > 1e-6:
            raise ValueError(f"weights must sum to 1.0, got {sum(self.weights.values()):.6f}")
        if self.required_skill_weight <= 0 or self.preferred_skill_weight < 0:
            raise ValueError("skill weights must be positive")
        if self.top_n < 1 or self.max_per_company < 1 or self.cold_start_threshold < 0:
            raise ValueError("top_n and max_per_company must be >= 1; cold_start_threshold >= 0")
        if not 0 <= self.hybrid_partial_credit <= 1:
            raise ValueError("hybrid_partial_credit must be in [0, 1]")
        if not 0 <= self.unknown_preference_value <= 1:
            raise ValueError("unknown_preference_value must be in [0, 1]")
        if self.min_skills_for_full_match < 1 or self.cf_min_shared_students < 1:
            raise ValueError("min_skills_for_full_match and cf_min_shared_students must be >= 1")

    @classmethod
    def from_dict(cls, d: dict) -> "RecommenderConfig":
        skill = d.get("skill_match", {})
        pref = d.get("preference", {})
        collab = d.get("collaborative", {})
        emb = d.get("embedding", {})
        defaults = cls(weights={"semantic": 0.35, "skill": 0.35, "preference": 0.15, "collaborative": 0.15})
        return cls(
            weights={k: float(v) for k, v in d["weights"].items()},
            required_skill_weight=float(skill.get("required_weight", defaults.required_skill_weight)),
            preferred_skill_weight=float(skill.get("preferred_weight", defaults.preferred_skill_weight)),
            hybrid_partial_credit=float(pref.get("hybrid_partial_credit", defaults.hybrid_partial_credit)),
            unknown_preference_value=float(pref.get("unknown_value", defaults.unknown_preference_value)),
            min_skills_for_full_match=int(skill.get("min_skills_for_full_match", defaults.min_skills_for_full_match)),
            duration_penalty_per_month=float(
                pref.get("duration_penalty_per_month", defaults.duration_penalty_per_month)
            ),
            cold_start_threshold=int(d.get("cold_start_threshold", defaults.cold_start_threshold)),
            top_n=int(d.get("top_n", defaults.top_n)),
            max_per_company=int(d.get("max_per_company", defaults.max_per_company)),
            interaction_weights={
                k: float(v) for k, v in collab.get("interaction_weights", defaults.interaction_weights).items()
            },
            cf_neighbours=int(collab.get("neighbours", defaults.cf_neighbours)),
            cf_min_shared_students=int(collab.get("min_shared_students", defaults.cf_min_shared_students)),
            cf_rebuild_after_seconds=int(collab.get("rebuild_after_seconds", defaults.cf_rebuild_after_seconds)),
            embedding_model=str(emb.get("model", defaults.embedding_model)),
        )

    @classmethod
    def from_yaml(cls, path: str | Path) -> "RecommenderConfig":
        with open(path, encoding="utf-8") as f:
            return cls.from_dict(yaml.safe_load(f))

    def with_weights(self, weights: dict[str, float]) -> "RecommenderConfig":
        """Return a copy with different component weights (used for tuning and ablation)."""
        return replace(self, weights=dict(weights))

    def version_hash(self) -> str:
        """Short, stable fingerprint of every setting; stored in recommendation logs."""
        canonical = json.dumps(asdict(self), sort_keys=True)
        return hashlib.sha256(canonical.encode()).hexdigest()[:6]
