"""A long wait that loses one device leaves the others eligible (ADR-205, ADR-213)."""
from app.database import SessionLocal
from app.delivery.providers.base import SendResult
from app.recipients.db_models import AddressabilityDB
from tests import test_send_long_waits as waits
from tests import test_webpush_send as push

db, world, push_send, clock, as_it_was = waits.db, waits.world, waits.push_send, waits.clock, waits.as_it_was


def test_a_device_lost_while_waiting_does_not_skip_the_other_devices(db, world, push_send, clock, monkeypatch):
    person = world["person"]("push", picks=True)
    push._app_token_only(db, person)
    devices = [push._subscription(db, person, name) for name in ("laptop", "phone", "tablet")]
    address_ids = {row.value["token"]: row.id for row in devices}
    attempts = []
    real_send = push.FakeWebPush.send

    def send(provider, address, artifact):
        token = address["token"]
        attempts.append(token)
        if len(attempts) == 2:
            with SessionLocal() as browser:
                browser.get(AddressabilityDB, address_ids[token]).status = "expired"
                browser.commit()
            return SendResult(success=False, wait_seconds=120, message="too fast")
        return real_send(provider, address, artifact)

    monkeypatch.setattr(push.FakeWebPush, "send", send)
    provider, executions = push_send([person])

    expired = attempts[1]
    still_active = set(address_ids) - {expired}
    assert sorted(address["token"] for address, _ in provider.handed) == sorted(still_active)
    execution = executions[person.id]
    assert execution.status == "sent"
    assert {row["address_id"]: row["outcome"] for row in execution.delivery_record["addresses"]} == {
        address_ids[token]: "sent" for token in still_active
    }
