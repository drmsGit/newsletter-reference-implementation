"""A late 410 must not expire a subscription renewed since hand-over (ADR-205)."""
from datetime import datetime, timezone

from app.database import SessionLocal
from app.delivery.providers.base import SendResult
from app.recipients import push
from tests import test_push_intake as intake
from tests import test_webpush_send as fixtures

db, world, push_send = fixtures.db, fixtures.world, fixtures.push_send


def test_a_gone_answer_for_the_old_subscription_leaves_its_renewal_active(db, world, push_send, monkeypatch):
    person = world["person"]("push", picks=True)
    fixtures._app_token_only(db, person)
    address = fixtures._subscription(db, person, "renewed")
    address_id, endpoint = address.id, address.value["token"]
    brand_id, external_id = world["brand"].id, person.external_id
    renewed = intake._subscription(endpoint)
    normal_send = fixtures.FakeWebPush.send
    replied = []

    def delayed_reply(provider, sent, artifact):
        normal = normal_send(provider, sent, artifact)
        if replied:
            return normal
        replied.append(sent)
        gone = SendResult(success=False, address_gone=True, message="HTTP 410")
        with SessionLocal() as browser:
            _, current, _, _ = push.subscribe(
                browser, brand_id, external_id=external_id, email=None, endpoint=endpoint,
                **renewed["keys"], consent_wording="v2", accepted_at=datetime.now(timezone.utc), actor=None,
            )
            assert current.id == address_id and current.status == "active"
        return gone

    monkeypatch.setattr(fixtures.FakeWebPush, "send", delayed_reply)
    _, before = push_send([person])

    assert before[person.id].status == "failed"
    assert before[person.id].delivery_record["addresses"][0]["outcome"] == "gone"
    db.refresh(address)
    assert address.value["p256dh"] == renewed["keys"]["p256dh"]
    assert address.status == "active"

    provider, after = push_send([person])
    assert [sent["p256dh"] for sent, _ in provider.handed] == [renewed["keys"]["p256dh"]]
    assert after[person.id].status == "sent"
