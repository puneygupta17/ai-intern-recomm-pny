"""Skill normalisation, alias resolution and resume skill extraction (design §7.7, FR-E-09)."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Iterable

_SEPARATORS = re.compile(r"[\s_\-]+")
_VERSION_DOT = re.compile(r"(?<=\d)\.(?=\d)")

# Short skill names that are also English words or initials ("Swift", "Go", "Section C") count only when
# the text around them shows they are used as a skill: list punctuation, a line edge or a cue word on
# BOTH sides, or another skill right next to them.
_LEFT_CONTEXT = re.compile(
    r"(?:\A|\n|[,;:|/(\[•●▪◦*·]|(?<![^ \t\n])[-–—]|\b(?:in|using|with|and|or|skills|languages)\b|[&+](?= ))[ \t]*\Z",
    re.IGNORECASE)
_RIGHT_CONTEXT = re.compile(
    r"[ \t]*(?:\Z|\n|[,;:|/()\]•●▪◦*·.!?]|[-–—](?![^ \t\n])|[&+](?= )|(?:and|or|for|with|is|are|programming|language|"
    r"developer|experience|scripts?|services|streaming)\b)",
    re.IGNORECASE)
# "Section C", "Grade: C", "Vitamin C" are labels, not the language, whatever punctuation is around them.
_LABEL_BEFORE = re.compile(r"\b(?:section|grade|vitamin|block|class|wing|category|type|hepatitis|plan)[\s:\-]*\Z", re.IGNORECASE)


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


def _used_as_skill(text: str, start: int, end: int, skill_spans: list[tuple[int, int]]) -> bool:
    """Whether an ambiguous word at text[start:end] is written the way a skill is (see above)."""
    before, after = text[max(0, start - 40):start], text[end:end + 20]
    if _LABEL_BEFORE.search(before):
        return False
    for s, e in skill_spans:  # "Python R SQL", "Dart, Vue": a neighbouring skill on the same line is enough
        gap = text[e:start] if e <= start else text[end:s]
        if gap and gap.strip(" \t").lower() in ("", ",", "/", "|", "&", "and"):
            return True
    return bool(_LEFT_CONTEXT.search(before) and _RIGHT_CONTEXT.match(after))


def _pattern_for(form: str, case_sensitive: bool) -> re.Pattern:
    """Regex for one surface form: flexible separators between word parts, strict boundaries."""
    parts = [p for p in re.split(r"[\s._\-]+", form.strip()) if p]
    # Between word parts: one separator, or any spaces and line breaks (PDF text wraps mid-skill).
    body = r"(?:-\s*|[._]|\s*)".join(re.escape(p) for p in parts)
    if case_sensitive:
        # Short or English-like names ("C", "R", "Go", "Excel"): case must match exactly, and the
        # token must not touch letters, digits, + # or -, nor a dot that continues a word
        # ("Go-getter", "R.Sharma" don't match; "...and Excel." at a sentence end does).
        if len(parts) == 1:  # skill lists are often typed in capitals: "SWIFT", "EXCEL"
            body = f"(?:{body}|{re.escape(parts[0].upper())})"
        # "&" without a space is an abbreviation such as "R&D", not the language R.
        return re.compile(rf"(?<![A-Za-z0-9+#.\-&]){body}(?![A-Za-z0-9+#\-&]|\.[A-Za-z0-9])")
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
        # (pattern, skill id, needs context): only one-word forms of case-sensitive skills are ambiguous.
        self._patterns = [(_pattern_for(form, e.case_sensitive), e.id, e.case_sensitive and " " not in form)
                          for form, e in forms]

    def resolve(self, text: str) -> int | None:
        """Typed name or alias -> skill id (None if unknown). Used for manual entry and postings."""
        return self.lookup.get(normalise(text))

    def extract(self, text: str) -> set[int]:
        """All dictionary skills mentioned in `text` (e.g. resume text).

        Each match is blanked out after it is found, so a longer skill name is never also
        counted as a shorter one inside it.
        """
        found: set[int] = set()
        skill_spans: list[tuple[int, int]] = []
        unsure: list[tuple[int, int, int]] = []  # (start, end, skill id) of ambiguous words
        masked = text
        for pattern, skill_id, ambiguous in self._patterns:
            spans = [m.span() for m in pattern.finditer(masked)]
            if not spans:
                continue
            if ambiguous:
                unsure.extend((start, end, skill_id) for start, end in spans)
            else:
                found.add(skill_id)
                skill_spans.extend(spans)
            chars = list(masked)
            for start, end in spans:
                chars[start:end] = " " * (end - start)
            masked = "".join(chars)
        # Judged last, so that every unambiguous skill is known. Accepted words then support their neighbours.
        pending = sorted(unsure)
        while True:
            accepted = [u for u in pending if _used_as_skill(text, u[0], u[1], skill_spans)]
            if not accepted:
                return found
            for start, end, skill_id in accepted:
                found.add(skill_id)
                skill_spans.append((start, end))
            pending = [u for u in pending if u not in accepted]
