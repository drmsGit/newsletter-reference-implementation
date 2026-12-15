"""ADR-205 requires per-address records even if no subscription accepted a push."""

import pytest

from app.delivery.providers.base import SendResult
from tests.test_webpush_send import _app_token_only, _subscription
from tests.test_webpush_send import db as db
from tests.test_webpush_send import push_send as push_send
from tests.test_webpush_send import world as world


@pytest.mark.parametrize(
    ("second_uncertain", "execution_status", "second_outcome"),
    [(False, "failed", "failed"), (True, "uncertain", "uncertain")],
)
def test_preserves_each_address_result_when_no_push_was_accepted(
    db, world, push_send, second_uncertain, execution_status, second_outcome,
):
    person = world["person"]("push", picks=True)
    _app_token_only(db, person)
    laptop = _subscription(db, person, "laptop")
    phone = _subscription(db, person, "phone")

    _, executions = push_send([person], {
        laptop.value["token"]: SendResult(success=False, address_gone=True, message="HTTP 410"),
        phone.value["token"]: SendResult(success=False, uncertain=second_uncertain, message="no acceptance"),
    })

    execution = executions[person.id]
    assert execution.status == execution_status
    assert {row["address_id"]: row["outcome"] for row in (execution.delivery_record or {}).get("addresses", [])} == {
        laptop.id: "gone", phone.id: second_outcome,
    }


def test_a_devices_only_record_credits_no_content(db, world, push_send):
    """A record that only lists device outcomes says nothing about what was
    carried (task-431): asking it which content was sent answers None, and
    never looks up a snapshot it does not name."""
    import warnings

    from app.delivery.service import sent_content_ids

    person = world["person"]("push", picks=True)
    _app_token_only(db, person)
    laptop = _subscription(db, person, "laptop")

    _, executions = push_send([person], {
        laptop.value["token"]: SendResult(success=False, message="HTTP 500"),
    })

    execution = executions[person.id]
    assert execution.status == "failed"
    assert execution.delivery_record == {"addresses": [{
        "address_id": laptop.id, "outcome": "failed", "provider_message_id": None, "message": "HTTP 500",
    }]}
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        assert sent_content_ids(db, execution) is None
