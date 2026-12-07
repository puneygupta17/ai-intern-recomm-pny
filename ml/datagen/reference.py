"""Loads data/reference/*.yaml into id-keyed structures.

Ids are 1-based positions in the YAML lists, matching the order the backend seed script
inserts them into the lookup tables.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import yaml

from recsys.features import Vocabulary
from recsys.skills import SkillEntry, SkillMatcher

REPO_ROOT = Path(__file__).resolve().parents[2]
REFERENCE_DIR = REPO_ROOT / "data" / "reference"


@dataclass(frozen=True)
class Reference:
    skills: dict[int, SkillEntry]
    degrees: dict[int, str]
    branches: dict[int, str]
    categories: dict[int, str]
    category_keys: dict[int, str]  # id -> key such as "web_dev"
    cities: dict[int, tuple[str, str]]  # id -> (name, state)

    @property
    def vocab(self) -> Vocabulary:
        return Vocabulary(
            skills={i: e.name for i, e in self.skills.items()},
            categories=self.categories,
            degrees=self.degrees,
            branches=self.branches,
            cities={i: name for i, (name, _) in self.cities.items()},
        )

    def matcher(self) -> SkillMatcher:
        return SkillMatcher(self.skills.values())

    def category_id(self, key: str) -> int:
        return next(i for i, k in self.category_keys.items() if k == key)

    def skills_in_domain(self, key: str) -> list[int]:
        return [i for i, e in self.skills.items() if key in e.domains]


@lru_cache(maxsize=1)
def load_reference(reference_dir: str | Path = REFERENCE_DIR) -> Reference:
    reference_dir = Path(reference_dir)
    with open(reference_dir / "skills.yaml", encoding="utf-8") as f:
        raw_skills = yaml.safe_load(f)["skills"]
    with open(reference_dir / "reference.yaml", encoding="utf-8") as f:
        ref = yaml.safe_load(f)
    skills = {
        n: SkillEntry(
            id=n,
            name=s["name"],
            aliases=tuple(str(a) for a in s.get("aliases", [])),  # YAML reads "8051" as int
            skill_type=s["type"],
            case_sensitive=bool(s.get("case_sensitive", False)),
            domains=tuple(s.get("domains", [])),
        )
        for n, s in enumerate(raw_skills, start=1)
    }
    return Reference(
        skills=skills,
        degrees={n: d for n, d in enumerate(ref["degrees"], start=1)},
        branches={n: b for n, b in enumerate(ref["branches"], start=1)},
        categories={n: c["name"] for n, c in enumerate(ref["categories"], start=1)},
        category_keys={n: c["key"] for n, c in enumerate(ref["categories"], start=1)},
        cities={n: (c["name"], c["state"]) for n, c in enumerate(ref["cities"], start=1)},
    )
