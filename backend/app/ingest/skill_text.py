"""Removes the parts of a job description that are not about the role, before skills are extracted.

Company introductions, benefits and legal notices mention words that are also skills ("networking events",
"our leadership team", "R&D"), which would become false requirements.
"""

from __future__ import annotations

import re

MAX_HEADING_CHARS = 90

# A heading that starts a part about the role (checked first) or a part to leave out.
_ROLE_HEADING = re.compile(
    r"^((minimum|preferred|required|desired|basic|additional) )?(requirements|qualifications|responsibilities)\b|"
    r"^about (the|this) (role|team|job|position|internship|opportunity)|^(the )?role( overview)?:?$|"
    r"^what (you|we.re looking|we are looking|we look)|^(you|we) (have|will|prefer)\b.{0,12}:$|^who you are|"
    r"^(required )?skills\b.{0,30}:$|^experience:$|^in this role|^bonus points|^you.ll (do|bring|need)|"
    r"^(these|you.ll bring these) qualifications|^expectations\b|^key (responsibilities|skills|requirements)\b|"
    r"^skills (needed|required)\b|^(job|role) (description|overview|responsibilities)\b", re.IGNORECASE)
_OTHER_HEADING = re.compile(
    r"^about\b|^who we are|^what we (do|offer)|^what makes us|^(our |general |onsite |exclusive )?(benefits|perks)\b|"
    r"^compensation|^(base )?(hourly|salary|pay)\b|^pay (disclosure|transparency)|^equal (opportunity|employment)|"
    r"equal opportunity (employer|at)|^our commitment|^(diversity|inclusion)\b|^privacy|^important information|"
    r"^relocation|^health (&|and) wellness|^what happens after|^for candidates|^why (join|work with) us|"
    r"sms terms", re.IGNORECASE)
# Single sentences to drop wherever they are.
_DROP_LINE = re.compile(r"equal (opportunity|employment)|reasonable accommodations?|networking (events?|experiences?|"
                        r"opportunit)", re.IGNORECASE)
_PHRASES = [
    re.compile(r"\bR\s*&(amp;)?\s*D\b"),
    re.compile(r"\bGo (home|above|beyond|ahead|to)\b"),
    re.compile(r"\b(senior|executive|company|our|thought) leadership\b|\bleadership (team|principle)s?\b",
               re.IGNORECASE),
    # Other teams the intern works with, not skills of the role.
    re.compile(r"\b(business development|product management|customer (support|service)|field sales) "
               r"(teams?|leaders?|professionals?)\b", re.IGNORECASE),
]


def role_text(description: str) -> str:
    """The description without company, benefits and legal sections and without misleading phrases."""
    kept, skipping = [], False
    for line in description.splitlines():
        bare = line.strip()
        if 0 < len(bare) <= MAX_HEADING_CHARS and not bare.endswith((".", ",", ";")):
            if _ROLE_HEADING.search(bare):
                skipping = False
            elif _OTHER_HEADING.search(bare):
                skipping = True
        if not skipping and not _DROP_LINE.search(bare):
            kept.append(line)
    text = "\n".join(kept)
    for phrase in _PHRASES:
        text = phrase.sub(" ", text)
    return text
