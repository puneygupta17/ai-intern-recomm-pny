"""Break test of 1 Jan 2027: H15 (list and detail score), L37 (vector key), L38 (TF-IDF, withdrawals)."""

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.models import InternshipEmbedding
from app.services import recommendation_service
from app.services.features import activity_events
from tests.conftest import TODAY
from tests.helpers import Factory, make_pdf, ok
from tests.api.test_engine import FakeEmbedder, fake_model, model_app  # noqa: F401  (fixture)


def test_detail_page_shows_the_same_match_as_the_list_h15(client, app, f):
    recruiter = f.recruiter()
    posts = [f.posting(recruiter if n < 2 else None, title=f"Backend Intern {n}") for n in range(8)]
    ids = [p["id"] for p in posts]
    # two other students saved postings 0 and 1 together, so the two count as similar
    for _ in range(2):
        other = f.student()
        for iid in ids[:2]:
            assert other.put(f"/internships/{iid}/save").status_code == 204
    me = f.student()
    for iid in [ids[0], *ids[3:7]]:
        assert me.put(f"/internships/{iid}/save").status_code == 204
    engine = app.state.engine
    engine.recommender.collaborative = None  # rebuilt by the next list request

    def listed() -> dict[int, int]:
        items = ok(me.get("/students/me/recommendations?n=20"))["items"]
        return {i["internship"]["id"]: i["score_percent"] for i in items}

    for iid in (ids[7], ids[1]):  # one without a collaborative signal, one with
        before = listed()[iid]  # a fresh list: opening the other posting changed the history
        detail = ok(me.get(f"/internships/{iid}"))  # records a view
        assert round(sum(detail["explanation"]["contributions"].values()) * 100) == before
        assert listed()[iid] == before  # viewing it did not change its own score


def test_tfidf_learns_words_from_new_postings_l38(client, app, f, db):
    engine = app.state.engine
    f.posting(title="Backend Developer Intern")
    f.posting(title="Zymurgy Intern")
    assert "zymurgy" not in engine.recommender.embedder._vec.vocabulary_
    engine._refit_tfidf(db)
    assert "zymurgy" in engine.recommender.embedder._vec.vocabulary_
    same = engine.recommender
    engine._refit_tfidf(db)  # nothing changed: nothing is rebuilt
    assert engine.recommender is same
    assert ok(f.student().get("/students/me/recommendations"))["items"]


def test_withdrawn_application_stops_counting_l38(f, db):
    posting = f.posting()
    s = f.student()
    ok(s.post("/students/me/resume", files={"file": ("cv.pdf", _resume(), "application/pdf")}), 201)
    application = ok(s.post(f"/internships/{posting['id']}/applications", json={}), 201)
    assert (s.id, posting["id"], "apply") in activity_events(db)[0]
    ok(s.post(f"/applications/{application['id']}/withdraw"))
    db.expire_all()
    for events in (activity_events(db)[0], activity_events(db, s.id)[0]):
        assert (s.id, posting["id"], "apply") not in events


def _resume() -> bytes:
    return make_pdf("Python and SQL developer")


def test_stored_vector_is_not_reused_for_another_model_l37(fake_model, db, monkeypatch):  # noqa: F811
    class OtherModel(FakeEmbedder):
        def __init__(self, model_name):
            super().__init__(model_name)
            self.model_name = "another-model"

    with TestClient(model_app()) as c:
        Factory(c, TODAY).posting()
    before = db.scalar(select(InternshipEmbedding.text_hash))
    monkeypatch.setattr(recommendation_service, "MiniLMEmbedder", OtherModel)
    with TestClient(model_app()):
        pass
    db.expire_all()
    assert db.scalar(select(InternshipEmbedding.text_hash)) != before
