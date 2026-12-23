"""Work registered with after_commit runs only once the transaction is committed (design §9.6)."""

from sqlalchemy import text

from app.db.session import SessionLocal, after_commit


def test_after_commit_runs_once_on_commit():
    calls = []
    with SessionLocal() as db:
        db.execute(text("SELECT 1"))  # a request always has an open transaction by then
        after_commit(db, lambda: calls.append("commit"))
        assert calls == []
        db.commit()
        db.execute(text("SELECT 1"))
        db.commit()  # the callback was consumed: nothing runs twice
    assert calls == ["commit"]


def test_rollback_drops_the_callback():
    calls = []
    with SessionLocal() as db:
        db.execute(text("SELECT 1"))
        after_commit(db, lambda: calls.append("commit"))
        db.rollback()
        db.execute(text("SELECT 1"))
        db.commit()
    assert calls == []


def test_savepoints_do_not_trigger_or_drop_the_callback():
    calls = []
    with SessionLocal() as db:
        db.execute(text("SELECT 1"))
        after_commit(db, lambda: calls.append("commit"))
        with db.begin_nested():
            db.execute(text("SELECT 1"))
        nested = db.begin_nested()
        nested.rollback()
        assert calls == []
        db.commit()
    assert calls == ["commit"]


def test_a_failing_callback_does_not_raise():
    with SessionLocal() as db:
        db.execute(text("SELECT 1"))
        after_commit(db, lambda: 1 / 0)
        db.commit()
