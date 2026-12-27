"""Only a live approval holds a due send for a person (ADR-213)."""
from datetime import datetime, timedelta, timezone

from app.approvals.db_models import PendingActionDB
from app.auth import integrations as ints
from app.auth.permissions import SENDS_EXECUTE
from app.delivery import queue
from tests import test_send_progress as progress
from tests.machine import machine
from tests.test_unattended_ceiling import _integration_of

db, world, planned, scheduled = progress.db, progress.world, progress.planned, progress.scheduled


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
