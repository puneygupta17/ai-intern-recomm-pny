"""Engine start-up and the internship-vector cache (design §7.10, §4.5, NFR-19).

The normal test app uses the TF-IDF fallback, which keeps vectors in memory only. These tests stand a
small fake embedder in for MiniLM, so the persistence path (internship_embeddings) runs quickly; one
smoke test uses the real cached model.
"""

import hashlib
import os

import numpy as np
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, update

from app.core.config import get_settings
from app.core.deps import get_today
from app.main import create_app
from app.models import InternshipEmbedding
from app.services import recommendation_service
from tests.conftest import TODAY
from tests.helpers import Actor, Factory, ok


class FakeEmbedder:
    """Deterministic 16-d unit vectors from a hash of the text; counts how many texts it encodes."""

    calls = 0

    def __init__(self, model_name: str):
        self.name = "fake-minilm"

    def encode(self, texts):
        FakeEmbedder.calls += len(texts)
        out = []
        for t in texts:
            v = np.frombuffer(hashlib.sha256(t.encode()).digest()[:16], dtype=np.uint8).astype(np.float32) + 1
            out.append(v / np.linalg.norm(v))
        return np.array(out, dtype=np.float32)


def model_app():
    application = create_app(get_settings().model_copy(update={"embedder": "minilm"}))
    application.dependency_overrides[get_today] = lambda: TODAY
    return application


@pytest.fixture
def fake_model(monkeypatch):
    monkeypatch.setattr(recommendation_service, "MiniLMEmbedder", FakeEmbedder)
    FakeEmbedder.calls = 0
    return FakeEmbedder


def test_vectors_are_stored_on_approval_reused_at_start_and_refreshed_on_edit(fake_model, db):
    with TestClient(model_app()) as c:
        f = Factory(c, TODAY)
        assert ok(c.get("/api/v1/health"))["model"] == "minilm"
        r = f.recruiter()
        p = f.posting(r)
        row = db.scalar(select(InternshipEmbedding))
        assert row.internship_id == p["id"] and row.model_name == "fake-minilm" and len(row.vector) == 16 * 4
        first_hash = row.text_hash

    fake_model.calls = 0
    with TestClient(model_app()):  # restart: the stored vector is reused, nothing is re-embedded
        assert fake_model.calls == 0

    with TestClient(model_app()) as c:  # an edit to an open posting re-embeds it at once
        recruiter = Actor(c, r.token, r.user)
        ok(recruiter.patch(f"/recruiter/internships/{p['id']}", json={"title": "Platform Engineering Intern"}))
        db.expire_all()
        assert db.scalar(select(InternshipEmbedding.text_hash)) != first_hash


def test_stale_stored_vector_is_recomputed_at_start(fake_model, db):
    with TestClient(model_app()) as c:
        Factory(c, TODAY).posting()
    db.execute(update(InternshipEmbedding).values(text_hash="0" * 64))
    db.commit()
    fake_model.calls = 0
    with TestClient(model_app()):
        assert fake_model.calls == 1
    db.expire_all()
    assert db.scalar(select(InternshipEmbedding.text_hash)) != "0" * 64


def test_model_failure_falls_back_to_tfidf_nfr19(monkeypatch):
    def broken(model_name):
        raise OSError("model files missing")
    monkeypatch.setattr(recommendation_service, "MiniLMEmbedder", broken)
    with TestClient(model_app()) as c:
        f = Factory(c, TODAY)
        assert ok(c.get("/api/v1/health"))["model"] == "tfidf-fallback"
        s = f.student()
        f.posting()
        body = ok(s.get("/students/me/recommendations"))
        assert len(body["items"]) == 1 and "/tfidf/" in body["model_version"]


@pytest.mark.skipif(os.environ.get("IRS_SKIP_MODEL_TESTS") == "1", reason="real-model test disabled")
def test_real_minilm_model_smoke(monkeypatch):
    """The cached all-MiniLM-L6-v2 model end to end (offline)."""
    monkeypatch.setenv("HF_HUB_OFFLINE", "1")
    with TestClient(model_app()) as c:
        f = Factory(c, TODAY)
        assert ok(c.get("/api/v1/health"))["model"] == "minilm"
        s = f.student(skills=("Python", "SQL"), interests=(2,))
        backend = f.posting(title="Python Backend Intern", required=("Python", "SQL"))
        f.posting(title="Graphic Design Intern", category_id=1, required=("Communication",),
                  description="Design posters, social media creatives and brand illustrations for campaigns. " * 2)
        body = ok(s.get("/students/me/recommendations"))
        assert body["model_version"].startswith("hybrid-1.0/minilm/")
        assert body["items"][0]["internship"]["id"] == backend["id"]
        sem = [x["explanation"]["components"]["semantic"] for x in body["items"]]
        assert sem[0] > sem[1]
