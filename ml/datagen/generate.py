"""Seeded SYNTHETIC dataset generator (Phase 4).

    python -m datagen.generate            # writes data/processed/synthetic/

Everything produced here is SYNTHETIC. It exists so the recommender can be developed and
evaluated before real data exists; every result computed on it must be labelled as synthetic.

Avoiding circular evaluation
----------------------------
Interactions are NOT produced by the recommender's scoring formula. Each student has HIDDEN
attributes the recommender never sees, and a hidden utility decides what they view, save and apply to:

    u(s, i) = 1.6 · true_interest[s, category(i)]           true interests ≠ stated interests
            + 1.4 · proficiency_fit(s, i)                   hidden skill levels 1–3, not just presence
            + 0.5 · prestige[company(i)]                    hidden company attractiveness
            + 0.6 · taste_s · taste_i / √d                  latent taste, invisible to content models
            + 0.4 · tanh((stipend_i − reservation_s)/8000)  hidden reservation stipend (≠ stated minimum)
            + 0.5 · location(s, i)                          hidden mobility / remote affinity
            + ε(s, i),  ε ~ N(0, 0.6²)                      idiosyncratic noise

What the recommender sees are noisy proxies: a subset of true skills (and a few over-claimed ones),
stated interests with items dropped or added, a rounded or missing minimum stipend, and so on.
These parameters were fixed in this file BEFORE any model was evaluated; only the interaction
VOLUME (view/save/apply rates) was checked when choosing the behaviour thresholds.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass
from datetime import date, datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from recsys.skills import SkillEntry

from .reference import REPO_ROOT, Reference, load_reference

OUT_DIR = REPO_ROOT / "data" / "processed" / "synthetic"
TEMPLATES = Path(__file__).with_name("templates.yaml")


@dataclass(frozen=True)
class GeneratorConfig:
    seed: int = 42
    n_students: int = 500
    n_internships: int = 1000
    n_companies: int = 60
    reference_date: date = date(2027, 1, 15)  # "today" for evaluation; history covers the days before
    history_days: int = 60
    taste_dim: int = 4
    # hidden utility weights
    w_interest: float = 1.6
    w_skill: float = 1.4
    w_prestige: float = 0.5
    w_taste: float = 0.6
    w_stipend: float = 0.4
    w_location: float = 0.5
    noise_sd: float = 0.6
    # behaviour on the standardised utility z. Midpoints and session activity were calibrated ONLY on
    # interaction volume (target ≈ 30–40% of impressions viewed, ≈ 20% of views saved, ≈ 10% applied),
    # before any model was evaluated. The first draft (0.3 / 1.2 / 1.6, scale 2.5) gave an unrealistic
    # 44% save rate and 30% apply rate per view.
    view_mid: float = 1.0
    view_slope: float = 2.0
    save_mid: float = 2.3
    save_slope: float = 2.5
    apply_mid: float = 2.7
    apply_slope: float = 3.0
    dismiss_below: float = -0.5
    dismiss_prob: float = 0.08
    impressions_per_session: int = 12
    interest_share: float = 0.6  # share of impressions drawn from the student's stated interest categories
    session_gamma_shape: float = 1.2
    session_gamma_scale: float = 4.0
    # noise between hidden truth and what the system observes
    keep_skill_base: float = 0.65
    keep_skill_per_level: float = 0.10
    overclaim_prob: float = 0.05
    interest_drop_prob: float = 0.25
    interest_add_prob: float = 0.15
    raw_alias_prob: float = 0.25
    raw_variant_prob: float = 0.10
    raw_typo_prob: float = 0.05


def _sigmoid(x):
    return 1.0 / (1.0 + np.exp(-x))


def _ids(xs) -> str:
    return "|".join(str(int(x)) for x in sorted(xs))


class Generator:
    def __init__(self, cfg: GeneratorConfig = GeneratorConfig(), ref: Reference | None = None):
        self.cfg = cfg
        self.ref = ref or load_reference()
        self.rng = np.random.default_rng(cfg.seed)
        with open(TEMPLATES, encoding="utf-8") as f:
            self.t = yaml.safe_load(f)
        self.branch_id = {v: k for k, v in self.ref.branches.items()}
        self.degree_id = {v: k for k, v in self.ref.degrees.items()}
        self.cat_ids = list(self.ref.categories)
        self.soft_ids = [i for i, e in self.ref.skills.items() if e.skill_type == "soft"]

    # ------------------------------------------------------------ noisy skill names
    def raw_name(self, e: SkillEntry, allow_typo: bool) -> tuple[str, bool]:
        """A surface form as a recruiter might type it. Returns (text, is_typo)."""
        r = self.rng.random()
        c = self.cfg
        if allow_typo and r < c.raw_typo_prob and len(e.name) >= 5:
            k = int(self.rng.integers(1, len(e.name) - 2))
            s = e.name
            return s[:k] + s[k + 1] + s[k] + s[k + 2:], True  # swap two adjacent letters
        r -= c.raw_typo_prob
        if r < c.raw_alias_prob and e.aliases:
            return str(self.rng.choice(e.aliases)), False
        r -= c.raw_alias_prob
        if r < c.raw_variant_prob and not e.case_sensitive:
            variant = self.rng.choice(["lower", "upper", "spaced"])
            if variant == "lower":
                return e.name.lower(), False
            if variant == "upper":
                return e.name.upper(), False
            return e.name.replace(".", " ").replace("-", " "), False
        return e.name, False

    # ------------------------------------------------------------ companies
    def companies(self) -> pd.DataFrame:
        c = self.cfg
        names = [f"{p} {s}" for p in self.t["company_prefixes"] for s in self.t["company_suffixes"]]
        chosen = self.rng.choice(len(names), c.n_companies, replace=False)
        city_ids = list(self.ref.cities)
        city_w = np.array([5, 4, 4, 4, 3, 3, 3, 2, 2, 2, 1, 1, 1, 1, 1, 1, 1, 1], dtype=float)[: len(city_ids)]
        rows = []
        for n, k in enumerate(chosen, start=1):
            focus = self.rng.choice(self.cat_ids, int(self.rng.integers(1, 4)), replace=False)
            rows.append({
                "company_id": n, "name": names[k],
                "city_id": int(self.rng.choice(city_ids, p=city_w / city_w.sum())),
                "focus_category_ids": _ids(focus),
                "size_weight": float(self.rng.lognormal(0, 0.7)),
                "hidden_prestige": float(self.rng.normal(0, 1)),
            })
        return pd.DataFrame(rows)

    # ------------------------------------------------------------ internships
    def internships(self, companies: pd.DataFrame) -> pd.DataFrame:
        c, ref, rng = self.cfg, self.ref, self.rng
        w = companies["size_weight"].to_numpy()
        rows = []
        for iid in range(1, c.n_internships + 1):
            comp = companies.iloc[int(rng.choice(len(companies), p=w / w.sum()))]
            focus = [int(x) for x in comp["focus_category_ids"].split("|")]
            cat = int(rng.choice(focus))
            key = ref.category_keys[cat]
            tc = self.t["categories"][key]
            pool = [s for s in ref.skills_in_domain(key) if s not in self.soft_ids]
            req = list(rng.choice(pool, min(len(pool), int(rng.integers(2, 6))), replace=False))
            rest = [s for s in pool + self.soft_ids if s not in req]
            pref = list(rng.choice(rest, int(rng.integers(0, 4)), replace=False))
            raw_req, raw_pref, typos = [], [], 0
            for n, s in enumerate(req):
                text, typo = self.raw_name(ref.skills[s], allow_typo=n > 0)  # first required skill never typo'd
                raw_req.append(text)
                typos += typo
            for s in pref:
                text, typo = self.raw_name(ref.skills[s], allow_typo=True)
                raw_pref.append(text)
                typos += typo
            phrases = list(rng.choice(tc["phrases"], int(rng.integers(3, 5)), replace=False))
            description = " ".join(phrases) + f" You will use {', '.join(raw_req)}."
            mode = str(rng.choice(["onsite", "remote", "hybrid"], p=[0.45, 0.30, 0.25]))
            city = None
            if mode != "remote":
                city = int(comp["city_id"]) if rng.random() < 0.8 else int(rng.choice(list(ref.cities)))
            stipend = tc["stipend"] * np.exp(0.2 * comp["hidden_prestige"]) * rng.lognormal(0, 0.25)
            stipend = 0 if rng.random() < 0.10 else int(round(stipend / 1000) * 1000)
            years = branches = degrees = ""
            if rng.random() < 0.35:
                year_sets = [[3, 4], [4], [2, 3, 4], [3]]
                years = _ids(year_sets[int(rng.integers(len(year_sets)))])
            if rng.random() < 0.30:
                branches = _ids(self.branch_id[b] for b in tc["branches"])
            if rng.random() < 0.15:
                allowed = [d for d, bs in self.t["degree_branches"].items() if set(bs) & set(tc["branches"])]
                degrees = _ids(self.degree_id[d] for d in allowed)
            min_cgpa = float(rng.choice([6.0, 6.5, 7.0, 7.5, 8.0])) if rng.random() < 0.30 else None
            ref_date = c.reference_date
            rows.append({
                "internship_id": iid, "company_id": int(comp["company_id"]),
                "title": str(rng.choice(tc["titles"])), "description": description, "category_id": cat,
                "raw_required_skills": "|".join(raw_req), "raw_preferred_skills": "|".join(raw_pref),
                "work_mode": mode, "city_id": city, "stipend_monthly": stipend,
                "duration_months": int(rng.choice([1, 2, 3, 4, 6], p=[0.05, 0.2, 0.35, 0.05, 0.35])),
                "openings": int(rng.integers(1, 6)),
                "start_date": (ref_date + timedelta(days=int(rng.integers(30, 91)))).isoformat(),
                "deadline": (ref_date + timedelta(days=int(rng.integers(7, 61)))).isoformat(),
                "eligible_degree_ids": degrees, "eligible_branch_ids": branches, "eligible_years": years,
                "min_cgpa": min_cgpa,
                "hidden_true_required_ids": _ids(req), "hidden_true_preferred_ids": _ids(pref),
                "hidden_raw_typos": typos,
            })
        return pd.DataFrame(rows)

    # ------------------------------------------------------------ students
    def students(self) -> pd.DataFrame:
        c, ref, rng, t = self.cfg, self.ref, self.rng, self.t
        degrees = list(t["degree_weights"])
        dw = np.array([t["degree_weights"][d] for d in degrees], dtype=float)
        city_ids = list(ref.cities)
        rows = []
        for sid in range(1, c.n_students + 1):
            degree = str(rng.choice(degrees, p=dw / dw.sum()))
            branch = str(rng.choice(t["degree_branches"][degree]))
            pg = degree in ("MCA", "M.Tech", "MBA")
            year = int(rng.choice([1, 2], p=[0.5, 0.5])) if pg else int(rng.choice([1, 2, 3, 4], p=[0.1, 0.25, 0.35, 0.3]))
            cgpa = round(float(np.clip(rng.normal(7.5, 0.9), 5.0, 10.0)), 2)

            # hidden true interests: 1–3 categories drawn from the branch prior
            prior = t["branch_interest_priors"][branch]
            keys = list(prior)
            p = np.array([prior[k] for k in keys], dtype=float)
            chosen = rng.choice(keys, min(len(keys), int(rng.integers(1, 4))), replace=False, p=p / p.sum())
            weights = rng.dirichlet(np.ones(len(chosen)))
            true_interest = {ref.category_id(k): float(v) for k, v in zip(chosen, weights)}

            # hidden true skills with proficiency 1–3
            true_skills: dict[int, int] = {}
            for cat, wt in true_interest.items():
                pool = [s for s in ref.skills_in_domain(ref.category_keys[cat]) if s not in self.soft_ids]
                n = int(np.clip(round(2 + 5 * wt + rng.normal(0, 1)), 1, len(pool)))
                for s in rng.choice(pool, n, replace=False):
                    true_skills[int(s)] = int(rng.choice([1, 2, 3], p=[0.4, 0.4, 0.2]))
            for s in rng.choice(self.soft_ids, int(rng.integers(0, 3)), replace=False):
                true_skills[int(s)] = int(rng.choice([1, 2, 3]))

            # observed (stated) skills: some forgotten, a few over-claimed
            stated = {s for s, lvl in true_skills.items() if rng.random() < c.keep_skill_base + c.keep_skill_per_level * lvl}
            if not stated:
                stated = {max(true_skills, key=true_skills.get)}
            if rng.random() < c.overclaim_prob:
                stated |= {int(x) for x in rng.choice(list(ref.skills), int(rng.integers(1, 3)), replace=False)}

            # observed (stated) interests: top ones, sometimes one dropped or a random one added
            top = sorted(true_interest, key=true_interest.get, reverse=True)
            stated_int = [k for k in top if true_interest[k] >= 0.15][:3] or top[:1]
            if len(stated_int) > 1 and rng.random() < c.interest_drop_prob:
                stated_int.pop(int(rng.integers(0, len(stated_int))))
            if rng.random() < c.interest_add_prob:
                stated_int.append(int(rng.choice(self.cat_ids)))

            home = int(rng.choice(city_ids))
            mobility, remote_aff = float(rng.random()), float(rng.random())
            pref_cities = set()
            if rng.random() < 0.8:
                pref_cities = {home}
                if mobility > 0.5:
                    pref_cities |= {int(x) for x in rng.choice(city_ids, int(rng.integers(1, 3)), replace=False)}
            if remote_aff > 0.75:
                mode = "remote"
            elif remote_aff < 0.25:
                mode = "onsite"
            else:
                mode = str(rng.choice(["any", "hybrid"], p=[0.6, 0.4]))
            reservation = float(8000 * rng.lognormal(0, 0.5))
            stated_min = int(round(reservation / 5000) * 5000) if rng.random() < 0.7 else None
            dur_pref = int(rng.choice([2, 3, 6]))

            rows.append({
                "student_id": sid, "degree_id": self.degree_id[degree], "branch_id": self.branch_id[branch],
                "year_of_study": year, "cgpa": cgpa,
                "skill_ids": _ids(stated), "interest_category_ids": _ids(set(stated_int)),
                "preferred_city_ids": _ids(pref_cities), "work_mode": mode,
                "min_stipend": stated_min or None,
                "preferred_duration_months": dur_pref if rng.random() < 0.5 else None,
                "hidden_true_skills": "|".join(f"{s}:{level}" for s, level in sorted(true_skills.items())),
                "hidden_true_interest": json.dumps({str(k): round(v, 4) for k, v in true_interest.items()}),
                "hidden_home_city": home, "hidden_mobility": mobility, "hidden_remote_affinity": remote_aff,
                "hidden_reservation_stipend": round(reservation), "hidden_duration_pref": dur_pref,
                "hidden_activity": float(rng.gamma(c.session_gamma_shape, c.session_gamma_scale)),
            })
        return pd.DataFrame(rows)

    # ------------------------------------------------------------ hidden utility
    def utility(self, students: pd.DataFrame, internships: pd.DataFrame, companies: pd.DataFrame):
        """Returns (u_true, u_noisy): students × internships. u_true has no idiosyncratic noise."""
        c, rng = self.cfg, self.rng
        n_s, n_i, n_k = len(students), len(internships), len(self.ref.skills)
        cat_index = {cid: k for k, cid in enumerate(self.cat_ids)}

        interest = np.zeros((n_s, len(self.cat_ids)))
        prof = np.zeros((n_s, n_k + 1))
        for r, row in enumerate(students.itertuples()):
            for k, v in json.loads(row.hidden_true_interest).items():
                interest[r, cat_index[int(k)]] = v
            for pair in row.hidden_true_skills.split("|"):
                s, lvl = pair.split(":")
                prof[r, int(s)] = int(lvl) / 3.0
        req = np.zeros((n_i, n_k + 1))
        pref = np.zeros((n_i, n_k + 1))
        for r, row in enumerate(internships.itertuples()):
            ids = [int(x) for x in row.hidden_true_required_ids.split("|")]
            req[r, ids] = 1.0 / len(ids)
            if row.hidden_true_preferred_ids:
                ids = [int(x) for x in row.hidden_true_preferred_ids.split("|")]
                pref[r, ids] = 1.0 / len(ids)
        cat_of = np.array([cat_index[x] for x in internships["category_id"]])

        interest_term = interest[:, cat_of]
        skill_term = prof @ req.T + 0.3 * (prof @ pref.T)
        prestige = companies.set_index("company_id")["hidden_prestige"]
        prestige_term = np.broadcast_to(prestige.loc[internships["company_id"]].to_numpy(), (n_s, n_i))
        zs = rng.normal(0, 1, (n_s, c.taste_dim))
        zi = rng.normal(0, 1, (n_i, c.taste_dim))
        taste_term = zs @ zi.T / np.sqrt(c.taste_dim)
        stipend_term = np.tanh(
            (internships["stipend_monthly"].to_numpy()[None, :] - students["hidden_reservation_stipend"].to_numpy()[:, None]) / 8000
        )
        home = students["hidden_home_city"].to_numpy()[:, None]
        mob = students["hidden_mobility"].to_numpy()[:, None]
        rem = students["hidden_remote_affinity"].to_numpy()[:, None]
        city = internships["city_id"].fillna(-1).to_numpy()[None, :]
        mode = internships["work_mode"].to_numpy()[None, :]
        same_city = np.where(city == home, 1.0, mob)
        location_term = np.where(mode == "remote", rem, np.where(mode == "hybrid", 0.75 * same_city + 0.25 * rem, same_city))

        u_true = (c.w_interest * interest_term + c.w_skill * skill_term + c.w_prestige * prestige_term
                  + c.w_taste * taste_term + c.w_stipend * stipend_term + c.w_location * location_term)
        u_noisy = u_true + rng.normal(0, c.noise_sd, u_true.shape)
        return u_true, u_noisy

    # ------------------------------------------------------------ eligibility (observed fields)
    @staticmethod
    def eligibility(students: pd.DataFrame, internships: pd.DataFrame) -> np.ndarray:
        """Same rules as recsys.eligibility (deadlines are all after the reference date)."""
        def parse(v):
            return {int(x) for x in str(v).split("|")} if isinstance(v, str) and v else set()

        E = np.ones((len(students), len(internships)), dtype=bool)
        deg, br = students["degree_id"].to_numpy(), students["branch_id"].to_numpy()
        yr, cg = students["year_of_study"].to_numpy(), students["cgpa"].to_numpy()
        for j, row in enumerate(internships.itertuples()):
            for allowed, values in ((parse(row.eligible_degree_ids), deg), (parse(row.eligible_branch_ids), br),
                                    (parse(row.eligible_years), yr)):
                if allowed:
                    E[:, j] &= np.isin(values, list(allowed))
            if pd.notna(row.min_cgpa):
                E[:, j] &= cg >= row.min_cgpa
        return E

    # ------------------------------------------------------------ behaviour
    def interactions(self, students, internships, u_noisy, eligible) -> pd.DataFrame:
        c, rng = self.cfg, self.rng
        z = (u_noisy - u_noisy[eligible].mean()) / u_noisy[eligible].std()
        cats = internships["category_id"].to_numpy()
        start = datetime.combine(c.reference_date, datetime.min.time()) - timedelta(days=c.history_days)
        rows = []
        self.n_impressions = 0
        for r, row in enumerate(students.itertuples()):
            stated = {int(x) for x in row.interest_category_ids.split("|")} if row.interest_category_ids else set()
            n_sessions = 1 + int(rng.poisson(row.hidden_activity))
            days = np.sort(rng.uniform(0, c.history_days, n_sessions))
            closed: set[int] = set()  # applied or dismissed: the system stops showing these
            for day in days:
                pool = np.flatnonzero(eligible[r])
                pool = pool[~np.isin(pool, list(closed))]
                if len(pool) == 0:
                    break
                in_int = pool[np.isin(cats[pool], list(stated))]
                k = c.impressions_per_session
                n_int = min(len(in_int), int(rng.binomial(k, c.interest_share)))
                shown = list(rng.choice(in_int, n_int, replace=False)) if n_int else []
                others = pool[~np.isin(pool, shown)]
                shown += list(rng.choice(others, min(len(others), k - n_int), replace=False))
                ts = start + timedelta(days=float(day))
                self.n_impressions += len(shown)
                for n, j in enumerate(shown):
                    t0 = ts + timedelta(minutes=2 * n)
                    iid = int(internships.iloc[j]["internship_id"])
                    zz = z[r, j]
                    if rng.random() < _sigmoid(c.view_slope * (zz - c.view_mid)):
                        rows.append((int(row.student_id), iid, "view", t0))
                        if rng.random() < _sigmoid(c.save_slope * (zz - c.save_mid)):
                            rows.append((int(row.student_id), iid, "save", t0 + timedelta(seconds=40)))
                        if rng.random() < _sigmoid(c.apply_slope * (zz - c.apply_mid)):
                            rows.append((int(row.student_id), iid, "apply", t0 + timedelta(seconds=90)))
                            closed.add(j)
                    elif zz < c.dismiss_below and rng.random() < c.dismiss_prob:
                        rows.append((int(row.student_id), iid, "dismiss", t0 + timedelta(seconds=10)))
                        closed.add(j)
        df = pd.DataFrame(rows, columns=["student_id", "internship_id", "type", "timestamp"])
        return df.sort_values(["timestamp", "student_id", "internship_id", "type"]).reset_index(drop=True)

    # ------------------------------------------------------------ main
    def run(self, out_dir: Path = OUT_DIR) -> dict:
        companies = self.companies()
        internships = self.internships(companies)
        students = self.students()
        u_true, u_noisy = self.utility(students, internships, companies)
        eligible = self.eligibility(students, internships)
        interactions = self.interactions(students, internships, u_noisy, eligible)

        out_dir.mkdir(parents=True, exist_ok=True)
        files = {
            "companies.csv": companies, "internships.csv": internships,
            "students.csv": students, "interactions.csv": interactions,
        }
        for name, df in files.items():
            df.to_csv(out_dir / name, index=False)
        np.save(out_dir / "hidden_utility_true.npy", u_true.astype(np.float32))
        hashes = {name: hashlib.sha256((out_dir / name).read_bytes()).hexdigest() for name in files}
        manifest = {
            "synthetic": True,
            "generator_config": {k: (v.isoformat() if isinstance(v, date) else v) for k, v in asdict(self.cfg).items()},
            "counts": {
                "companies": len(companies), "internships": len(internships), "students": len(students),
                "skills": len(self.ref.skills), "impressions": self.n_impressions, "interactions": len(interactions),
                **{f"interactions_{k}": int(v) for k, v in interactions["type"].value_counts().items()},
            },
            "eligible_pair_share": float(eligible.mean()),
            "sha256": hashes,
        }
        (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2))
        return manifest


def main() -> None:
    manifest = Generator().run()
    print(json.dumps({k: manifest[k] for k in ("counts", "eligible_pair_share")}, indent=2))
    print("SHA-256:", {k: v[:12] for k, v in manifest["sha256"].items()})


if __name__ == "__main__":
    main()
