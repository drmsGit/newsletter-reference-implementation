"""A CRM sync log counts changes from the consent state it follows (ADR-163)."""
from concurrent.futures import ThreadPoolExecutor
from queue import Queue
from time import monotonic, sleep

from sqlalchemy import text

from app.database import SessionLocal
from app.recipients.consent import record_consent
from app.recipients.db_models import ConsentSyncLogDB
from app.recipients.service import sync_consent_from_crm
from tests import test_consent_reasons as fixtures

db, person = fixtures.db, fixtures.person


def test_a_crm_confirmation_waiting_for_the_same_opt_out_counts_no_change(db, person):
    response, events = fixtures._sync(db, person, consent_status="opted_in")
    assert response.status_code == 200, response.text
    [initial] = events
    brand_id, recipient_id, external_id = initial.brand_id, person.id, person.external_id
    syncing_pid = Queue()

    def confirm():
        with SessionLocal() as syncing:
            syncing.execute(text("SET LOCAL lock_timeout = '10s'"))
            syncing_pid.put(syncing.execute(text("SELECT pg_backend_pid()")).scalar_one())
            sync_consent_from_crm(syncing, external_id, "opted_out", brand_id, purpose="marketing")

    with ThreadPoolExecutor(max_workers=1) as worker:
        with SessionLocal() as provider:
            record_consent(provider, recipient_id, "opted_out", brand_id, source="provider",
                           purpose="marketing", reason="bounced", commit=False)
            result = worker.submit(confirm)
            pid = syncing_pid.get(timeout=5)
            deadline = monotonic() + 5
            while not provider.execute(text("SELECT pg_blocking_pids(:pid)"), {"pid": pid}).scalar_one():
                assert not result.done() and monotonic() < deadline, "the CRM write never waited"
                sleep(0.02)
            provider.commit()
        result.result(timeout=5)

    logs = db.query(ConsentSyncLogDB).filter_by(recipient_id=recipient_id).order_by(ConsentSyncLogDB.id).all()
    assert [log.changes_applied for log in logs] == [1, 0]
