"""Hard eligibility rules (FR-E-01, design §7.3).

The same function decides what recommendations hide and what search labels "Not eligible"
(OI-1), so the two can never disagree.
"""

from __future__ import annotations

from datetime import date
from enum import StrEnum
from typing import Iterable

from .features import InternshipFeatures, StudentFeatures


class Rule(StrEnum):
    CLOSED = "CLOSED"
    DEADLINE = "DEADLINE"
    DEGREE = "DEGREE"
    BRANCH = "BRANCH"
    YEAR = "YEAR"
    CGPA = "CGPA"
    APPLIED = "APPLIED"
    DISMISSED = "DISMISSED"


def eligibility_failures(s: StudentFeatures, i: InternshipFeatures, today: date) -> list[Rule]:
    """Every rule the student fails for this internship; an empty list means eligible.

    If the internship restricts a criterion and the student has not filled that field,
    the student fails it (design decision D16): the hard filter must never let through an
    internship the student might not qualify for.
    """
    failures: list[Rule] = []
    if not i.is_open:
        failures.append(Rule.CLOSED)
    if i.deadline < today:
        failures.append(Rule.DEADLINE)
    if i.eligible_degree_ids and s.degree_id not in i.eligible_degree_ids:
        failures.append(Rule.DEGREE)
    if i.eligible_branch_ids and s.branch_id not in i.eligible_branch_ids:
        failures.append(Rule.BRANCH)
    if i.eligible_years and s.year_of_study not in i.eligible_years:
        failures.append(Rule.YEAR)
    if i.min_cgpa is not None and (s.cgpa is None or s.cgpa < i.min_cgpa):
        failures.append(Rule.CGPA)
    if i.internship_id in s.applied_ids:
        failures.append(Rule.APPLIED)
    if i.internship_id in s.dismissed_ids:
        failures.append(Rule.DISMISSED)
    return failures


def is_eligible(s: StudentFeatures, i: InternshipFeatures, today: date) -> bool:
    return not eligibility_failures(s, i, today)


def filter_eligible(
    s: StudentFeatures, internships: Iterable[InternshipFeatures], today: date
) -> list[InternshipFeatures]:
    return [i for i in internships if is_eligible(s, i, today)]
