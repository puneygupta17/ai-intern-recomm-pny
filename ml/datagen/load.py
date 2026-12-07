"""Loads the SYNTHETIC dataset into recsys feature objects.

Only observed columns are read into features. Columns starting with `hidden_` are ground truth for
evaluation (normalisation accuracy, oracle ceiling) and never reach the recommender.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

from recsys.features import InternshipFeatures, StudentFeatures, Vocabulary

from .generate import OUT_DIR
from .reference import Reference, load_reference


def _set(v) -> frozenset[int]:
    if isinstance(v, str) and v:
        return frozenset(int(x) for x in v.split("|"))
    return frozenset()


def _opt_int(v):
    return None if pd.isna(v) else int(v)


@dataclass
class NormalisationReport:
    raw_names: int
    resolved_correctly: int
    resolved_wrongly: int
    unresolved: int
    unresolved_were_typos: int

    @property
    def accuracy(self) -> float:
        return self.resolved_correctly / self.raw_names


@dataclass
class Dataset:
    ref: Reference
    vocab: Vocabulary
    internships: list[InternshipFeatures]
    students: dict[int, StudentFeatures]  # observed profile only; no history yet
    interactions: pd.DataFrame
    titles: dict[int, str]
    normalisation: NormalisationReport
    reference_date: date
    path: Path

    @property
    def internship_index(self) -> dict[int, int]:
        return {i.internship_id: k for k, i in enumerate(self.internships)}

    def hidden_utility(self) -> np.ndarray:
        """Noise-free hidden utility (students × internships, ids in file order). ORACLE USE ONLY."""
        return np.load(self.path / "hidden_utility_true.npy")


def load_dataset(path: Path = OUT_DIR) -> Dataset:
    import json

    ref = load_reference()
    matcher = ref.matcher()
    manifest = json.loads((path / "manifest.json").read_text())
    reference_date = date.fromisoformat(manifest["generator_config"]["reference_date"])

    idf = pd.read_csv(path / "internships.csv")
    sdf = pd.read_csv(path / "students.csv")
    inter = pd.read_csv(path / "interactions.csv", parse_dates=["timestamp"])

    raw_total = correct = wrong = unresolved = unresolved_typo = 0
    internships = []
    for row in idf.itertuples():
        true_ids = _set(row.hidden_true_required_ids) | _set(row.hidden_true_preferred_ids)
        resolved = {}
        for kind in ("required", "preferred"):
            raw = getattr(row, f"raw_{kind}_skills")
            ids = set()
            for name in (raw.split("|") if isinstance(raw, str) and raw else []):
                raw_total += 1
                sid = matcher.resolve(name)
                if sid is None:
                    unresolved += 1
                    unresolved_typo += int(row.hidden_raw_typos > 0)
                elif sid in true_ids:
                    correct += 1
                    ids.add(sid)
                else:
                    wrong += 1
                    ids.add(sid)
            resolved[kind] = frozenset(ids)
        internships.append(InternshipFeatures(
            internship_id=int(row.internship_id), company_id=int(row.company_id), title=row.title,
            description=row.description, category_id=int(row.category_id),
            required_skill_ids=resolved["required"], preferred_skill_ids=resolved["preferred"] - resolved["required"],
            work_mode=row.work_mode, city_id=_opt_int(row.city_id), stipend_monthly=int(row.stipend_monthly),
            duration_months=int(row.duration_months), deadline=date.fromisoformat(row.deadline), is_open=True,
            eligible_degree_ids=_set(row.eligible_degree_ids), eligible_branch_ids=_set(row.eligible_branch_ids),
            eligible_years=_set(row.eligible_years),
            min_cgpa=None if pd.isna(row.min_cgpa) else float(row.min_cgpa),
        ))

    students = {}
    for row in sdf.itertuples():
        students[int(row.student_id)] = StudentFeatures(
            student_id=int(row.student_id), degree_id=int(row.degree_id), branch_id=int(row.branch_id),
            year_of_study=int(row.year_of_study), cgpa=float(row.cgpa),
            skill_ids=_set(row.skill_ids), interest_category_ids=_set(row.interest_category_ids),
            preferred_city_ids=_set(row.preferred_city_ids), work_mode=row.work_mode,
            min_stipend=_opt_int(row.min_stipend), preferred_duration_months=_opt_int(row.preferred_duration_months),
        )

    report = NormalisationReport(raw_total, correct, wrong, unresolved, unresolved_typo)
    return Dataset(ref, ref.vocab, internships, students, inter,
                   {int(r.internship_id): r.title for r in idf.itertuples()}, report, reference_date, path)
