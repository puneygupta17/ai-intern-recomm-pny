"""File side effects run only after the transaction's outcome is known (design §9.6)."""

from sqlalchemy import text

from app.db.session import SessionLocal, after_commit, after_rollback


def test_after_commit_runs_only_on_commit():
    calls = []
    with SessionLocal() as db:
        db.execute(text("SELECT 1"))  # a request always has an open transaction by then
        after_commit(db, lambda: calls.append("commit"))
        after_rollback(db, lambda: calls.append("rollback"))
        db.commit()
    assert calls == ["commit"]


def test_after_rollback_runs_only_on_rollback():
    calls = []
    with SessionLocal() as db:
        db.execute(text("SELECT 1"))
        after_commit(db, lambda: calls.append("commit"))
        after_rollback(db, lambda: calls.append("rollback"))
        db.rollback()
        db.execute(text("SELECT 1"))
        db.commit()  # the callbacks were consumed: nothing runs twice
    assert calls == ["rollback"]


def test_savepoints_do_not_trigger_the_callbacks_early():
    calls = []
    with SessionLocal() as db:
        db.execute(text("SELECT 1"))
        after_commit(db, lambda: calls.append("commit"))
        after_rollback(db, lambda: calls.append("rollback"))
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
