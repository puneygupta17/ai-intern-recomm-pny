"""Plain data objects the recommender works on, plus the text built from them for embeddings.

FAIRNESS (NFR-11): `StudentFeatures` is the ONLY student data the recommender receives. It has
no field for name, email, gender, religion, caste, photo or resume text, so those cannot affect
ranking. `tests/test_fairness.py` fails if anyone adds a field without updating the whitelist.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Mapping

WORK_MODES_STUDENT = ("any", "onsite", "remote", "hybrid")
WORK_MODES_INTERNSHIP = ("onsite", "remote", "hybrid")


@dataclass(frozen=True)
class StudentFeatures:
    student_id: int
    degree_id: int | None
    branch_id: int | None
    year_of_study: int | None
    cgpa: float | None
    skill_ids: frozenset[int]
    interest_category_ids: frozenset[int]
    preferred_city_ids: frozenset[int]
    work_mode: str = "any"
    min_stipend: int | None = None
    preferred_duration_months: int | None = None
    applied_ids: frozenset[int] = frozenset()
    dismissed_ids: frozenset[int] = frozenset()
    # internship_id -> strongest interaction weight (view/save/apply); drives the collaborative signal
    history: Mapping[int, float] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.work_mode not in WORK_MODES_STUDENT:
            raise ValueError(f"unknown work_mode {self.work_mode!r}")

    @property
    def has_preferences(self) -> bool:
        """True if the student set at least one preference the preference component can use."""
        return bool(
            self.preferred_city_ids
            or self.work_mode != "any"
            or (self.min_stipend or 0) > 0
            or self.preferred_duration_months
        )

    @property
    def is_scorable(self) -> bool:
        """FR-E-10: a profile needs skills or interests before it can be scored."""
        return bool(self.skill_ids or self.interest_category_ids)


@dataclass(frozen=True)
class InternshipFeatures:
    internship_id: int
    company_id: int
    title: str
    description: str
    category_id: int
    required_skill_ids: frozenset[int]
    preferred_skill_ids: frozenset[int]
    work_mode: str
    city_id: int | None
    stipend_monthly: int
    duration_months: int
    deadline: date
    is_open: bool = True
    eligible_degree_ids: frozenset[int] = frozenset()  # empty = no restriction
    eligible_branch_ids: frozenset[int] = frozenset()
    eligible_years: frozenset[int] = frozenset()
    min_cgpa: float | None = None
    stipend_known: bool = True  # False when the source does not state it (imported postings)
    duration_known: bool = True

    def __post_init__(self) -> None:
        if self.work_mode not in WORK_MODES_INTERNSHIP:
            raise ValueError(f"unknown work_mode {self.work_mode!r}")
        if not self.required_skill_ids:
            raise ValueError("an internship needs at least one required skill (FR-R-04)")


@dataclass(frozen=True)
class Vocabulary:
    """id -> display name maps, needed to turn ids into text and explanations."""

    skills: Mapping[int, str]
    categories: Mapping[int, str]
    degrees: Mapping[int, str] = field(default_factory=dict)
    branches: Mapping[int, str] = field(default_factory=dict)
    cities: Mapping[int, str] = field(default_factory=dict)

    def skill_names(self, ids) -> list[str]:
        return sorted(self.skills[i] for i in ids if i in self.skills)


class TextBuilder:
    """Builds the texts that are embedded (design §7.2). Sorted names make the text deterministic."""

    def __init__(self, vocab: Vocabulary):
        self.vocab = vocab

    def profile_text(self, s: StudentFeatures) -> str:
        parts = []
        skills = self.vocab.skill_names(s.skill_ids)
        if skills:
            parts.append("Skills: " + ", ".join(skills) + ".")
        interests = sorted(self.vocab.categories[c] for c in s.interest_category_ids if c in self.vocab.categories)
        if interests:
            parts.append("Interests: " + ", ".join(interests) + ".")
        degree = self.vocab.degrees.get(s.degree_id) if s.degree_id else None
        branch = self.vocab.branches.get(s.branch_id) if s.branch_id else None
        if degree and branch:
            parts.append(f"Studying {degree} in {branch}.")
        elif degree or branch:
            parts.append(f"Studying {degree or branch}.")
        return " ".join(parts)

    def internship_text(self, i: InternshipFeatures) -> str:
        parts = [f"{i.title}.", f"Category: {self.vocab.categories.get(i.category_id, '')}."]
        parts.append("Required skills: " + ", ".join(self.vocab.skill_names(i.required_skill_ids)) + ".")
        preferred = self.vocab.skill_names(i.preferred_skill_ids)
        if preferred:
            parts.append("Preferred skills: " + ", ".join(preferred) + ".")
        parts.append(i.description)
        return " ".join(parts)
