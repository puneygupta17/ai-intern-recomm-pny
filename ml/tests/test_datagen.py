"""NFR-24 (seeded, reproducible data) and consistency of the generator with recsys rules."""

import hashlib
from dataclasses import replace

import numpy as np
import pytest

from datagen.generate import Generator, GeneratorConfig
from datagen.load import load_dataset
from recsys.eligibility import is_eligible

SMALL = replace(GeneratorConfig(), n_students=40, n_internships=80, n_companies=8)


def _hashes(path):
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(path.glob("*.csv"))}


@pytest.fixture(scope="module")
def small(tmp_path_factory):
    d = tmp_path_factory.mktemp("syn")
    Generator(SMALL).run(d)
    return d


def test_same_seed_same_files(small, tmp_path):
    Generator(SMALL).run(tmp_path)
    assert _hashes(small) == _hashes(tmp_path)


def test_different_seed_different_files(small, tmp_path):
    Generator(replace(SMALL, seed=7)).run(tmp_path)
    assert _hashes(small) != _hashes(tmp_path)


def test_generator_eligibility_matches_recsys(small):
    ds = load_dataset(small)
    import pandas as pd

    gen_e = Generator.eligibility(pd.read_csv(small / "students.csv"), pd.read_csv(small / "internships.csv"))
    sids = sorted(ds.students)
    for r, sid in enumerate(sids):
        for c, i in enumerate(ds.internships):
            assert gen_e[r, c] == is_eligible(ds.students[sid], i, ds.reference_date)


def test_interactions_only_with_eligible_internships(small):
    ds = load_dataset(small)
    idx = {i.internship_id: i for i in ds.internships}
    for row in ds.interactions.itertuples():
        assert is_eligible(ds.students[row.student_id], idx[row.internship_id], ds.reference_date)


def test_noisy_skill_names_normalise(small):
    rep = load_dataset(small).normalisation
    assert rep.resolved_wrongly == 0
    assert rep.unresolved <= rep.raw_names * 0.1  # only injected typos should fail
    assert np.isclose(rep.accuracy + rep.unresolved / rep.raw_names, 1.0)
