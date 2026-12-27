"""An address that changes while a send runs (task-460, ADR-213 addendum
2026-12-27): what goes out goes to the address that was checked for that
person, or the person is checked again."""
import threading

import pytest

from app.database import SessionLocal
from app.delivery import queue
from app.delivery import service as delivery
from app.delivery.db_models import DeliveryExecutionDB
from app.delivery.providers import mock as mock_module
from app.recipients.db_models import AddressabilityDB
from tests import test_render_skip as fixtures
from tests import test_send_queue as sends
from tests import test_webpush_send as webpush

db, world, planned = fixtures.db, fixtures.world, sends.planned
push_send = webpush.push_send


@pytest.fixture(autouse=True)
def one_mail_a_call(monkeypatch):
    """So that something can happen between two people of one portion."""
    monkeypatch.setattr("app.delivery.handover.MAILS_PER_CALL", 1)


def _change(address_id, **values):
    """Another session, as the CRM's sync or a browser would."""
    with SessionLocal() as other:
        row = other.get(AddressabilityDB, address_id)
        for name, value in values.items():
            setattr(row, name, value)
        other.commit()


def _row(db, person):
    return db.query(AddressabilityDB).filter_by(recipient_id=person.id).one()


def _inboxes(world):
    return [address["email"] for address in world["delivered"]]


def _outcomes(db, send):
    db.expire_all()
    return {e.recipient_id: (e.status, e.exclusion_reason)
            for e in db.query(DeliveryExecutionDB).filter_by(send_instance_id=send.id)}


def _go(db, send):
    delivery.send_send_instance(db, send.id, brand_id=send.brand_id)


@pytest.mark.parametrize("group", [1, 100])
def test_two_people_who_come_to_share_an_address_get_one_mail(db, world, planned, monkeypatch, group):
    """Before, that inbox also got the second person's own mail."""
    monkeypatch.setattr(delivery, "SEND_GROUP", group)
    send, (first, second, third), _ = planned(3)
    first_id, second_id, moving = first.id, second.id, _row(db, second).id
    sends._on_send(monkeypatch, lambda n, address: _change(moving, value={"email": address}) if n == 1 else None)
    _go(db, send)
    assert len(_inboxes(world)) == len(set(_inboxes(world))) == 2
    outcomes = _outcomes(db, send)
    assert outcomes[first_id][0] == outcomes[third.id][0] == "sent"
    assert outcomes[second_id] == (
        "excluded", f"addressability: duplicate email address, already covered by recipient {first_id}")


def test_a_corrected_address_gets_the_mail_once(db, world, planned, monkeypatch):
    send, (_, second, _), _ = planned(3)
    moving, before = _row(db, second).id, sends._address(db, second)
    sends._on_send(monkeypatch, lambda n, _: _change(moving, value={"email": "corrected-460@example.invalid"})
                   if n == 1 else None)
    _go(db, send)
    assert sends._statuses(db, send) == ["sent"] * 3
    assert _inboxes(world).count("corrected-460@example.invalid") == 1 and before not in _inboxes(world)


def test_an_address_gone_meanwhile_is_a_reason_and_no_mail(db, world, planned, monkeypatch):
    send, (_, second, _), _ = planned(3)
    going, second_id = _row(db, second).id, second.id
    sends._on_send(monkeypatch, lambda n, _: _change(going, status="invalid") if n == 1 else None)
    _go(db, send)
    assert len(_inboxes(world)) == 2
    assert _outcomes(db, send)[second_id] == ("excluded", "addressability: no active address on the email channel")


def test_the_rest_of_a_batch_goes_out_without_the_one_who_changed(db, world, planned, monkeypatch):
    """One call for everyone who can still be mailed, then only the other one
    is looked at again."""
    monkeypatch.setattr("app.delivery.handover.MAILS_PER_CALL", None)
    monkeypatch.setattr(queue, "SEND_PORTION", 3)
    send, (_, second, _), _ = planned(3)
    moving, calls = _row(db, second).id, []
    real, wait = mock_module.MockProvider.send_batch, delivery._hand_over_now

    def counted(self, mails, key):
        calls.append([m.address["email"] for m in mails])
        return real(self, mails, key)

    def changed_just_before(*args):
        if not calls:
            _change(moving, value={"email": "late-460@example.invalid"})
        return wait(*args)

    monkeypatch.setattr(mock_module.MockProvider, "send_batch", counted)
    monkeypatch.setattr(delivery, "_hand_over_now", changed_just_before)
    _go(db, send)
    assert [len(call) for call in calls] == [2, 1] and calls[1] == ["late-460@example.invalid"]
    assert sends._statuses(db, send) == ["sent"] * 3


def test_two_workers_and_an_address_that_moves_between_their_portions(db, world, planned, monkeypatch):
    """Somebody in one portion takes the address of somebody in the other."""
    monkeypatch.setattr(queue, "SEND_PORTION", 2)
    send, people, _ = planned(4)
    moving, target = _row(db, people[1]).id, sends._address(db, people[2])
    both, real = threading.Barrier(2, timeout=10), delivery._claim_addresses
    first_time = threading.local()

    def together(*args):
        real(*args)
        if not getattr(first_time, "done", False):
            first_time.done = True
            both.wait()         # both portions are checked and reserved
            if both.wait() == 0:
                _change(moving, value={"email": target})
            both.wait()

    monkeypatch.setattr(delivery, "_claim_addresses", together)
    sends._accept(db, send)
    send_id, errors = send.id, []
    with queue.worker_session() as own:
        queue.Worker(own).work_once(only=send_id)       # who is mailed, and the portions

    def work():
        try:
            with queue.worker_session() as own:
                queue.Worker(own).work_once(only=send_id)
        except Exception as error:
            errors.append(error)

    threads = [threading.Thread(target=work) for _ in range(2)]
    [t.start() for t in threads]
    [t.join(20) for t in threads]
    assert errors == []
    monkeypatch.setattr(delivery, "_claim_addresses", real)
    queue.work_off(send_id)
    assert _inboxes(world).count(target) == 1 and len(_inboxes(world)) == 3
    assert sorted(sends._statuses(db, send)) == ["excluded", "sent", "sent", "sent"]


# --- a browser that changes hands -------------------------------------------------------

def _two_with_browsers(db, world):
    people = [world["person"]("push", picks=True) for _ in range(2)]
    for person in people:
        webpush._app_token_only(db, person)
    return people


def _when_first_is_handed(monkeypatch, act):
    real, done = webpush.FakeWebPush.send, []

    def send(self, address, artifact):
        if not done:
            done.append(True)
            act()
        return real(self, address, artifact)
    monkeypatch.setattr(webpush.FakeWebPush, "send", send)


@pytest.mark.parametrize("status", ["invalid", "expired"])
def test_a_browser_no_longer_theirs_gets_nothing_and_their_phone_still_does(db, world, push_send, monkeypatch, status):
    """`invalid`: somebody else signed up in it. `expired`: turned off."""
    anna, ben = _two_with_browsers(db, world)
    webpush._subscription(db, anna, "anna")
    laptop, phone = webpush._subscription(db, ben, "laptop"), webpush._subscription(db, ben, "phone")
    laptop_id, laptop_token, phone_token, ben_id = laptop.id, laptop.value["token"], phone.value["token"], ben.id
    _when_first_is_handed(monkeypatch, lambda: _change(laptop_id, status=status))
    provider, rows = push_send([anna, ben])
    handed = [address["token"] for address, _ in provider.handed]
    assert laptop_token not in handed and handed.count(phone_token) == 1
    assert rows[ben_id].status == "sent"
    assert [a["outcome"] for a in rows[ben_id].delivery_record["addresses"]] == ["sent"]


def test_nobody_left_to_notify_is_recorded_with_the_reason(db, world, push_send, monkeypatch):
    anna, ben = _two_with_browsers(db, world)
    webpush._subscription(db, anna, "anna")
    laptop_id, ben_id = webpush._subscription(db, ben, "laptop").id, ben.id
    _when_first_is_handed(monkeypatch, lambda: _change(laptop_id, status="invalid"))
    _, rows = push_send([anna, ben])
    assert rows[ben_id].status == "excluded" and rows[ben_id].exclusion_reason.startswith("addressability: no active")


def test_renewed_keys_of_the_same_browser_are_used(db, world, push_send, monkeypatch):
    """The browser is still theirs, so nothing is checked again, but only the
    new keys can reach it."""
    anna, ben = _two_with_browsers(db, world)
    webpush._subscription(db, anna, "anna")
    laptop = webpush._subscription(db, ben, "laptop")
    laptop_id, renewed = laptop.id, {**laptop.value, "auth": "renewed"}
    checks, real = [], delivery._claim_addresses
    monkeypatch.setattr(delivery, "_claim_addresses", lambda *args: (checks.append(1), real(*args))[1])
    _when_first_is_handed(monkeypatch, lambda: _change(laptop_id, value=renewed))
    provider, _ = push_send([anna, ben])
    [address] = [a for a, _ in provider.handed if a["token"] == renewed["token"]]
    assert address["auth"] == "renewed" and len(checks) == 1
