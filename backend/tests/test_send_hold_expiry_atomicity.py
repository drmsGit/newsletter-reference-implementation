"""A due send and its new hold become visible together (ADR-142 and ADR-213)."""
from datetime import datetime, timedelta, timezone

from app.approvals.actions import send_fire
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


def test_a_request_expiring_during_the_hold_does_not_commit_the_send_early(db, world, scheduled, monkeypatch):
    send, *_ = scheduled(3)
    send_id = send.id
    observed_statuses = []

    with machine([SENDS_EXECUTE], send.brand_id) as headers:
        ints.set_unattended_ceiling(db, _integration_of(db, headers).id, 1)
        assert send_id in progress._sweep(headers)["send_instance_ids"]
        deadline = datetime.now(timezone.utc) + timedelta(days=1)
        prior_id = progress._request(db, send, expires_at=deadline).id

        hold, note = send_fire.hold_for_size, notices.note

        def expire_before_the_new_request(*args, **kwargs):
            with SessionLocal() as other:
                other.get(PendingActionDB, prior_id).expires_at = datetime.now(timezone.utc) - timedelta(minutes=5)
                other.commit()
            return hold(*args, **kwargs)

        def observe_before_notice(db, event, send_instance_id, *args, **kwargs):
            if event == notices.WAITING and send_instance_id == send_id:
                with SessionLocal() as other:
                    observed_statuses.append(other.get(SendInstanceDB, send_id).status)
            return note(db, event, send_instance_id, *args, **kwargs)

        monkeypatch.setattr(send_fire, "hold_for_size", expire_before_the_new_request)
        monkeypatch.setattr(notices, "note", observe_before_notice)
        try:
            queue.work_off(send_id)
            db.expire_all()
            [replacement] = db.query(PendingActionDB).filter_by(
                subject_type="send_instance", subject_id=send_id, status="pending",
            ).all()
            assert replacement.id != prior_id
            assert db.get(PendingActionDB, prior_id).status == "expired"
            assert send.status == "scheduled" and world["delivered"] == []
            assert observed_statuses == ["sending"]
        finally:
            db.query(PendingActionDB).filter_by(subject_type="send_instance", subject_id=send_id).delete()
            db.commit()
