"""Shared fixtures. Most tests use a tiny deterministic embedder so they run fast without the model."""

from __future__ import annotations

import hashlib
import re
from datetime import date

import numpy as np
import pytest

from recsys.config import RecommenderConfig
from recsys.features import InternshipFeatures, StudentFeatures, Vocabulary

TODAY = date(2027, 1, 15)


class FakeEmbedder:
    """Bag-of-words hashed into 64 dimensions, unit-normalised. Deterministic and instant."""

    name = "fake"

    def encode(self, texts):
        out = np.zeros((len(texts), 64), dtype=np.float32)
        for r, t in enumerate(texts):
            for tok in re.findall(r"[a-z+#]+", t.lower()):
                out[r, int(hashlib.md5(tok.encode()).hexdigest(), 16) % 64] += 1.0
            norm = np.linalg.norm(out[r])
            if norm:
                out[r] /= norm
        return out


@pytest.fixture
def vocab():
    return Vocabulary(
        skills={1: "Python", 2: "SQL", 3: "Pandas", 4: "Docker", 5: "React", 6: "Figma"},
        categories={1: "Data Analytics", 2: "Web Development", 3: "UI/UX Design"},
        degrees={1: "B.Tech", 2: "BCA"},
        branches={1: "Computer Science", 2: "Mechanical Engineering"},
        cities={1: "Pune", 2: "Mumbai", 3: "Bengaluru"},
    )


@pytest.fixture
def config():
    return RecommenderConfig(weights={"semantic": 0.35, "skill": 0.35, "preference": 0.15, "collaborative": 0.15})


def make_student(**kw) -> StudentFeatures:
    base = dict(
        student_id=1, degree_id=1, branch_id=1, year_of_study=3, cgpa=8.0,
        skill_ids=frozenset({1, 2, 4}), interest_category_ids=frozenset({1}),
        preferred_city_ids=frozenset(), work_mode="any", min_stipend=None, preferred_duration_months=None,
    )
    base.update(kw)
    return StudentFeatures(**base)


def make_internship(iid: int = 100, **kw) -> InternshipFeatures:
    base = dict(
        internship_id=iid, company_id=10, title=f"Intern {iid}", description="Work with data and dashboards.",
        category_id=1, required_skill_ids=frozenset({1, 2, 3}), preferred_skill_ids=frozenset({4}),
        work_mode="onsite", city_id=1, stipend_monthly=15000, duration_months=3, deadline=date(2027, 2, 1),
    )
    base.update(kw)
    return InternshipFeatures(**base)
