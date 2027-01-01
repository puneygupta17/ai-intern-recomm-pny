"""Explanations built only from computed values (FR-E-04, design §7.6).

Every sentence is a template filled with numbers the scorer actually produced, so an
explanation can never claim something the score does not support.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .features import InternshipFeatures, Vocabulary
from .scorers import PreferenceMatch, SkillMatch

SEMANTIC_STRONG = 0.5  # wording thresholds only; they never change the score
SEMANTIC_PARTIAL = 0.3


@dataclass(frozen=True)
class Reason:
    component: str
    text: str
    contribution: float


@dataclass(frozen=True)
class Explanation:
    reasons: tuple[Reason, ...]
    matched_skill_ids: frozenset[int]
    missing_skill_ids: frozenset[int]
    matched_preferences: tuple[tuple[str, str], ...]  # (type, human text)
    components: dict[str, float | None]
    weights: dict[str, float]
    contributions: dict[str, float]
    skill_match: SkillMatch = field(repr=False, default=None)


def _rupees(x: int) -> str:
    return f"₹{x:,}"


def _preference_text(kind: str, value: object, vocab: Vocabulary, min_stipend: int | None) -> str:
    if kind == "CITY":
        return f"In {vocab.cities.get(value, 'your city')}, one of your preferred cities"
    if kind == "WORK_MODE":
        return f"{str(value).capitalize()}, as you prefer"
    if kind == "STIPEND":
        return f"Stipend {_rupees(int(value))} meets your minimum of {_rupees(int(min_stipend or 0))}"
    if kind == "DURATION":
        return f"{value} month{'' if value == 1 else 's'} matches your preferred duration"
    return str(kind)


def build_explanation(
    internship: InternshipFeatures,
    components: dict[str, float | None],
    weights: dict[str, float],
    contributions: dict[str, float],
    skill: SkillMatch,
    pref: PreferenceMatch,
    vocab: Vocabulary,
    min_stipend: int | None = None,
    collab_source_title: str | None = None,
    collab_source_action: str | None = None,
) -> Explanation:
    reasons: list[Reason] = []
    names = vocab.skill_names

    if contributions.get("skill", 0) > 0:
        n_req = len(skill.matched_required) + len(skill.missing_required)
        text = f"You have {len(skill.matched_required)} of {n_req} required skills"
        if skill.matched_required:
            text += f" ({', '.join(names(skill.matched_required))})"
        n_pref = len(skill.matched_preferred) + len(skill.missing_preferred)
        if n_pref:
            text += f", and {len(skill.matched_preferred)} of {n_pref} preferred"
        reasons.append(Reason("skill", text, contributions["skill"]))

    sem = components.get("semantic")
    if contributions.get("semantic", 0) > 0 and sem is not None and sem >= SEMANTIC_PARTIAL:
        strength = "closely match" if sem >= SEMANTIC_STRONG else "partly match"
        reasons.append(Reason("semantic", f"Your skills and interests {strength} this role's description",
                              contributions["semantic"]))

    matched_prefs = tuple((kind, _preference_text(kind, v, vocab, min_stipend)) for kind, v in pref.matched)
    if contributions.get("preference", 0) > 0 and matched_prefs:
        reasons.append(Reason("preference", "; ".join(t for _, t in matched_prefs), contributions["preference"]))

    if contributions.get("collaborative", 0) > 0 and collab_source_title:
        reasons.append(Reason("collaborative",
                              f"Similar to '{collab_source_title}', which you {collab_source_action}",
                              contributions["collaborative"]))

    reasons.sort(key=lambda r: -r.contribution)
    return Explanation(
        reasons=tuple(reasons),
        matched_skill_ids=skill.matched_required | skill.matched_preferred,
        missing_skill_ids=skill.missing_required | skill.missing_preferred,
        matched_preferences=matched_prefs,
        components=components,
        weights=weights,
        contributions=contributions,
        skill_match=skill,
    )
