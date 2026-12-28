"""A batch the provider refused goes out one by one, and a crash meanwhile
leaves at most one person uncertain (task-462, ADR-213 addendum 2026-12-27)."""
import pytest

from app.delivery import handover, pace, queue
from app.delivery import service as delivery
from app.delivery.db_models import DeliveryExecutionDB
from app.delivery.providers import mock as mock_module
from app.delivery.providers.base import BatchAnswer, SendResult
from tests import test_batch_handover as batches
from tests import test_send_queue as sends

db, world, planned = sends.db, sends.world, sends.planned


class Died(BaseException):
    """Not an Exception, so nothing on the way tidies up, as in a real crash."""


@pytest.fixture
def refused(monkeypatch):
    """Batches of five are refused; `act(n, statuses)` runs before the n-th
    single mail with everybody's saved status, and may answer it itself."""
    monkeypatch.setattr(queue, "SEND_PORTION", 5)
    monkeypatch.setattr(mock_module.MockProvider, "batch_size", 5)
    monkeypatch.setattr(mock_module.MockProvider, "send_batch",
                        lambda self, mails, key: BatchAnswer(outcome=BatchAnswer.INVALID, message="one is bad"))
    real, tries = mock_module.MockProvider.send, []

    def script(act):
        def send(self, address, artifact):
            tries.append(address["email"])
            return act(len(tries)) or real(self, address, artifact)
        monkeypatch.setattr(mock_module.MockProvider, "send", send)
        return tries
    return script


def _saved(send_id):
    """As another process sees it: only what was committed."""
    with sends.SessionLocal() as other:
        return [e.status for e in other.query(DeliveryExecutionDB).filter_by(send_instance_id=send_id)
                .order_by(DeliveryExecutionDB.recipient_id)]


def _until_it_dies(db, send_id):
    with queue.worker_session() as own:
        worker = queue.Worker(own)
        worker.work_once(only=send_id)          # who is mailed, and the portions
        with pytest.raises(Died):
            worker.work_once(only=send_id)


def test_a_crash_leaves_one_person_uncertain_and_the_rest_are_mailed(db, world, planned, refused):
    send, _, _ = planned(5)
    send_id = send.id

    def act(n):
        if n == 3:
            raise Died
    tries = refused(act)
    sends._accept(db, send)
    _until_it_dies(db, send_id)
    assert _saved(send_id) == ["sent", "sent", "sending", "created", "created"]
    queue.work_off(send_id)
    assert sends._statuses(db, send) == ["sent", "sent", "uncertain", "sent", "sent"]
    assert len(world["delivered"]) == 4 and len(set(tries)) == len(tries) == 5, "nobody was tried twice"


def test_only_the_one_being_mailed_is_marked(db, world, planned, refused):
    send, _, _ = planned(5)
    send_id, seen = send.id, []
    refused(lambda n: seen.append(_saved(send_id)))
    delivery.send_send_instance(db, send_id, brand_id=send.brand_id)
    assert seen == [["sent"] * n + ["sending"] + ["created"] * (4 - n) for n in range(5)]
    assert sends._statuses(db, send) == ["sent"] * 5


def test_a_crash_right_after_a_result_keeps_it(db, world, planned, refused, monkeypatch):
    """Between two mails nobody is uncertain."""
    send, _, _ = planned(5)
    send_id, asked = send.id, []
    refused(lambda n: None)
    real = delivery._stop_asked

    def asks(db_, id_):
        asked.append(len(world["delivered"]))
        if len(world["delivered"]) == 2:
            raise Died
        return real(db_, id_)
    monkeypatch.setattr(delivery, "_stop_asked", asks)
    sends._accept(db, send)
    _until_it_dies(db, send_id)
    assert _saved(send_id) == ["sent", "sent", "created", "created", "created"]
    monkeypatch.setattr(delivery, "_stop_asked", real)
    queue.work_off(send_id)
    assert sends._statuses(db, send) == ["sent"] * 5 and len(world["delivered"]) == 5


def test_a_bad_mail_is_recorded_before_the_next_goes(db, world, planned, refused):
    send, _, _ = planned(5)
    send_id = send.id

    def act(n):
        if n == 2:
            return SendResult(success=False, message="not an address")
        if n == 4:
            raise Died
    refused(act)
    sends._accept(db, send)
    _until_it_dies(db, send_id)
    assert _saved(send_id) == ["sent", "failed", "sent", "sending", "created"]


def test_a_stop_between_two_mails_leaves_the_rest_for_the_next_worker(db, world, planned, refused):
    send, _, _ = planned(5)
    refused(lambda n: None)
    sends._accept(db, send)
    with queue.worker_session() as own:
        worker = queue.Worker(own, lambda: len(world["delivered"]) == 2)
        worker.work_once(only=send.id)
        with pytest.raises(delivery.Stopping):
            worker.work_once(only=send.id)
    assert _saved(send.id) == ["sent"] * 2 + ["created"] * 3
    queue.work_off(send.id)
    assert sends._statuses(db, send) == ["sent"] * 5 and len(world["delivered"]) == 5


def test_somebody_left_out_while_waiting_is_open_again_before_the_next_mail(db, world, planned, refused, monkeypatch):
    """Their mail was too fast, and then they opted out: certainly not mailed,
    so a crash during the next mail does not make them uncertain."""
    monkeypatch.setattr(pace, "LONGEST_TURN", 0)
    monkeypatch.setattr(handover.time, "sleep", lambda seconds: None)
    send, people, _ = planned(5)
    send_id, second = send.id, people[1].id

    def act(n):
        if n == 2:
            with sends.SessionLocal() as other:
                sends.record_consent(other, second, "opted_out", send.brand_id, channel="email",
                                     purpose="marketing", source="test")
                other.commit()
            return SendResult(success=False, wait_seconds=1, message="too fast")
        if n == 3:
            raise Died
    refused(act)
    sends._accept(db, send)
    _until_it_dies(db, send_id)
    assert _saved(send_id) == ["sent", "created", "sending", "created", "created"]
    queue.work_off(send_id)
    assert sends._statuses(db, send) == ["sent", "excluded", "uncertain", "sent", "sent"]


def test_after_somebody_was_left_out_the_right_person_is_told(monkeypatch):
    """The positions are those of all the mails, not of the ones still going."""
    monkeypatch.setattr(handover.time, "sleep", lambda seconds: None)
    provider = batches.Provider(BatchAnswer(outcome=BatchAnswer.SLOW_DOWN), BatchAnswer(outcome=BatchAnswer.INVALID))
    told = []
    handover.hand_over(provider, batches._mails(3), still=lambda position: position != 0,
                       alone=lambda position, *result: told.append((position, len(result))))
    assert told == [(1, 0), (1, 1), (2, 0), (2, 1)]
