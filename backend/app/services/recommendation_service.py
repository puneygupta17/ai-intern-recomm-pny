"""RecommendationEngine: the backend's single bridge to the `recsys` package (design §2.2, §4.3, §7.10).

Created once at start-up and kept on app.state. It owns the embedder, the HybridRecommender, the
skill matcher and the collaborative model, and keeps internship vectors in sync with the database.
"""

from __future__ import annotations

import hashlib
import logging
import threading
import time
from dataclasses import replace
from datetime import date, datetime, timezone
from decimal import Decimal

import numpy as np
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models import (Internship, InternshipEmbedding, RecommendationLog,
                        RecommendationLogItem, Skill, StudentProfile)
from recsys.collaborative import ItemItemModel
from recsys.config import RecommenderConfig
from recsys.eligibility import filter_eligible, is_eligible
from recsys.embedders import MiniLMEmbedder, TfidfEmbedder
from recsys.features import InternshipFeatures, StudentFeatures, TextBuilder, Vocabulary
from recsys.hybrid import HybridRecommender, RecommendationResult
from recsys.skills import SkillMatcher

from . import presenters
from .internship_service import load_internships, real_posting, saved_ids, visible_condition
from .features import activity_events, build_vocabulary, load_internship_features, skill_entries, student_features

log = logging.getLogger("app.recommender")


class RecommendationEngine:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.config = RecommenderConfig.from_yaml(settings.resolve(settings.recommender_config))
        self.recommender: HybridRecommender | None = None
        self.matcher: SkillMatcher | None = None
        self.embedder_label = "not-loaded"
        self._persist_vectors = False
        self._lock = threading.RLock()

    # ------------------------------------------------------------------ start-up
    def start(self, db: Session) -> None:
        """Load the model (or the TF-IDF fallback), vocabulary, stored vectors and the collaborative model."""
        vocab = build_vocabulary(db)
        all_internships = load_internship_features(db)
        embedder = None
        if self.settings.embedder == "minilm":
            try:
                embedder = MiniLMEmbedder(self.settings.embedding_model)
                self.embedder_label, self._persist_vectors = "minilm", True
            except Exception as exc:  # NFR-19: never fail to start because of the model
                log.warning("embedding model unavailable (%s); using TF-IDF fallback", exc)
        if embedder is None:
            self._tfidf_corpus = self._corpus(vocab, all_internships)
            embedder = TfidfEmbedder(self._tfidf_corpus)
            self.embedder_label, self._persist_vectors = "tfidf-fallback", False
        self.recommender = HybridRecommender(self.config, embedder, vocab)
        self.matcher = SkillMatcher(skill_entries(db))
        self._load_vectors(db, [i for i in all_internships if i.is_open])
        self.rebuild_collaborative(db)
        log.info("recommender ready embedder=%s version=%s internships=%d", self.embedder_label,
                 self.model_version, len(all_internships))

    @staticmethod
    def _corpus(vocab: Vocabulary, internships: list[InternshipFeatures]) -> list[str]:
        """The texts the TF-IDF fallback learns its words from."""
        tb = TextBuilder(vocab)
        return [tb.internship_text(i) for i in internships] or list(vocab.skills.values()) or ["internship"]

    def _refit_tfidf(self, db: Session) -> None:
        """TF-IDF only knows the words it was fitted on, so fit again when posting texts have changed.
        The whole recommender is replaced in one step: a request never mixes old and new vectors."""
        old = self.recommender
        if not isinstance(old.embedder, TfidfEmbedder):
            return
        corpus = self._corpus(old.vocab, load_internship_features(db))
        with self._lock:
            if corpus != self._tfidf_corpus:
                self._tfidf_corpus = corpus
                self.recommender = HybridRecommender(self.config, TfidfEmbedder(corpus), old.vocab,
                                                     collaborative=old.collaborative, titles=old.titles)

    @property
    def model_version(self) -> str:
        return self.recommender.model_version if self.recommender else "not-loaded"

    # ------------------------------------------------------------------ internship vectors
    def _hash(self, text: str) -> str:
        """Fingerprint of a stored vector: the model that made it and the text it was made from."""
        embedder = self.recommender.embedder
        model = getattr(embedder, "model_name", embedder.name)
        return hashlib.sha256(f"{model}\n{text}".encode("utf-8")).hexdigest()

    def _load_vectors(self, db: Session, internships: list[InternshipFeatures]) -> None:
        """Reuse stored vectors whose text is unchanged; embed (and store) the rest."""
        rec = self.recommender
        if self._persist_vectors and internships:
            stored = {e.internship_id: e for e in db.scalars(
                select(InternshipEmbedding).where(InternshipEmbedding.model_name == rec.embedder.name))}
            for i in internships:
                text = rec.text_builder.internship_text(i)
                row = stored.get(i.internship_id)
                if row is not None and row.text_hash == self._hash(text):
                    rec.vectors.put(i.internship_id, text, np.frombuffer(row.vector, dtype=np.float32))
        self.sync_vectors(db, internships)

    def sync_vectors(self, db: Session, internships: list[InternshipFeatures]) -> None:
        """Embed internships whose text changed and store the vectors (design §4.5: on approval or edit)."""
        rec = self.recommender
        with self._lock:
            stale = [i for i in internships if not rec.vectors.has_current(i)]
            if not stale:
                return
            rec.vectors.ensure(stale)
            if not self._persist_vectors:
                return
            for i in stale:
                text = rec.text_builder.internship_text(i)
                vec = rec.vectors.vector(i.internship_id).astype(np.float32).tobytes()
                row = db.get(InternshipEmbedding, i.internship_id)
                if row is None:
                    db.add(InternshipEmbedding(internship_id=i.internship_id, model_name=rec.embedder.name,
                                               text_hash=self._hash(text), vector=vec))
                else:
                    row.model_name, row.text_hash, row.vector = rec.embedder.name, self._hash(text), vec
            db.flush()

    def sync_internship(self, db: Session, internship_id: int) -> None:
        self.sync_vectors(db, load_internship_features(db, ids=[internship_id]))

    def refresh_reference(self, db: Session) -> None:
        """After an admin changes skills: new names for texts and explanations, new matcher."""
        with self._lock:
            self.recommender.set_vocabulary(build_vocabulary(db))
            self.matcher = SkillMatcher(skill_entries(db))

    # ------------------------------------------------------------------ collaborative model
    def rebuild_collaborative(self, db: Session) -> None:
        w = self.config.interaction_weights
        events = [(sid, iid, w[t]) for sid, iid, t in activity_events(db)[0] if t in w]
        # Events on postings outside item_ids are ignored by the model, so demo activity has no influence either
        item_ids = list(db.scalars(select(Internship.id).where(real_posting()).order_by(Internship.id)))
        titles = dict(db.execute(select(Internship.id, Internship.title)).all())
        model = ItemItemModel(self.config.cf_neighbours, self.config.cf_min_shared_students).fit(events, item_ids)
        with self._lock:
            self.recommender.collaborative = model
            self.recommender.titles = titles

    def _maybe_rebuild_collaborative(self, db: Session) -> None:
        cf = self.recommender.collaborative
        if cf is None or cf.built_at is None or time.time() - cf.built_at > self.config.cf_rebuild_after_seconds:
            self.rebuild_collaborative(db)
            self._refit_tfidf(db)  # same timetable as the collaborative model

    # ------------------------------------------------------------------ student-facing
    def student(self, db: Session, profile: StudentProfile) -> StudentFeatures:
        return student_features(db, profile, self.config.interaction_weights)

    def recommend(self, db: Session, profile: StudentProfile, today: date, n: int | None = None,
                  log_result: bool = True) -> tuple[RecommendationResult, StudentFeatures, list[InternshipFeatures]]:
        start = time.perf_counter()
        self._maybe_rebuild_collaborative(db)
        s = self.student(db, profile)
        candidates = load_internship_features(db, where=visible_condition(today))
        self.sync_vectors(db, candidates)
        result = self.recommender.recommend(s, candidates, today, n=n)
        latency_ms = int((time.perf_counter() - start) * 1000)
        if log_result:
            self._log(db, profile.user_id, result, latency_ms)
        log.info("recommendations student=%s candidates=%d cold_start=%s version=%s latency_ms=%d",
                 profile.user_id, result.candidate_count, result.cold_start, result.model_version, latency_ms)
        return result, s, candidates

    @staticmethod
    def _dec(x: float | None) -> Decimal | None:
        return None if x is None else Decimal(str(round(min(max(x, 0.0), 1.0), 4)))

    def _log(self, db: Session, student_id: int, result: RecommendationResult, latency_ms: int) -> None:
        entry = RecommendationLog(student_id=student_id, model_version=result.model_version,
                                  cold_start=result.cold_start, candidate_count=result.candidate_count,
                                  latency_ms=latency_ms, reason=result.reason)
        for item in result.items:
            c = item.components
            entry.items.append(RecommendationLogItem(
                rank=item.rank, internship_id=item.internship_id, final_score=self._dec(item.final_score),
                semantic=self._dec(c["semantic"]), skill=self._dec(c["skill"]),
                preference=self._dec(c["preference"]), collaborative=self._dec(c["collaborative"])))
        db.add(entry)

    def explain_one(self, db: Session, s: StudentFeatures, internship: InternshipFeatures, today: date):
        """Explanation for a single internship (detail page), computed exactly as in a recommendation list.
        A dismissal only hides the internship from that list, so it does not remove the explanation here."""
        listed = s  # with dismissals: what the list itself is scored from
        s = replace(s, dismissed_ids=frozenset())
        if not s.is_scorable or not is_eligible(s, internship, today):
            return None, None
        self._maybe_rebuild_collaborative(db)
        self.sync_vectors(db, [internship])
        pool = self._signal_pool(db, listed, internship, today)
        result = self.recommender.recommend(s, [internship], today, n=1, signal_pool=pool)
        return (result.items[0], result.weights) if result.items else (None, None)

    def _signal_pool(self, db: Session, s: StudentFeatures, internship: InternshipFeatures,
                     today: date) -> list[int]:
        """Ids of the other internships the list would score. The list keeps the collaborative weight if
        ANY of them has a signal. They are only loaded when this internship has no signal of its own."""
        rec = self.recommender
        cf = rec.collaborative
        if cf is None or rec.is_cold_start(s) or cf.score(s.history, [internship.internship_id]).any():
            return []
        candidates = load_internship_features(db, where=visible_condition(today))
        return [i.internship_id for i in filter_eligible(s, candidates, today)]

    # ------------------------------------------------------------------ recruiter-facing
    def applicant_matches(self, db: Session, internship: InternshipFeatures,
                          profiles: list[StudentProfile]) -> dict[int, dict]:
        """FR-R-08: semantic + skill + preference; behaviour data is never used to rank people (§7.8, D15).
        Returns, per student id, the score, components, contributions and matched/missing skill ids."""
        self.sync_vectors(db, [internship])
        students = {p.user_id: student_features(db, p, with_activity=False) for p in profiles}
        out = {}
        for sid, score, comps, sk in self.recommender.rank_applicants(internship, list(students.values())):
            w = self.recommender.effective_weights(students[sid], use_collaborative=False)
            out[sid] = {
                "score": round(score, 4),
                "score_percent": int(round(score * 100)),
                "components": {k: (None if v is None else round(float(v), 4)) for k, v in comps.items()},
                "contributions": {k: round(w[k] * (comps[k] or 0.0), 4) for k in comps if w.get(k, 0) > 0},
                "matched_ids": sk.matched_required | sk.matched_preferred,
                "missing_ids": sk.missing_required | sk.missing_preferred,
            }
        return out

    # ------------------------------------------------------------------ helpers for presenters
    def skill_rows(self, db: Session, ids) -> dict[int, Skill]:
        ids = list(ids)
        if not ids:
            return {}
        return {s.id: s for s in db.scalars(select(Skill).where(Skill.id.in_(ids)))}

    def explanation_out(self, db: Session, expl) -> dict:
        rows = self.skill_rows(db, set(expl.matched_skill_ids) | set(expl.missing_skill_ids))

        def skills(ids):
            return [{"id": rows[i].id, "name": rows[i].name, "skill_type": rows[i].skill_type}
                    for i in sorted(ids, key=lambda i: rows[i].name.lower()) if i in rows]

        return {
            "reasons": [{"component": r.component, "text": r.text, "value": round(r.contribution, 4)}
                        for r in expl.reasons],
            "matched_skills": skills(expl.matched_skill_ids),
            "missing_skills": skills(expl.missing_skill_ids),
            "matched_preferences": [{"type": t, "text": txt} for t, txt in expl.matched_preferences],
            "components": {k: (None if v is None else round(float(v), 4)) for k, v in expl.components.items()},
            "weights": {k: round(float(v), 4) for k, v in expl.weights.items()},
            "contributions": {k: round(float(v), 4) for k, v in expl.contributions.items()},
        }


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


# ============================================================================ student endpoints
def recommendations_out(db: Session, engine: RecommendationEngine, profile: StudentProfile, today: date,
                        n: int | None) -> dict:
    """GET /students/me/recommendations (FR-S-08, FR-E-01 to FR-E-07, FR-E-10). Logged (FR-E-07)."""
    result, _, _ = engine.recommend(db, profile, today, n=n)
    ids = [item.internship_id for item in result.items]
    rows = {i.id: i for i in load_internships(db, ids)}
    saved = saved_ids(db, profile.user_id, ids)
    items = [{"rank": item.rank, "score": round(item.final_score, 4),
              "score_percent": int(round(item.final_score * 100)),
              "internship": presenters.internship_summary(rows[item.internship_id]),
              "explanation": engine.explanation_out(db, item.explanation),
              "saved": item.internship_id in saved}
             for item in result.items]
    return {"items": items, "reason": result.reason, "cold_start": result.cold_start,
            "model_version": result.model_version, "generated_at": utcnow()}


def aggregate_skill_gap(db: Session, engine: RecommendationEngine, profile: StudentProfile, today: date,
                        n: int) -> dict:
    """FR-S-10 (design §7.9): missing skills counted over the student's current top-n recommendations.
    Not logged as a served list: the student sees a summary, not the recommendations."""
    result, _, _ = engine.recommend(db, profile, today, n=n, log_result=False)
    needed: dict[int, int] = {}
    required: dict[int, int] = {}
    for item in result.items:
        sm = item.explanation.skill_match
        for sid in sm.missing_required | sm.missing_preferred:
            needed[sid] = needed.get(sid, 0) + 1
        for sid in sm.missing_required:
            required[sid] = required.get(sid, 0) + 1
    rows = engine.skill_rows(db, needed)
    order = sorted(needed, key=lambda sid: (-needed[sid], -required.get(sid, 0), rows[sid].name.lower()))
    return {"based_on": len(result.items),
            "skills": [{"skill": {"id": sid, "name": rows[sid].name, "skill_type": rows[sid].skill_type},
                        "needed_by": needed[sid], "required_in": required.get(sid, 0)} for sid in order]}
