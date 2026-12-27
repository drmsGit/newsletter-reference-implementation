"""A send that waited long asks again who may still be mailed (task-461, ADR-213
addendum 2026-12-27)."""
from types import SimpleNamespace

import pytest

from app.database import SessionLocal
from app.delivery import handover, pace, queue
from app.delivery import service as delivery
from app.delivery.providers import mock as mock_module
from app.delivery.providers.base import BatchAnswer, DeliveryProvider, SendResult
from app.delivery.db_models import DeliveryExecutionDB
from app.recipients.consent import record_consent
from app.recipients.db_models import AddressabilityDB
from app.settings import service as settings
from tests import test_batch_handover as batches
from tests import test_send_speed as speeds
from tests import test_webpush_send as webpush

db, world, planned, as_it_was = speeds.db, speeds.world, speeds.planned, speeds.as_it_was
push_send = webpush.push_send
SLOW_DOWN, UNCLEAR, INVALID = BatchAnswer.SLOW_DOWN, BatchAnswer.UNCLEAR, BatchAnswer.INVALID


@pytest.fixture
def clock(monkeypatch):
    now = SimpleNamespace(seconds=1000.0)
    fake = SimpleNamespace(monotonic=lambda: now.seconds,
                           sleep=lambda s: setattr(now, "seconds", now.seconds + s))
    monkeypatch.setattr(delivery, "time", fake)
    monkeypatch.setattr(handover, "time", fake)
    monkeypatch.setattr(queue, "SEND_PORTION", 6)
    return now


def _opt_out(brand_id, person_id, channel="email"):
    with SessionLocal() as other:
        record_consent(other, person_id, "opted_out", brand_id, channel=channel, purpose="marketing", source="test")
        other.commit()


def _go(db, send):
    delivery.send_send_instance(db, send.id, brand_id=send.brand_id)


@pytest.fixture
def answers(monkeypatch):
    """`answers(first, second, …)`: what the provider says to each batch call,
    then it accepts. An answer may be a function to run first. Returns the calls."""
    monkeypatch.setattr(mock_module.MockProvider, "batch_size", 3)
    monkeypatch.setattr(mock_module.MockProvider, "repeat_is_safe", True)
    real = mock_module.MockProvider.send_batch

    def script(*steps):
        calls = []

        def send_batch(self, mails, key):
            calls.append(([m.address["email"] for m in mails], key))
            if len(calls) > len(steps):
                return real(self, mails, key)
            act, answer = steps[len(calls) - 1]
            if act:
                act()
            return answer
        monkeypatch.setattr(mock_module.MockProvider, "send_batch", send_batch)
        return calls
    return script


def _too_fast(seconds=120):
    return BatchAnswer(outcome=SLOW_DOWN, wait_seconds=seconds)


@pytest.mark.parametrize("why", ["speed lowered", "other workers took their turns"])
def test_waiting_for_a_turn(db, world, planned, clock, monkeypatch, why):
    settings.save_send_speed(db, 60)
    send, people, _ = planned(3)
    late, brand, turns = people[0].id, send.brand_id, []

    def wait(db_, mails, speed, given_up):
        turns.append(mails)
        if len(turns) == 1:
            clock.seconds += 6000 if why == "speed lowered" else 180
            _opt_out(brand, late)
        return pace.TURN
    monkeypatch.setattr(pace, "wait_for_turn", wait)
    _go(db, send)
    assert speeds._statuses(db, send) == ["excluded", "sent", "sent"]


def test_after_too_fast_the_others_still_go(db, world, planned, clock, answers, caplog):
    send, people, _ = planned(3)
    late, brand = people[1].id, send.brand_id
    calls = answers((lambda: _opt_out(brand, late), _too_fast()))
    _go(db, send)
    assert speeds._statuses(db, send) == ["sent", "excluded", "sent"]
    reason = db.query(DeliveryExecutionDB).filter_by(send_instance_id=send.id, recipient_id=late).one().exclusion_reason
    assert reason.startswith("consent: ")
    assert [len(to) for to, _ in calls] == [3, 2]
    assert calls[0][1] != calls[1][1], "another call, so not the key of the first"
    assert "taking over" not in caplog.text, "given back, not left lying as by a stop"


def test_a_long_wait_counts_for_the_next_call_too(db, world, planned, clock, answers):
    send, people, _ = planned(6)
    late, brand = people[4].id, send.brand_id
    answers((lambda: _opt_out(brand, late), _too_fast()))
    _go(db, send)
    assert speeds._statuses(db, send) == ["sent"] * 4 + ["excluded", "sent"]


def test_after_too_fast_a_changed_address_is_checked_first(db, world, planned, clock, answers):
    send, people, _ = planned(3)
    taken = speeds.queued._address(db, people[0])
    moving = db.query(AddressabilityDB).filter_by(recipient_id=people[1].id).one().id

    def move():
        with SessionLocal() as other:
            other.get(AddressabilityDB, moving).value = {"email": taken}
            other.commit()
    answers((move, _too_fast()))
    _go(db, send)
    assert speeds._statuses(db, send) == ["sent", "excluded", "sent"]
    assert [a["email"] for a in world["delivered"]].count(taken) == 1


def test_after_too_fast_a_corrected_address_gets_the_mail(db, world, planned, clock, answers):
    send, people, _ = planned(3)
    row = db.query(AddressabilityDB).filter_by(recipient_id=people[1].id).one()
    moving, before = row.id, row.value["email"]

    def correct():
        with SessionLocal() as other:
            other.get(AddressabilityDB, moving).value = {"email": "corrected-461@example.invalid"}
            other.commit()
    answers((correct, _too_fast()))
    _go(db, send)
    inboxes = [a["email"] for a in world["delivered"]]
    assert speeds._statuses(db, send) == ["sent"] * 3
    assert inboxes.count("corrected-461@example.invalid") == 1 and before not in inboxes


def test_a_short_wait_asks_nothing_and_keeps_the_call(db, world, planned, clock, answers, monkeypatch):
    send, _, _ = planned(3)
    checks, real = [], delivery.run_exclusion_stack
    monkeypatch.setattr(delivery, "run_exclusion_stack", lambda *a, **k: (checks.append(1), real(*a, **k))[1])
    calls = answers((None, _too_fast(30)))
    _go(db, send)
    assert calls[0] == calls[1] and len(checks) == 1


def test_everyone_gone_during_the_wait_is_no_call_at_all(db, world, planned, clock, answers):
    send, people, _ = planned(3)
    ids, brand = [p.id for p in people], send.brand_id
    calls = answers((lambda: [_opt_out(brand, i) for i in ids], _too_fast()))
    _go(db, send)
    assert speeds._statuses(db, send) == ["excluded"] * 3 and len(calls) == 1


def test_a_provider_that_never_has_time_still_ends_after_five_minutes(db, world, planned, clock, answers):
    """The new check does not start the five minutes again."""
    send, people, _ = planned(3)
    late, brand = people[1].id, send.brand_id
    calls = answers((lambda: _opt_out(brand, late), _too_fast()), *[(None, _too_fast())] * 5)
    _go(db, send)
    assert speeds._statuses(db, send)[::2] == ["failed", "failed"]
    assert [len(to) for to, _ in calls][:3] == [3, 2, 2]


def test_a_repeat_after_a_lost_answer_stays_the_same_call(db, world, planned, clock, answers):
    """The first call may have been accepted, so nobody is taken out of it."""
    send, people, _ = planned(3)
    late, brand = people[1].id, send.brand_id
    calls = answers((lambda: _opt_out(brand, late), BatchAnswer(outcome=UNCLEAR)), (None, _too_fast()))
    _go(db, send)
    assert calls[0] == calls[1] == calls[2]
    assert speeds._statuses(db, send) == ["sent"] * 3


def test_one_by_one_asks_again_too(db, world, planned, clock, answers, monkeypatch):
    """A refused batch goes out one by one, and each of them can wait."""
    send, people, _ = planned(3)
    late, brand = people[2].id, send.brand_id
    answers((None, BatchAnswer(outcome=INVALID)))
    real, told = mock_module.MockProvider.send, []

    def send_one(self, address, artifact):
        if not told:
            told.append(1)
            _opt_out(brand, late)
            return SendResult(success=False, wait_seconds=120, message="too fast")
        return real(self, address, artifact)
    monkeypatch.setattr(mock_module.MockProvider, "send", send_one)
    _go(db, send)
    assert speeds._statuses(db, send) == ["sent", "sent", "excluded"] and len(world["delivered"]) == 2


def test_one_by_one_after_somebody_was_left_out_asks_about_the_right_person(clock):
    """The positions are those of all the mails, not of the ones still going."""
    provider = batches.Provider(_too_fast(), BatchAnswer(outcome=INVALID))
    asked = []

    def still(position):
        asked.append(position)
        return position != 0
    results = handover.hand_over(provider, batches._mails(3), still=still)
    assert asked == [0, 1, 2, 1, 2]
    assert results[0] is None and all(r.success for r in results[1:])


def test_a_provider_without_batches_is_asked_about_as_well(clock):
    class OneByOne(DeliveryProvider):
        name = "alone"

        def send(self, address, artifact):
            return SendResult(success=True)
    results = handover.hand_over(OneByOne(), batches._mails(2), still=lambda position: position == 1)
    assert results[0] is None and results[1].success


# --- several devices ---------------------------------------------------------------------

@pytest.mark.parametrize("slow, status, told", [(1, "excluded", 0), (2, "sent", 1)])
def test_a_person_with_several_devices(db, world, push_send, clock, monkeypatch, slow, status, told):
    """Opted out before the first device was reached: nothing goes. After it:
    the other device gets nothing, and what the first got is recorded."""
    ben = world["person"]("push", picks=True)
    webpush._app_token_only(db, ben)
    for name in ("laptop", "phone"):
        webpush._subscription(db, ben, name)
    person, brand, real, tries = ben.id, world["brand"].id, webpush.FakeWebPush.send, []

    def send(self, address, artifact):
        tries.append(1)
        if len(tries) == slow:
            _opt_out(brand, person, "push")
            return SendResult(success=False, wait_seconds=120, message="too fast")
        return real(self, address, artifact)
    monkeypatch.setattr(webpush.FakeWebPush, "send", send)
    provider, rows = push_send([ben])
    assert rows[person].status == status and len(provider.handed) == told
    assert len((rows[person].delivery_record or {}).get("addresses", [])) == told
