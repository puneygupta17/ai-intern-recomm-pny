"""Skill normalisation, alias resolution and resume skill extraction (design §7.7, FR-E-09)."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Iterable

_SEPARATORS = re.compile(r"[\s_\-]+")
_VERSION_DOT = re.compile(r"(?<=\d)\.(?=\d)")


def normalise(text: str) -> str:
    """Canonical lookup key for a skill name.

    "React.js", "ReactJS", "react js" -> "reactjs";  "Machine-Learning" -> "machinelearning";
    "C++" -> "c++"; "Python 3.10" -> "python3.10" (dots between digits are kept).
    """
    t = _SEPARATORS.sub(" ", text.strip().lower())
    t = _VERSION_DOT.sub("\x00", t).replace(".", "").replace("\x00", ".")
    return t.replace(" ", "")


@dataclass(frozen=True)
class SkillEntry:
    id: int
    name: str
    aliases: tuple[str, ...] = ()
    skill_type: str = "concept"
    case_sensitive: bool = False
    domains: tuple[str, ...] = field(default=(), compare=False)

    @property
    def surface_forms(self) -> tuple[str, ...]:
        return (self.name, *self.aliases)


def _pattern_for(form: str, case_sensitive: bool) -> re.Pattern:
    """Regex for one surface form: flexible separators between word parts, strict boundaries."""
    parts = [p for p in re.split(r"[\s._\-]+", form.strip()) if p]
    body = r"[\s._\-]?".join(re.escape(p) for p in parts)
    if case_sensitive:
        # Short or English-like names ("C", "R", "Go", "Excel"): case must match exactly, and the
        # token must not touch letters, digits, + # or -, nor a dot that continues a word
        # ("Go-getter", "R.Sharma" don't match; "...and Excel." at a sentence end does).
        return re.compile(rf"(?<![A-Za-z0-9+#.\-]){body}(?![A-Za-z0-9+#\-]|\.[A-Za-z0-9])")
    return re.compile(rf"(?<![A-Za-z0-9+#]){body}(?![A-Za-z0-9+#])", re.IGNORECASE)


class SkillMatcher:
    """Resolves typed skill names to ids and extracts skills from free text."""

    def __init__(self, entries: Iterable[SkillEntry]):
        self.entries: dict[int, SkillEntry] = {}
        self.lookup: dict[str, int] = {}
        forms: list[tuple[str, SkillEntry]] = []
        for e in entries:
            self.entries[e.id] = e
            for form in e.surface_forms:
                key = normalise(form)
                other = self.lookup.get(key)
                if other is not None and other != e.id:
                    raise ValueError(
                        f"skill form {form!r} (key {key!r}) collides with skill id {other}"
                    )
                self.lookup[key] = e.id
                forms.append((form, e))
        # Longest forms first, so "React Native" claims its text before "React" can.
        forms.sort(key=lambda fe: (-len(fe[0]), fe[0]))
        self._patterns = [(_pattern_for(form, e.case_sensitive), e.id) for form, e in forms]

    def resolve(self, text: str) -> int | None:
        """Typed name or alias -> skill id (None if unknown). Used for manual entry and postings."""
        return self.lookup.get(normalise(text))

    def extract(self, text: str) -> set[int]:
        """All dictionary skills mentioned in `text` (e.g. resume text).

        Each match is blanked out after it is found, so a longer skill name is never also
        counted as a shorter one inside it.
        """
        found: set[int] = set()
        masked = text
        for pattern, skill_id in self._patterns:
            spans = [m.span() for m in pattern.finditer(masked)]
            if not spans:
                continue
            found.add(skill_id)
            chars = list(masked)
            for start, end in spans:
                chars[start:end] = " " * (end - start)
            masked = "".join(chars)
        return found
