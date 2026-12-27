"""Requests for one browser wait for each other; other browsers do not (task-459)."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from threading import Event, current_thread
from time import monotonic, sleep

import pytest
from sqlalchemy import text

from app.auth.service import ensure_default_brand
from app.database import SessionLocal
from app.recipients import push
from tests import test_push_intake as fixtures

db = fixtures.db


def _sign_up(brand_id, external_id, browser, accepted_at):
    with SessionLocal() as session:
        session.execute(text("SET LOCAL statement_timeout = '15s'"))
        push.subscribe(
            session, brand_id, external_id=external_id, email=None, endpoint=browser["endpoint"],
            p256dh=browser["keys"]["p256dh"], auth=browser["keys"]["auth"],
            consent_wording="2026-12-v1", accepted_at=accepted_at, actor=None,
        )


@pytest.fixture
def half_saved(monkeypatch):
    """Run a sign-up in a thread and stop it once it has decided who holds the
    browser, before it is saved. Leaving the block lets it finish."""
    real = push.one_at_a_time

    @contextmanager
    def run(*sign_up):
        decided, finish = Event(), Event()

        def pause(session, recipient_id):
            real(session, recipient_id)
            if current_thread().name.startswith("half-saved"):
                decided.set()
                assert finish.wait(20)

        monkeypatch.setattr(push, "one_at_a_time", pause)
        with ThreadPoolExecutor(1, thread_name_prefix="half-saved") as pool:
            saving = pool.submit(_sign_up, *sign_up)
            try:
                assert decided.wait(10), "the sign-up never got as far as saving"
                yield
            finally:
                finish.set()
            saving.result(timeout=15)

    return run


def test_turning_a_browser_off_during_a_sign_up_leaves_nobody_active(db, half_saved):
    anna, ben = fixtures._person(db), fixtures._person(db)
    brand_id = ensure_default_brand(db).id
    browser = fixtures._subscription()
    anna_id, ben_id = anna.external_id, ben.external_id
    db.commit()
    _sign_up(brand_id, anna_id, browser, fixtures.T0)

    pids = []

    def turn_off():
        with SessionLocal() as session:
            session.execute(text("SET LOCAL statement_timeout = '15s'"))
            pids.append(session.scalar(text("SELECT pg_backend_pid()")))
            push.unsubscribe(session, endpoint=browser["endpoint"])

    with ThreadPoolExecutor(1) as pool:
        with half_saved(brand_id, ben_id, browser, fixtures.T0.replace(minute=5)):
            turning_off = pool.submit(turn_off)
            deadline = monotonic() + 8
            with SessionLocal() as watch:
                while not (pids and watch.scalar(
                        text("SELECT cardinality(pg_blocking_pids(:pid)) > 0"), {"pid": pids[0]})):
                    assert monotonic() < deadline, "the unsubscribe must wait for the sign-up"
                    sleep(0.02)
        turning_off.result(timeout=15)

    assert fixtures._states(db, anna, ben) == [["invalid"], ["expired"]]


def test_a_sign_up_in_another_browser_does_not_wait(db, half_saved):
    anna, ben = fixtures._person(db), fixtures._person(db)
    brand_id = ensure_default_brand(db).id
    anna_id, ben_id = anna.external_id, ben.external_id
    first, second = fixtures._subscription(), fixtures._subscription()
    assert first["endpoint"] != second["endpoint"]
    db.commit()

    with half_saved(brand_id, anna_id, first, fixtures.T0), ThreadPoolExecutor(1) as pool:
        pool.submit(_sign_up, brand_id, ben_id, second, fixtures.T0).result(timeout=5)

    assert fixtures._states(db, anna, ben) == [["active"], ["active"]]
