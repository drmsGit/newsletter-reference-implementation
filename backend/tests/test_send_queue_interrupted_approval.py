"""A send must survive a worker exit while it is being held for approval."""

import pytest

from app.approvals import service as approvals
from app.approvals.db_models import PendingActionDB
from app.auth.permissions import SENDS_EXECUTE
from app.delivery import queue
from tests import test_send_queue as fixtures
from tests.machine import machine
from tests.test_unattended_ceiling import _integration_of


db = fixtures.db
world = fixtures.world
planned = fixtures.planned


def test_a_replacement_worker_holds_the_send_after_an_interrupted_approval(db, world, planned, monkeypatch):
    send, _, group = planned(2)
    send_id = send.id

    def exit_before_recording_approval(*args, **kwargs):
        raise SystemExit("worker stopped before recording approval")

    with machine([SENDS_EXECUTE], brand_id=send.brand_id) as headers:
        integration = _integration_of(db, headers)
        fixtures.ints.set_unattended_ceiling(db, integration.id, 2)
        response = fixtures.api.post(f"/delivery/send-instances/{send_id}/send", headers=headers)
        assert response.status_code == 202
        assert response.json() == {"status": "queued"}
        fixtures._joins(db, group, world["person"]())

        with monkeypatch.context() as interrupted:
            interrupted.setattr(approvals, "request_approval", exit_before_recording_approval)
            with queue.worker_session() as first_worker:
                with pytest.raises(SystemExit, match="before recording approval"):
                    queue.Worker(first_worker).work_once(only=send_id)

        queue.work_off(send_id)
        db.expire_all()
        assert world["delivered"] == []
        assert send.sent_count == 0
        [held] = db.query(PendingActionDB).filter_by(
            subject_type="send_instance", subject_id=send_id
        ).all()
        assert held.status == "pending"
        assert held.payload["held_for_size"] == {"recipients": 3, "ceiling": 2}


def test_a_send_with_an_open_request_still_goes_back_to_where_it_was(db, world, planned):
    """The second request is refused and rolls its transaction back, the
    send's status with it."""
    from app.approvals.actions.send_fire import hold_for_size

    send, _, group = planned(2)
    send_id, before = send.id, send.status
    with machine([SENDS_EXECUTE], brand_id=send.brand_id) as headers:
        integration = _integration_of(db, headers)
        fixtures.ints.set_unattended_ceiling(db, integration.id, 2)
        assert fixtures.api.post(f"/delivery/send-instances/{send_id}/send", headers=headers).status_code == 202
        hold_for_size(db, send_id, 3, 2, integration.id, send.brand_id)
        fixtures._joins(db, group, world["person"]())
        queue.work_off(send_id)
        db.expire_all()
        assert (send.status, send.queued_at) == (before, None)
        assert world["delivered"] == []
        assert db.query(PendingActionDB).filter_by(subject_type="send_instance", subject_id=send_id).count() == 1
