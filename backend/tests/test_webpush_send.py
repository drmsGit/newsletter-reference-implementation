"""A push send through a Web Push provider, end to end through the send loop
(ADR-205 points 3 to 5, task-427).

The adapter itself is tested without a database in `test_webpush.py`. These
tests swap it for a fake with the same declarations — channel `push`, platform
`webpush` — that answers per subscription, and check what the send loop does
with the answers: every live subscription gets the push, a gone one is marked
expired and never the person, and an address the provider cannot carry is
unaddressable rather than handed over.
"""
import uuid

import pytest

from app.delivery.db_models import DeliveryExecutionDB, SendInstanceDB
from app.delivery.providers.base import SendResult
from app.delivery.providers.webpush import WebPushProvider
from app.delivery.service import send_send_instance
from app.recipients.consent import PROVIDER_SOURCE
from app.recipients.db_models import AddressabilityDB, ConsentEventDB
from app.snapshots.service import create_snapshot_for_variant
from tests import test_render_skip as _render_skip

db = _render_skip.db
world = _render_skip.world


class FakeWebPush(WebPushProvider):
    """Declares what the real adapter declares; answers from a script."""

    def __init__(self, answers: dict[str, SendResult]):
        super().__init__(private_key="unused", subject="mailto:unused@example.invalid")
        self.answers = answers
        self.handed: list[tuple[dict, str | None]] = []

    def send(self, address, artifact):
        self.handed.append((address, artifact.idempotency_key))
        return self.answers.get(address["token"], SendResult(success=True, provider_message_id=f"pm-{uuid.uuid4().hex}"))


def _subscription(db, person, name):
    row = AddressabilityDB(recipient_id=person.id, channel="push", status="active",
                           value={"token": f"https://push.example.invalid/{name}-{uuid.uuid4().hex[:6]}",
                                  "platform": "webpush", "p256dh": "key", "auth": "secret"})
    db.add(row)
    db.commit()
    return row


def _app_token_only(db, person):
    """The `world` fixture's push person has one token row; make it an APNs
    token, the kind a browser push service cannot deliver."""
    row = db.query(AddressabilityDB).filter_by(recipient_id=person.id, channel="push").one()
    row.value = {"token": row.value["token"], "platform": "apns"}
    db.commit()
    return row


@pytest.fixture
def push_send(db, world, monkeypatch):
    """Send a push variant to some people through a scripted Web Push provider."""

    def run(people, answers=None):
        provider = FakeWebPush(answers or {})
        monkeypatch.setattr("app.delivery.service.get_provider", lambda *a, **k: provider)
        variant = world["variant"]("push")
        snapshot = create_snapshot_for_variant(db, variant.id, brand_id=world["brand"].id)
        world["made"]["snapshots"].append(snapshot.id)
        send = SendInstanceDB(snapshot_id=snapshot.id, brand_id=world["brand"].id, name="webpush-send",
                              status="draft", provider="webpush")
        db.add(send); db.flush()
        world["made"]["sends"].append(send.id)
        for person in people:
            db.add(DeliveryExecutionDB(send_instance_id=send.id, recipient_id=person.id, status="created",
                                       provider="webpush", channel="push", purpose="marketing"))
        db.commit()
        send_send_instance(db, send.id, brand_id=world["brand"].id)
        db.expire_all()
        rows = {r.recipient_id: r for r in db.query(DeliveryExecutionDB).filter_by(send_instance_id=send.id)}
        return provider, rows

    return run


def test_every_live_subscription_gets_the_push(db, world, push_send):
    person = world["person"]("push", picks=True)
    _app_token_only(db, person)
    laptop, phone = _subscription(db, person, "laptop"), _subscription(db, person, "phone")

    provider, rows = push_send([person])

    assert {address["token"] for address, _ in provider.handed} == {laptop.value["token"], phone.value["token"]}
    # One idempotency key per address: each is its own delivery.
    keys = [key for _, key in provider.handed]
    assert sorted(key.rsplit("-address-", 1)[1] for key in keys) == sorted([str(laptop.id), str(phone.id)])
    execution = rows[person.id]
    assert execution.status == "sent"
    recorded = {entry["address_id"]: entry["outcome"] for entry in execution.delivery_record["addresses"]}
    assert recorded == {laptop.id: "sent", phone.id: "sent"}


def test_a_gone_subscription_is_expired_and_the_person_is_not_suppressed(db, world, push_send):
    person = world["person"]("push", picks=True)
    _app_token_only(db, person)
    laptop, phone = _subscription(db, person, "laptop"), _subscription(db, person, "phone")

    _, rows = push_send([person], {laptop.value["token"]: SendResult(success=False, address_gone=True,
                                                                      message="HTTP 410")})

    assert rows[person.id].status == "sent", "the phone took it"
    db.refresh(laptop); db.refresh(phone)
    assert (laptop.status, phone.status) == ("expired", "active")
    assert db.query(ConsentEventDB).filter_by(recipient_id=person.id, source=PROVIDER_SOURCE).count() == 0, (
        "a dead browser must not opt the person out of push (ADR-205 point 5)")


def test_with_every_subscription_gone_the_next_send_finds_no_address(db, world, push_send):
    person = world["person"]("push", picks=True)
    _app_token_only(db, person)
    laptop = _subscription(db, person, "laptop")

    _, rows = push_send([person], {laptop.value["token"]: SendResult(success=False, address_gone=True,
                                                                      message="HTTP 404")})
    assert rows[person.id].status == "failed"

    provider, rows = push_send([person])
    assert provider.handed == []
    assert rows[person.id].status == "excluded"
    assert "no active push address this provider can carry" in rows[person.id].exclusion_reason


def test_an_app_token_is_never_handed_to_web_push(db, world, push_send):
    person = world["person"]("push", picks=True)
    _app_token_only(db, person)

    provider, rows = push_send([person])

    assert provider.handed == []
    assert rows[person.id].status == "excluded"
    assert rows[person.id].exclusion_reason == (
        "addressability: no active push address this provider can carry (webpush)")


def test_uncertain_on_one_and_failed_on_the_other_is_uncertain(db, world, push_send):
    """Nobody accepted it, but it may have arrived: never resent (task-318)."""
    person = world["person"]("push", picks=True)
    _app_token_only(db, person)
    laptop, phone = _subscription(db, person, "laptop"), _subscription(db, person, "phone")

    _, rows = push_send([person], {
        laptop.value["token"]: SendResult(success=False, uncertain=True, message="outcome unknown"),
        phone.value["token"]: SendResult(success=False, message="HTTP 500: the push service refused for now"),
    })

    assert rows[person.id].status == "uncertain"
    db.refresh(laptop); db.refresh(phone)
    assert (laptop.status, phone.status) == ("active", "active")


def test_an_email_send_still_makes_one_call_with_the_execution_key(db, world, monkeypatch):
    """Pick-one channels are unchanged: one address, the key Resend dedupes on."""
    handed = []
    from app.delivery.providers import mock as mock_module

    original = mock_module.MockProvider.send

    def capture(self, address, artifact):
        handed.append((address, artifact.idempotency_key))
        return original(self, address, artifact)

    monkeypatch.setattr(mock_module.MockProvider, "send", capture)
    person = world["person"](picks=True)
    _, rows = world["send"](world["variant"](), [person])

    assert rows[person.id] == ("sent", None)
    [(address, key)] = handed
    assert set(address) == {"email"} and "-address-" not in key


def test_people_with_several_addresses_go_one_at_a_time_whatever_the_provider_takes(db, world, monkeypatch):
    """The mock takes batches, but one person's outcome here is several answers (task-127.3)."""
    from app.delivery.providers import mock as mock_module

    anna, ben = world["person"]("push", picks=True), world["person"]("push", picks=True)
    _subscription(db, anna, "laptop")
    handed, batches = [], []
    original = mock_module.MockProvider.send
    monkeypatch.setattr(mock_module.MockProvider, "send", lambda self, address, artifact: (
        handed.append(artifact.idempotency_key), original(self, address, artifact))[1])
    monkeypatch.setattr(mock_module.MockProvider, "send_batch", lambda self, mails, key: batches.append(mails))
    _, rows = world["send"](world["variant"]("push"), [anna, ben])
    assert {rows[anna.id][0], rows[ben.id][0]} == {"sent"} and batches == []
    assert len(handed) == len(set(handed)) == 3
