"""Offline evaluation on the SYNTHETIC dataset.

    python -m datagen.generate      # once
    python -m evaluation.run        # writes ml/evaluation/results/

Steps: split → tune hybrid weights on VALIDATION (grid, NDCG@10) → evaluate all models once on TEST →
ablation, cold/warm segments, bootstrap confidence intervals, latency. Everything is seeded.
"""

from __future__ import annotations

import json
import statistics
import time
from dataclasses import replace
from datetime import datetime

import numpy as np

from datagen.load import load_dataset
from datagen.reference import REPO_ROOT
from recsys.collaborative import ItemItemModel, PopularityModel
from recsys.config import COMPONENTS, RecommenderConfig
from recsys.eligibility import filter_eligible
from recsys.embedders import CachedEmbedder, MiniLMEmbedder
from recsys.hybrid import HybridRecommender

from .metrics import average_precision_at_k, catalogue_coverage, ndcg_at_k, precision_at_k, recall_at_k
from .models import (
    CollaborativeRanker, HybridRanker, OracleRanker, PopularityRanker, RandomRanker, TfidfRanker, single, weight_grid,
)
from .split import Period, history_weights, ids_by_type, make_split

RESULTS = REPO_ROOT / "ml" / "evaluation" / "results"
CACHE = REPO_ROOT / "ml" / "cache"
K = 10
BOOTSTRAP = 1000
SEED = 42
# Starting weights from the project brief; fixed here so adopting tuned weights in weights.yaml
# never changes what "start weights" means in this evaluation.
START_WEIGHTS = {"semantic": 0.35, "skill": 0.35, "preference": 0.15, "collaborative": 0.15}


class Evaluator:
    def __init__(self):
        self.ds = load_dataset()
        self.production_cfg = RecommenderConfig.from_yaml(REPO_ROOT / "ml" / "config" / "weights.yaml")
        self.base_cfg = self.production_cfg.with_weights(START_WEIGHTS)
        self.raw_embedder = MiniLMEmbedder(self.base_cfg.embedding_model)
        self.embedder = CachedEmbedder(self.raw_embedder, CACHE / "embeddings_minilm.npz")
        self.val, self.test, self.cutoffs = make_split(self.ds.interactions, self.ds.reference_date)
        self.item_ids = [i.internship_id for i in self.ds.internships]

    # ------------------------------------------------------------------ helpers
    def students_at(self, period: Period) -> dict:
        hist = history_weights(period.history, self.base_cfg.interaction_weights)
        applied = ids_by_type(period.history, "apply")
        dismissed = ids_by_type(period.history, "dismiss")
        return {
            sid: replace(s, history=hist.get(sid, {}), applied_ids=applied.get(sid, frozenset()),
                         dismissed_ids=dismissed.get(sid, frozenset()))
            for sid, s in self.ds.students.items()
        }

    def candidates(self, s, period: Period):
        seen = period.seen.get(s.student_id, set())
        return [i for i in filter_eligible(s, self.ds.internships, self.ds.reference_date) if i.internship_id not in seen]

    def fit_behaviour_models(self, period: Period):
        w = self.base_cfg.interaction_weights
        events = [(int(r.student_id), int(r.internship_id), w[r.type])
                  for r in period.history.itertuples() if r.type in w]
        cf = ItemItemModel(self.base_cfg.cf_neighbours, self.base_cfg.cf_min_shared_students).fit(events, self.item_ids)
        pop = PopularityModel().fit(events)
        return cf, pop

    def recommender(self, cfg, cf):
        return HybridRecommender(cfg, self.embedder, self.ds.vocab, collaborative=cf, titles=self.ds.titles)

    def evaluate(self, rankers, period: Period, students: dict) -> dict:
        out = {}
        sids = sorted(period.targets)
        for r in rankers:
            per, lists = {"p5": [], "r5": [], "ndcg10": [], "ap10": []}, []
            for sid in sids:
                s = students[sid]
                cands = self.candidates(s, period)
                ranked = r.rank(s, cands, K)
                rel = period.targets[sid]
                per["p5"].append(precision_at_k(ranked, rel, 5))
                per["r5"].append(recall_at_k(ranked, rel, 5))
                per["ndcg10"].append(ndcg_at_k(ranked, rel, K))
                per["ap10"].append(average_precision_at_k(ranked, rel, K))
                lists.append(ranked)
            out[r.name] = {
                "per_student": per, "student_ids": sids,
                "mean": {m: float(np.mean(v)) for m, v in per.items()},
                "coverage": catalogue_coverage(lists, len(self.ds.internships)),
            }
        return out

    # ------------------------------------------------------------------ steps
    def tune(self) -> tuple[dict, list]:
        students = self.students_at(self.val)
        cf, _ = self.fit_behaviour_models(self.val)
        ranker = HybridRanker(self.recommender(self.base_cfg, cf), "Hybrid")
        sids = sorted(self.val.targets)
        comps = {sid: ranker.components(students[sid], self.candidates(students[sid], self.val)) for sid in sids}
        rows = []
        for w in weight_grid(0.1):
            nd = []
            for sid in sids:
                top, _, _ = ranker.rec.rank(students[sid], comps[sid], K, weights=w)
                ranked = [comps[sid].candidates[n].internship_id for n in top]
                nd.append(ndcg_at_k(ranked, self.val.targets[sid], K))
            rows.append({"weights": w, "val_ndcg10": float(np.mean(nd))})
        rows.sort(key=lambda r: -r["val_ndcg10"])  # stable sort: grid order breaks ties
        return rows[0]["weights"], rows

    def run(self) -> dict:
        t_start = time.time()
        best_w, grid = self.tune()
        # starting weights (0.35/0.35/0.15/0.15) are not on the 0.1 grid: score them separately on validation
        val_students = self.students_at(self.val)
        cf_val, _ = self.fit_behaviour_models(self.val)
        start_val = self.evaluate([HybridRanker(self.recommender(self.base_cfg, cf_val), "start")], self.val, val_students)
        tuned_val = self.evaluate([HybridRanker(self.recommender(self.base_cfg.with_weights(best_w), cf_val), "tuned")],
                                  self.val, val_students)

        # ---------------- test: refit behaviour models on everything before T2
        students = self.students_at(self.test)
        cf, pop = self.fit_behaviour_models(self.test)
        tuned_cfg = self.base_cfg.with_weights(best_w)
        rec = self.recommender(tuned_cfg, cf)
        rec_start = self.recommender(self.base_cfg, cf)
        hybrid = HybridRanker(rec, "Hybrid (tuned)")
        ds = self.ds
        oracle = OracleRanker(ds.hidden_utility(), sorted(ds.students), self.item_ids)

        models = [
            RandomRanker(SEED), PopularityRanker(pop), TfidfRanker(ds.internships, ds.vocab),
            HybridRanker(rec, "Embedding content", weights=single("semantic"), diversify=False),
            CollaborativeRanker(cf, pop),
            HybridRanker(rec_start, "Hybrid (start weights)"),
            hybrid,
            HybridRanker(self.recommender(self.production_cfg, cf), "Hybrid (production)"),
        ]
        main = self.evaluate(models + [oracle], self.test, students)

        ablation_rankers = [HybridRanker(rec, "Hybrid (tuned)", weights=best_w)]
        for c in COMPONENTS:
            if best_w[c] > 0:
                w = {k: (0.0 if k == c else v) for k, v in best_w.items()}
                ablation_rankers.append(HybridRanker(rec, f"− {c}", weights=w))
        ablation_rankers.append(HybridRanker(rec, "− diversification", weights=best_w, diversify=False))
        for r in ablation_rankers:
            r.cache = hybrid.cache  # same components; only weights / diversification differ
        ablation = self.evaluate(ablation_rankers, self.test, students)

        # ---------------- segments: cold-start vs warm students at test time
        cold_ids = {sid for sid in self.test.targets if rec.is_cold_start(students[sid])}
        segments = {}
        for name, res in main.items():
            idx = {sid: n for n, sid in enumerate(res["student_ids"])}
            nd = res["per_student"]["ndcg10"]
            segments[name] = {
                "cold": float(np.mean([nd[idx[s]] for s in cold_ids])) if cold_ids else None,
                "warm": float(np.mean([nd[idx[s]] for s in idx if s not in cold_ids])),
            }

        # ---------------- bootstrap CIs over students (NDCG@10), and paired differences vs tuned hybrid
        rng = np.random.default_rng(SEED)
        n = len(main["Hybrid (tuned)"]["student_ids"])
        draws = rng.integers(0, n, (BOOTSTRAP, n))
        base = np.array(main["Hybrid (tuned)"]["per_student"]["ndcg10"])
        ci = {}
        for name, res in main.items():
            v = np.array(res["per_student"]["ndcg10"])
            means = v[draws].mean(axis=1)
            diff = (base[draws] - v[draws]).mean(axis=1)
            ci[name] = {"ndcg10_ci": [float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))],
                        "diff_vs_tuned_ci": [float(np.percentile(diff, 2.5)), float(np.percentile(diff, 97.5))]}

        # ---------------- production path check: recommend() == evaluated ranking
        mismatches = 0
        for sid in sorted(self.test.targets):
            s = students[sid]
            cands = self.candidates(s, self.test)
            got = [i.internship_id for i in rec.recommend(s, cands, ds.reference_date, n=K, explain=True).items]
            mismatches += got != hybrid.rank(s, cands, K)

        # ---------------- per-model latency: FRESH instances (no component cache), real profile embedding,
        # internship vectors pre-computed in memory as in production; time = rank() over the candidates
        model_latency = {}
        fresh_rec = HybridRecommender(tuned_cfg, self.raw_embedder, ds.vocab, collaborative=cf, titles=ds.titles)
        fresh_rec.vectors.ensure(ds.internships)
        fresh_start = HybridRecommender(self.base_cfg, self.raw_embedder, ds.vocab, collaborative=cf, titles=ds.titles)
        fresh_start.vectors = fresh_rec.vectors
        fresh = [RandomRanker(SEED), PopularityRanker(pop), TfidfRanker(ds.internships, ds.vocab),
                 HybridRanker(fresh_rec, "Embedding content", weights=single("semantic"), diversify=False),
                 CollaborativeRanker(cf, pop), HybridRanker(fresh_start, "Hybrid (start weights)"),
                 HybridRanker(fresh_rec, "Hybrid (tuned)"),
                 HybridRanker(fresh_rec, "Hybrid (production)", weights=self.production_cfg.weights)]
        sample = sorted(self.test.targets)[:100]
        cand_cache = {sid: self.candidates(students[sid], self.test) for sid in sample}
        for r in fresh:
            lat = []
            for sid in sample:
                t0 = time.perf_counter()
                r.rank(students[sid], cand_cache[sid], K)
                lat.append((time.perf_counter() - t0) * 1000)
            lat.sort()
            model_latency[r.name] = {"p50": statistics.median(lat), "p95": lat[int(0.95 * (len(lat) - 1))]}

        # ---------------- end-to-end latency of recommend() over the FULL catalogue (no embedding cache
        # for the profile; internship vectors pre-computed in memory, as in the backend)
        rec_live = HybridRecommender(tuned_cfg, self.raw_embedder, ds.vocab, collaborative=cf, titles=ds.titles)
        rec_live.vectors.ensure(ds.internships)
        lat = []
        for sid in sorted(self.test.targets)[:200]:
            t0 = time.perf_counter()
            rec_live.recommend(students[sid], ds.internships, ds.reference_date, n=K)
            lat.append((time.perf_counter() - t0) * 1000)
        lat.sort()

        results = {
            "synthetic_data": True,
            "generated_at": datetime.now().isoformat(timespec="seconds"),
            "dataset": {
                "students": len(ds.students), "internships": len(ds.internships),
                "interactions": len(ds.interactions), "reference_date": ds.reference_date.isoformat(),
                "t1_validation_start": self.cutoffs[0].isoformat(), "t2_test_start": self.cutoffs[1].isoformat(),
                "val_students": len(self.val.targets), "test_students": len(self.test.targets),
                "test_cold_start_students": len(cold_ids),
                "val_relevant_pairs": sum(len(v) for v in self.val.targets.values()),
                "test_relevant_pairs": sum(len(v) for v in self.test.targets.values()),
                "normalisation": vars(ds.normalisation) | {"accuracy": ds.normalisation.accuracy},
            },
            "tuning": {
                "grid_step": 0.1, "grid_size": len(grid), "objective": "validation NDCG@10",
                "start_weights": self.base_cfg.weights, "start_val_ndcg10": start_val["start"]["mean"]["ndcg10"],
                "best_weights": best_w, "best_val_ndcg10": tuned_val["tuned"]["mean"]["ndcg10"],
                "top10": grid[:10],
            },
            "test": {name: {k: v for k, v in r.items() if k not in ("per_student", "student_ids")} for name, r in main.items()},
            "ablation": {name: {k: v for k, v in r.items() if k not in ("per_student", "student_ids")} for name, r in ablation.items()},
            "segments_ndcg10": segments,
            "bootstrap": ci,
            "production_weights": self.production_cfg.weights,
            "production_path_mismatches": int(mismatches),
            "model_latency_ms": model_latency,
            "latency_end_to_end_ms": {"students": len(lat), "p50": statistics.median(lat),
                                      "p95": lat[int(0.95 * (len(lat) - 1))], "max": lat[-1],
                                      "catalogue": len(ds.internships)},
            "runtime_s": round(time.time() - t_start, 1),
        }
        self.embedder.flush()
        RESULTS.mkdir(parents=True, exist_ok=True)
        (RESULTS / "results.json").write_text(json.dumps(results, indent=2))
        per_student = {name: {"student_ids": r["student_ids"], **r["per_student"]} for name, r in main.items()}
        (RESULTS / "per_student_test.json").write_text(json.dumps(per_student))
        return results


def main():
    r = Evaluator().run()
    print(json.dumps({k: r[k] for k in ("dataset", "tuning")}, indent=1, default=str)[:3000])
    print(f"{'model':28s} {'P@5':>6s} {'R@5':>6s} {'NDCG@10':>8s} {'MAP@10':>7s} {'cov':>6s} {'ms p95':>7s}")
    for name, m in r["test"].items():
        mm = m["mean"]
        lat = r["model_latency_ms"].get(name, {}).get("p95", float("nan"))
        print(f"{name:28s} {mm['p5']:6.3f} {mm['r5']:6.3f} {mm['ndcg10']:8.3f} {mm['ap10']:7.3f} {m['coverage']:6.3f} {lat:7.1f}")
    print("ablation:", {k: round(v["mean"]["ndcg10"], 4) for k, v in r["ablation"].items()})
    print("segments:", r["segments_ndcg10"])
    print("production path mismatches:", r["production_path_mismatches"], "| e2e latency:", r["latency_end_to_end_ms"])


if __name__ == "__main__":
    main()
