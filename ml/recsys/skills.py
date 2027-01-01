"""Skill normalisation, alias resolution and resume skill extraction (design §7.7, FR-E-09)."""

from __future__ import annotations

import re
from bisect import bisect_left, insort
from collections import deque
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
_LABEL_BEFORE = re.compile(
    r"\b(?:section|grade|marks|signed|vitamin|block|class|wing|category|type|hepatitis|plan)[\s:\-]*"
    r"(?:(?:[IVX]+|\d+)[ \t]*)?[(]?\Z", re.IGNORECASE)
_ADDRESS_BEFORE = re.compile(r"\b(?:flat|house|plot|door|room)[ \t]*(?:no\.?)?[ \t]*[\w\-/]*[ \t,]+\Z", re.IGNORECASE)
_HOBBIES_BEFORE = re.compile(r"\bhobbies\b[ \t]*:?[ \t]*(?:\n[ \t]*)?[^\n]*\Z", re.IGNORECASE)
# A single letter next to other single letters is an option or grade list ("A, B, C", "Plan B and C").
_LETTERS_BEFORE = re.compile(r"(?<![\w+#])[ABD-QS-Z][ \t]*(?:[,/&]|\band\b|\bor\b)[ \t]*\Z")
_INITIAL_BEFORE = re.compile(r"(?:\A|\n)[ \t]*\Z")
_NAME_AFTER = re.compile(r"\.[ \t]*[A-Z][a-z]")
# "react" as a verb and "ml" as millilitres. Only these ordinary readings are rejected.
_VERB_BEFORE = re.compile(r"\b(?:i|we|they|you|to|can|will|would|should|must)[ \t]+\Z", re.IGNORECASE)
_VERB_AFTER = re.compile(r"[ \t]+(?:to|quickly|well|fast|promptly|calmly|swiftly|positively)\b", re.IGNORECASE)
_NUMBER_BEFORE = re.compile(r"\d[ \t]*\Z")
_LIQUID_AFTER = re.compile(r"[ \t]+of[ \t]+(?:water|solution|blood|sample|liquid|milk|juice)\b", re.IGNORECASE)


def _ordinary_word(text: str, start: int, end: int) -> bool:
    """Whether a match that looks like a skill is plainly an ordinary word or a unit."""
    word = text[start:end]
    before, after = text[max(0, start - 20):start], text[end:end + 20]
    if word == "react":  # a capital R is taken to be the library
        return bool(_VERB_BEFORE.search(before) or _VERB_AFTER.match(after))
    if word.lower() == "ml":
        return word == "mL" or bool(_NUMBER_BEFORE.search(before) or _LIQUID_AFTER.match(after))
    return False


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
    """Whether an ambiguous word at text[start:end] is written the way a skill is (see above).

    `skill_spans` is sorted and its spans do not overlap, so only the two nearest can be neighbours.
    """
    before, after = text[max(0, start - 40):start], text[end:end + 20]
    if _LABEL_BEFORE.search(before) or _HOBBIES_BEFORE.search(text[max(0, start - 80):start]):
        return False
    single = end - start == 1
    if single and (_LETTERS_BEFORE.search(before) or _ADDRESS_BEFORE.search(before)):
        return False
    at = bisect_left(skill_spans, (start, end))
    for s, e in skill_spans[max(0, at - 1):at + 1]:  # "Python R SQL", "Dart, Vue": a neighbouring skill is enough
        gap = text[e:start] if e <= start else text[end:s]
        if gap and gap.strip(" \t").lower() in ("", ",", "/", "|", "&", "and"):
            return True
    if single and _INITIAL_BEFORE.search(before) and _NAME_AFTER.match(after):  # "R. Sharma"
        return False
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
            spans = [(start, end) for start, end in spans if not _ordinary_word(text, start, end)]
            if not spans:
                continue
            if ambiguous:
                unsure.extend((start, end, skill_id) for start, end in spans)
            else:
                found.add(skill_id)
                skill_spans.extend(spans)
            pieces, done = [], 0
            for start, end in spans:
                pieces.append(masked[done:start])
                pieces.append(" " * (end - start))
                done = end
            pieces.append(masked[done:])
            masked = "".join(pieces)
        # Judged last, so that every unambiguous skill is known. An accepted word then supports the words beside
        # it, so only those two are looked at again: the work grows with the number of words, not its square.
        skill_spans.sort()
        unsure.sort()
        queue = deque(range(len(unsure)))
        accepted: set[int] = set()
        while queue:
            i = queue.popleft()
            if i in accepted:
                continue
            start, end, skill_id = unsure[i]
            if _used_as_skill(text, start, end, skill_spans):
                accepted.add(i)
                found.add(skill_id)
                insort(skill_spans, (start, end))
                queue.extend(j for j in (i - 1, i + 1) if 0 <= j < len(unsure) and j not in accepted)
        return found
