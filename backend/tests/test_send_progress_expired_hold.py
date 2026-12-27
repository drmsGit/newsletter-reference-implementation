"""Only a live approval holds a due send for a person (ADR-213)."""
from datetime import datetime, timedelta, timezone

import pytest

from app.approvals.db_models import PendingActionDB
from app.auth import integrations as ints
from app.auth.permissions import SENDS_EXECUTE
from app.database import SessionLocal
from app.delivery import notices, queue
from app.delivery.db_models import SendInstanceDB
from tests import test_send_progress as progress
from tests.machine import machine
from tests.test_unattended_ceiling import _integration_of

db, world, planned, scheduled = progress.db, progress.world, progress.planned, progress.scheduled
PAST = datetime.now(timezone.utc) - timedelta(minutes=5)


def test_an_expired_request_does_not_hold_a_due_send_within_the_current_ceiling(db, world, scheduled):
    send, *_ = scheduled(1)
    expired = progress._request(db, send, expires_at=datetime.now(timezone.utc) - timedelta(minutes=5))
    request_id = expired.id

    try:
        with machine([SENDS_EXECUTE], send.brand_id) as headers:
            ints.set_unattended_ceiling(db, _integration_of(db, headers).id, 1)
            result = progress._sweep(headers)
            assert send.id not in result["held_send_instance_ids"]
            assert send.id in result["send_instance_ids"]
            queue.work_off(send.id)
        assert progress._statuses(db, send) == ["sent"]
        assert len(world["delivered"]) == 1
    finally:
        db.delete(db.get(PendingActionDB, request_id))
        db.commit()


@pytest.mark.parametrize("other", [{"expires_at": None}, {"status": "executing", "expires_at": PAST,
                                    "decided_at": PAST, "decided_by_type": "user"}])
def test_a_request_without_a_deadline_or_already_running_still_holds(db, world, scheduled, other):
    send, *_ = scheduled(1)
    request_id = progress._request(db, send, **other).id
    try:
        with machine([SENDS_EXECUTE], send.brand_id) as headers:
            ints.set_unattended_ceiling(db, _integration_of(db, headers).id, 1)
            assert send.id in progress._sweep(headers)["held_send_instance_ids"]
    finally:
        db.delete(db.get(PendingActionDB, request_id))
        db.commit()


def test_a_send_still_over_the_limit_asks_a_person_anew(db, world, scheduled, monkeypatch):
    """The expired request may not stand in the way of the new one, or the send
    would wait for an answer nobody can give any more."""
    send, *_ = scheduled(3)
    expired_id = progress._request(db, send, expires_at=PAST).id
    saved, note = [], notices.note

    def noting(*args, **kwargs):
        # What another worker would find if this one died here, before the
        # request is saved: a send under way, which it takes over (task-450).
        with SessionLocal() as other:
            saved.append(other.get(SendInstanceDB, send_id).status)
        return note(*args, **kwargs)
    send_id = send.id
    monkeypatch.setattr(notices, "note", noting)
    try:
        with machine([SENDS_EXECUTE], send.brand_id) as headers:
            ints.set_unattended_ceiling(db, _integration_of(db, headers).id, 1)
            progress._sweep(headers)
            queue.work_off(send.id)
            db.expire_all()
            assert saved == ["sending"]
            assert send.status == "scheduled" and world["delivered"] == []
            [new] = db.query(PendingActionDB).filter(
                PendingActionDB.subject_type == "send_instance", PendingActionDB.subject_id == send.id,
                PendingActionDB.status == "pending")
            assert new.id != expired_id and new.expires_at > datetime.now(timezone.utc)
            assert db.get(PendingActionDB, expired_id).status == "expired"
            # And that one holds it again.
            assert send.id in progress._sweep(headers)["held_send_instance_ids"]
    finally:
        db.query(PendingActionDB).filter(PendingActionDB.subject_type == "send_instance",
                                         PendingActionDB.subject_id == send.id).delete(synchronize_session=False)
        db.commit()
