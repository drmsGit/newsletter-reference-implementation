"""A confirmed rate-limit refusal can be resumed after a crash (ADR-213)."""
from types import SimpleNamespace

from app.delivery import handover, queue
from app.delivery.providers.base import SendResult
from tests import test_send_queue as sends
from tests import test_send_refused_batch as fixtures

db, world, planned, refused = fixtures.db, fixtures.world, fixtures.planned, fixtures.refused


def test_a_crash_while_waiting_after_a_single_refusal_leaves_that_mail_open(db, world, planned, refused, monkeypatch):
    send, _, _ = planned(5)
    send_id = send.id

    def answer(n):
        if n == 2:
            return SendResult(success=False, wait_seconds=60, message="too fast")
        return None

    def dies_during_wait(_seconds):
        raise fixtures.Died

    attempts = refused(answer)
    clock = handover.time
    monkeypatch.setattr(handover, "time", SimpleNamespace(sleep=dies_during_wait))
    sends._accept(db, send)
    fixtures._until_it_dies(db, send_id)

    assert fixtures._saved(send_id) == ["sent", "created", "created", "created", "created"]

    monkeypatch.setattr(handover, "time", clock)
    queue.work_off(send_id)
    assert sends._statuses(db, send) == ["sent"] * 5
    assert len(attempts) == 6 and attempts[1] == attempts[2]
    assert len(world["delivered"]) == 5
