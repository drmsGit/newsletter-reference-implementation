"""A finished pair of Web Push subscriptions must have only one holder."""

from concurrent.futures import ThreadPoolExecutor
from queue import Queue
from time import monotonic, sleep

from sqlalchemy import text

from app.auth.service import ensure_default_brand
from app.database import SessionLocal
from app.recipients.push import subscribe
from tests import test_push_intake as fixtures


db = fixtures.db


def test_overlapping_signups_leave_the_browser_with_the_later_yes(db):
    earlier, later = fixtures._person(db), fixtures._person(db)
    brand_id = ensure_default_brand(db).id
    browser = fixtures._subscription()
    requests = [(earlier.external_id, fixtures.T0),
                (later.external_id, fixtures.T0.replace(minute=5))]
    db.commit()

    connection_pids = Queue()

    def sign_up(external_id, accepted_at):
        with SessionLocal() as session:
            session.execute(text("SET LOCAL statement_timeout = '15s'"))
            connection_pids.put(session.scalar(text("SELECT pg_backend_pid()")))
            subscribe(
                session,
                brand_id,
                external_id=external_id,
                email=None,
                endpoint=browser["endpoint"],
                p256dh=browser["keys"]["p256dh"],
                auth=browser["keys"]["auth"],
                consent_wording="2026-12-v1",
                accepted_at=accepted_at,
                actor=None,
            )

    with ThreadPoolExecutor(max_workers=2) as pool:
        with SessionLocal.begin() as gate:
            # Let both requests start, but hold their address writes until
            # both are waiting. A serialized request may wait on the other.
            gate.execute(text("LOCK TABLE recipient_addresses IN SHARE MODE"))
            results = [pool.submit(sign_up, *request) for request in requests]
            pids = [connection_pids.get(timeout=5) for _ in results]
            deadline = monotonic() + 8
            waiting = text("SELECT cardinality(pg_blocking_pids(:pid)) > 0")
            while not all(gate.scalar(waiting, {"pid": pid}) for pid in pids):
                for result in results:
                    if result.done():
                        result.result()
                assert monotonic() < deadline, "both subscriptions must overlap before the gate opens"
                sleep(0.02)

        for result in results:
            result.result(timeout=15)

    assert fixtures._states(db, earlier, later) == [["invalid"], ["active"]]
