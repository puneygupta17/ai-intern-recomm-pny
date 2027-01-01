"""Human relevance labelling: build the sheet, and score models once real labels exist.

    python -m evaluation.labelling build                    # writes data/labelling/
    python -m evaluation.labelling score FILLED.csv [...]   # one filled copy of the sheet per rater

The sheet has 30 synthetic student profiles × 20 internships. For each student the pool holds the tuned
hybrid's top 10 and 10 random other eligible internships, shuffled. Raters never see which is which (that
mapping is in labelling_key.csv), and they never see scores. Relevance: 0 = not relevant, 1 = somewhat,
2 = relevant, 3 = highly relevant.

Results from these labels are REAL human judgements of SYNTHETIC profiles; report them separately from the
synthetic interaction metrics. Nothing is reported until real labels exist.
"""

from __future__ import annotations

import csv
import json
import sys
from itertools import combinations
from pathlib import Path

import numpy as np

from datagen.reference import REPO_ROOT

from .metrics import ndcg_at_k, precision_at_k

OUT = REPO_ROOT / "data" / "labelling"
N_STUDENTS, POOL_TOP, POOL_RANDOM, SEED = 30, 10, 10, 7


def _profile(s, ds) -> str:
    v = ds.vocab
    parts = [f"{v.degrees[s.degree_id]} {v.branches[s.branch_id]}, year {s.year_of_study}, CGPA {s.cgpa:.2f}",
             "Skills: " + ", ".join(v.skill_names(s.skill_ids)),
             "Interests: " + ", ".join(sorted(v.categories[c] for c in s.interest_category_ids))]
    prefs = []
    if s.preferred_city_ids:
        prefs.append("cities " + "/".join(sorted(v.cities[c] for c in s.preferred_city_ids)))
    if s.work_mode != "any":
        prefs.append(s.work_mode)
    if s.min_stipend:
        prefs.append(f"stipend >= Rs {s.min_stipend:,}")
    if s.preferred_duration_months:
        prefs.append(f"{s.preferred_duration_months} months")
    parts.append("Preferences: " + (", ".join(prefs) if prefs else "none stated"))
    return " | ".join(parts)


def _internship(i, ds) -> str:
    v = ds.vocab
    where = "Remote" if i.work_mode == "remote" else f"{v.cities.get(i.city_id, '?')} ({i.work_mode})"
    parts = [f"{i.title} — {v.categories[i.category_id]}", where,
             f"Rs {i.stipend_monthly:,}/month, {i.duration_months} months",
             "Required: " + ", ".join(v.skill_names(i.required_skill_ids))]
    if i.preferred_skill_ids:
        parts.append("Preferred: " + ", ".join(v.skill_names(i.preferred_skill_ids)))
    return " | ".join(parts) + " | " + i.description


def make_rows() -> tuple[list[dict], list[dict]]:
    """(sheet rows, key rows) for the current synthetic data and the current tuned weights."""
    from recsys.config import RecommenderConfig

    from .models import HybridRanker
    from .run import Evaluator

    results = json.loads((REPO_ROOT / "ml" / "evaluation" / "results" / "results.json").read_text())
    ev = Evaluator()
    students = ev.students_at(ev.test)
    cf, _ = ev.fit_behaviour_models(ev.test)
    cfg: RecommenderConfig = ev.base_cfg.with_weights(results["tuning"]["best_weights"])
    ranker = HybridRanker(ev.recommender(cfg, cf), "Hybrid (tuned)")
    rng = np.random.default_rng(SEED)
    chosen = sorted(rng.choice(sorted(ev.test.targets), N_STUDENTS, replace=False).tolist())

    sheet, key = [], []
    for n, sid in enumerate(chosen, start=1):
        s = students[sid]
        cands = ev.candidates(s, ev.test)
        top = ranker.rank(s, cands, POOL_TOP)
        rest = [c.internship_id for c in cands if c.internship_id not in top]
        rand = rng.choice(rest, min(POOL_RANDOM, len(rest)), replace=False).tolist()
        pool = [(iid, "hybrid") for iid in top] + [(iid, "random") for iid in rand]
        rng.shuffle(pool)
        by_id = {c.internship_id: c for c in cands}
        for m, (iid, source) in enumerate(pool, start=1):
            pair_id = f"S{n:02d}-{m:02d}"
            sheet.append({"pair_id": pair_id, "student": f"S{n:02d}", "student_profile": _profile(s, ev.ds),
                          "internship": _internship(by_id[iid], ev.ds), "relevance_0_to_3": "", "notes": ""})
            key.append({"pair_id": pair_id, "student_id": sid, "internship_id": iid, "pool_source": source})
    return sheet, key


def _refuse_if_labelled(path: Path) -> None:
    """Human labels cannot be regenerated, so a sheet that holds any is never overwritten."""
    if not path.exists():
        return
    with open(path, encoding="utf-8") as f:
        if any((r.get("relevance_0_to_3") or "").strip() or (r.get("notes") or "").strip() for r in csv.DictReader(f)):
            raise SystemExit(f"{path} already holds labels; move it elsewhere before building a new sheet")


def build() -> None:
    _refuse_if_labelled(OUT / "labelling_sheet.csv")
    sheet, key = make_rows()
    OUT.mkdir(parents=True, exist_ok=True)
    for name, rows in (("labelling_sheet.csv", sheet), ("labelling_key.csv", key)):
        with open(OUT / name, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
    print(f"wrote {len(sheet)} pairs for {N_STUDENTS} students to {OUT}")


def _read_labels(path: Path) -> dict[str, int]:
    with open(path, encoding="utf-8") as f:
        return {r["pair_id"]: int(r["relevance_0_to_3"]) for r in csv.DictReader(f) if r["relevance_0_to_3"].strip()}


def score(paths: list[str]) -> dict:
    """Mean relevance across raters; each model re-ranks each student's 20-item pool; NDCG@10 and P@5."""
    from sklearn.metrics import cohen_kappa_score

    from .models import CollaborativeRanker, HybridRanker, PopularityRanker, RandomRanker, TfidfRanker, single
    from .run import Evaluator

    raters = [_read_labels(Path(p)) for p in paths]
    with open(OUT / "labelling_key.csv", encoding="utf-8") as f:
        key = list(csv.DictReader(f))
    labels = {}
    for row in key:
        vals = [r[row["pair_id"]] for r in raters if row["pair_id"] in r]
        if vals:
            labels[(int(row["student_id"]), int(row["internship_id"]))] = float(np.mean(vals))

    agreement = {}
    for (a, ra), (b, rb) in combinations(enumerate(raters), 2):
        common = sorted(set(ra) & set(rb))
        if common:
            agreement[f"rater{a + 1}_vs_rater{b + 1}"] = {
                "pairs": len(common),
                "quadratic_weighted_kappa": float(cohen_kappa_score([ra[p] for p in common], [rb[p] for p in common],
                                                                    weights="quadratic"))}

    results = json.loads((REPO_ROOT / "ml" / "evaluation" / "results" / "results.json").read_text())
    ev = Evaluator()
    students = ev.students_at(ev.test)
    cf, pop = ev.fit_behaviour_models(ev.test)
    rec = ev.recommender(ev.base_cfg.with_weights(results["tuning"]["best_weights"]), cf)
    models = [RandomRanker(), PopularityRanker(pop), TfidfRanker(ev.ds.internships, ev.ds.vocab),
              HybridRanker(rec, "Embedding content", weights=single("semantic"), diversify=False),
              CollaborativeRanker(cf, pop), HybridRanker(rec, "Hybrid (tuned)")]
    idx = {i.internship_id: i for i in ev.ds.internships}
    pools: dict[int, list[int]] = {}
    for (sid, iid) in labels:
        pools.setdefault(sid, []).append(iid)
    out = {"raters": len(raters), "labelled_pairs": len(labels), "students": len(pools), "agreement": agreement, "models": {}}
    for m in models:
        nd, p5 = [], []
        for sid, iids in sorted(pools.items()):
            pool = sorted((idx[i] for i in iids), key=lambda i: i.internship_id)
            ranked = m.rank(students[sid], pool, len(pool))
            graded = {i: round(labels[(sid, i)]) for i in iids}
            nd.append(ndcg_at_k(ranked, graded, 10))
            p5.append(precision_at_k(ranked, {i: int(g >= 2) for i, g in graded.items()}, 5))
        out["models"][m.name] = {"ndcg10": float(np.mean(nd)), "p5_relevant_ge2": float(np.mean(p5))}
    (REPO_ROOT / "ml" / "evaluation" / "results" / "human_labels.json").write_text(json.dumps(out, indent=2))
    return out


if __name__ == "__main__":
    if sys.argv[1:2] == ["build"]:
        build()
    elif sys.argv[1:2] == ["score"] and len(sys.argv) > 2:
        print(json.dumps(score(sys.argv[2:]), indent=2))
    else:
        print(__doc__)
