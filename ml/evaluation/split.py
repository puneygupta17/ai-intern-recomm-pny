"""Global temporal train / validation / test split (no leakage).

    |------------------- train -------------------|--- val ---|------ test ------|
    start                                          T1          T2                 reference_date

* A (student, internship) PAIR belongs to the period in which the student FIRST interacted with it.
* Training data = only events with timestamp < T1. The collaborative and popularity models never
  see anything from the validation or test periods, for any student.
* Validation: history = events < T1; targets = pairs first seen in [T1, T2).
* Test:       history = events < T2; targets = pairs first seen in [T2, end).
  The final test models are refitted on events < T2 (train + validation), which is still strictly
  before every test pair.
* Candidates exclude internships the student already interacted with before the cut-off: an
  already-seen internship is not a new recommendation.
* Relevance grade: apply = 2, save = 1. Views alone and dismissals are not relevant.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

import pandas as pd

GRADE = {"save": 1, "apply": 2}


@dataclass(frozen=True)
class Period:
    name: str
    history: pd.DataFrame  # events strictly before the cut-off
    targets: dict[int, dict[int, int]]  # student_id -> {internship_id: grade}, only students with >= 1 relevant
    seen: dict[int, set[int]]  # student_id -> internships interacted with before the cut-off
    cutoff: datetime


def make_split(interactions: pd.DataFrame, reference_date, val_days: int = 6, test_days: int = 12):
    end = datetime.combine(reference_date, datetime.min.time())
    t2 = end - timedelta(days=test_days)
    t1 = t2 - timedelta(days=val_days)
    first = interactions.groupby(["student_id", "internship_id"])["timestamp"].min().rename("first_ts").reset_index()
    ev = interactions.merge(first, on=["student_id", "internship_id"])

    def period(name, cutoff, lo, hi) -> Period:
        history = ev[ev["timestamp"] < cutoff][["student_id", "internship_id", "type", "timestamp"]]
        seen = history.groupby("student_id")["internship_id"].apply(set).to_dict()
        window = ev[(ev["first_ts"] >= lo) & (ev["first_ts"] < hi) & ev["type"].isin(GRADE)]
        targets: dict[int, dict[int, int]] = {}
        for row in window.itertuples():
            g = GRADE[row.type]
            d = targets.setdefault(int(row.student_id), {})
            d[int(row.internship_id)] = max(d.get(int(row.internship_id), 0), g)
        return Period(name, history, targets, seen, cutoff)

    return period("validation", t1, t1, t2), period("test", t2, t2, end), (t1, t2)


def history_weights(events: pd.DataFrame, weights: dict[str, float]) -> dict[int, dict[int, float]]:
    """student_id -> {internship_id: strongest interaction weight} (view/save/apply; dismiss excluded)."""
    out: dict[int, dict[int, float]] = {}
    for row in events[events["type"].isin(weights)].itertuples():
        d = out.setdefault(int(row.student_id), {})
        d[int(row.internship_id)] = max(d.get(int(row.internship_id), 0.0), weights[row.type])
    return out


def ids_by_type(events: pd.DataFrame, kind: str) -> dict[int, frozenset[int]]:
    sub = events[events["type"] == kind]
    return {int(s): frozenset(int(i) for i in g) for s, g in sub.groupby("student_id")["internship_id"]}
