"""How far a send is, and a scheduler's call that does not count (task-127.5, ADR-213)."""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event, func, text

from app.approvals.db_models import PendingActionDB
from app.audit.db_models import AuditEventDB
from app.audience.db_models import AudienceGroupMemberDB
from app.auth import integrations as ints
from app.auth.permissions import SENDS_EXECUTE
from app.database import SessionLocal, engine
from app.delivery import queue
from app.delivery import service as delivery
from app.delivery.db_models import DeliveryExecutionDB, SendInstanceDB
from app.delivery.providers import mock as mock_module
from main import app
from tests import test_send_queue as queued
from tests.machine import machine
from tests.test_api_guard import signed_in
from tests.test_unattended_ceiling import _integration_of

api = TestClient(app, raise_server_exceptions=False)
db = queued.db
world = queued.world
planned = queued.planned
_accept, _statuses, _on_send = queued._accept, queued._statuses, queued._on_send


@pytest.fixture(autouse=True)
def batches_of_two(monkeypatch):
    monkeypatch.setattr(queue, "SEND_PORTION", 4)
    monkeypatch.setattr(mock_module.MockProvider, "batch_size", 2)


def _seen(send):
    """What the delivery page and the list say, read by somebody else."""
    with SessionLocal() as other:
        detail = delivery.send_instance_detail(other, send.id, brand_id=send.brand_id)
        listed = next(s for s in delivery.list_send_instances(other, brand_id=send.brand_id, limit=100).items
                      if s.id == send.id)
    of = lambda s: (s.status, s.sent_count, s.failed_count, s.excluded_count, s.left_count, s.execution_count)  # noqa: E731
    assert of(detail) == of(listed), "both screens say the same"
    return of(detail)


# --- counts while it runs ---------------------------------------------------------------

def test_a_running_send_says_how_far_it_is(db, planned, monkeypatch):
    send, _, _ = planned(6)
    assert _seen(send) == ("draft", 0, 0, 0, None, 6)
    _accept(db, send)
    seen = [_seen(send)]
    _on_send(monkeypatch, lambda n, _: seen.append(_seen(send)) if n in (1, 3, 5) else None)
    queue.work_off(send.id)
    assert seen == [("queued", 0, 0, 0, 6, 6), ("sending", 0, 0, 0, 6, 6),
                    ("sending", 2, 0, 0, 4, 6), ("sending", 4, 0, 0, 2, 6)]
    assert _seen(send) == ("sent", 6, 0, 0, None, 6)


def test_failed_uncertain_and_excluded_are_counted_as_at_the_end(db, planned):
    send, _, _ = planned(6)
    rows = db.query(DeliveryExecutionDB).filter_by(send_instance_id=send.id).order_by(DeliveryExecutionDB.id).all()
    for row, status in zip(rows, ["sent", "failed", "uncertain", "excluded", "sending", "created"]):
        row.status = status
        row.exclusion_reason = {"excluded": "consent: opted out", "uncertain": "provider outcome unknown: x"}.get(status)
    send.status = "stopping"
    db.commit()
    assert _seen(send) == ("stopping", 1, 2, 1, 2, 6)
    detail = delivery.send_instance_detail(db, send.id, brand_id=send.brand_id)
    assert detail.exclusions_by_stage == {"consent": 1}, "an uncertain one is not an exclusion"


def test_once_it_has_ended_the_stored_numbers_count(db, planned):
    """Retention may remove a person's rows later (ADR-209); the outcome stays."""
    send, _, _ = planned(3)
    delivery.send_send_instance(db, send.id, brand_id=send.brand_id)
    db.query(DeliveryExecutionDB).filter_by(send_instance_id=send.id).delete()
    db.commit()
    assert _seen(send) == ("sent", 3, 0, 0, None, 0)


def test_a_look_at_a_send_reads_no_row_per_person(db, planned):
    """It is looked at every three seconds while it runs, with a million people too."""
    send, _, _ = planned(12)
    _accept(db, send)
    fetched = []

    def count(cursor_owner, cursor, statement, *_):
        if "delivery_executions" in statement:
            fetched.append(cursor.rowcount)
    event.listen(engine, "after_cursor_execute", count)
    try:
        _seen(send)
    finally:
        event.remove(engine, "after_cursor_execute", count)
    assert fetched and max(fetched) < 12


# --- the scheduler's call ---------------------------------------------------------------

@pytest.fixture
def scheduled(db, planned):
    def make(people):
        send, *rest = planned(people or 1)
        if not people:
            db.query(AudienceGroupMemberDB).filter_by(group_id=send.audience_group_id).delete()
        send.status = "scheduled"
        send.scheduled_at = func.now() - text("interval '5 minutes'")
        db.commit()
        return send, *rest
    return make


def _sweep(headers):
    answer = api.post("/delivery/process-due", headers=headers)
    assert answer.status_code == 200, answer.text
    return answer.json()


def _held(db, send):
    db.expire_all()
    return db.query(PendingActionDB).filter_by(subject_type="send_instance", subject_id=send.id).all()


def test_the_scheduler_counts_nobody_and_the_worker_holds_what_is_too_large(db, world, scheduled, monkeypatch):
    small, large = scheduled(2)[0], scheduled(3)[0]
    counted = []
    real = delivery.recipients_now
    monkeypatch.setattr(delivery, "recipients_now", lambda *a: counted.append(a) or real(*a))
    with machine([SENDS_EXECUTE], small.brand_id) as headers:
        integration = _integration_of(db, headers)
        ints.set_unattended_ceiling(db, integration.id, 2)
        first = _sweep(headers)
        assert counted == []
        assert {small.id, large.id} <= set(first["send_instance_ids"]) and first["held_send_instance_ids"] == []
        queue.work_off(small.id)
        queue.work_off(large.id)
        [held] = _held(db, large)
        assert held.requested_by_id == integration.id
        assert held.payload["held_for_size"] == {"recipients": 3, "ceiling": 2}
        assert (small.status, large.status) == ("sent", "scheduled") and len(world["delivered"]) == 2
        # It waits for a person now; asking again starts and counts nothing.
        again = _sweep(headers)
        assert again["held_send_instance_ids"] == [large.id] and large.id not in again["send_instance_ids"]
        assert _held(db, large) and large.status == "scheduled"


@pytest.mark.parametrize("people", [0, 1])
def test_a_limit_of_zero_mails_nobody_without_a_person(db, world, scheduled, people):
    send = scheduled(people)[0]
    with machine([SENDS_EXECUTE], send.brand_id) as headers:
        for _ in range(2):      # an empty send too, however often it is asked (Codex doc-17)
            _sweep(headers)
            queue.work_off(send.id)
    [held] = _held(db, send)
    assert held.payload["held_for_size"] == {"recipients": people, "ceiling": 0}
    assert send.status == "scheduled" and world["delivered"] == []


@pytest.mark.parametrize("ceiling, status", [(0, "scheduled"), (2, "scheduled"), (3, "sent")])
def test_the_limit_holds_for_a_send_without_an_audience_group_too(db, world, scheduled, ceiling, status):
    """Its people are those planned: nothing is resolved again, and still counted."""
    send = scheduled(3)[0]
    send.audience_group_id = None
    db.commit()
    with machine([SENDS_EXECUTE], send.brand_id) as headers:
        ints.set_unattended_ceiling(db, _integration_of(db, headers).id, ceiling)
        _sweep(headers)
        queue.work_off(send.id)
    assert (len(_held(db, send)), send.status) == (0 if status == "sent" else 1, status)
    assert len(world["delivered"]) == (3 if status == "sent" else 0)


def _request(db, send, **other):
    row = PendingActionDB(**{"action_key": "send.fire_send_instance", "payload": {"send_instance_id": send.id},
                             "summary": "t", "requested_by_type": "integration", "subject_type": "send_instance",
                             "subject_id": send.id, "brand_id": send.brand_id, "status": "pending"} | other)
    db.add(row)
    db.commit()
    return row


@pytest.mark.parametrize("other", [{"status": "rejected", "decided_at": func.now(), "decided_by_type": "user"}, {"action_key": "something.else", "subject_type": "module"}])
def test_only_an_open_request_for_this_send_makes_it_wait(db, world, scheduled, other):
    """A decided one is history, and another kind of thing can have the same number."""
    send = scheduled(1)[0]
    row = _request(db, send, **other)
    try:
        with machine([SENDS_EXECUTE], send.brand_id) as headers:
            ints.set_unattended_ceiling(db, _integration_of(db, headers).id, 5)
            assert send.id in _sweep(headers)["send_instance_ids"]
    finally:
        db.delete(db.get(PendingActionDB, row.id))
        db.commit()


def test_a_person_running_what_is_due_is_not_held(db, world, scheduled):
    send = scheduled(3)[0]
    _request(db, send)      # nor by a request an integration left
    with signed_in(db) as (client, _token, csrf):
        done = client.post("/delivery/process-due", headers={"X-CSRF-Token": csrf}).json()
    queue.work_off(send.id)
    assert send.id in done["send_instance_ids"] and _statuses(db, send) == ["sent"] * 3


# --- approving --------------------------------------------------------------------------

def test_approving_answers_at_once_and_the_end_is_said_later(db, world, scheduled):
    send = scheduled(3)[0]
    with machine([SENDS_EXECUTE], send.brand_id) as headers:
        _sweep(headers)
        queue.work_off(send.id)
        [held] = _held(db, send)
        with signed_in(db) as (client, _token, csrf):
            decided = client.post(f"/approvals/{held.id}/approve", json={}, headers={"X-CSRF-Token": csrf})
            assert decided.status_code == 200, decided.text
            assert world["delivered"] == []
            assert "Accepted" in decided.json()["message"] and "Sent" not in decided.json()["message"]
            queue.work_off(send.id)
            assert "Sent: 3 delivered" in client.get(f"/approvals/{held.id}").text
    rows = db.query(AuditEventDB).filter(
        AuditEventDB.subject_type == "send_instance", AuditEventDB.subject_id == send.id,
        AuditEventDB.created_at >= send.created_at).order_by(AuditEventDB.id).all()
    assert [(r.action, r.actor_type) for r in rows][-2:] == [("send.fired", "user"), ("send.finished", "system")]
    assert rows[-1].detail["outcome"] == "sent"


def test_a_send_that_just_began_is_not_abandoned(db, planned):
    """Its people were planned days ago and none was handed over yet."""
    send, _, _ = planned(2)
    send.status = "sending"
    db.commit()
    db.query(DeliveryExecutionDB).filter_by(send_instance_id=send.id).update(
        {"updated_at": func.now() - text("interval '2 days'")}, synchronize_session=False)
    db.commit()
    detail = delivery.send_instance_detail(db, send.id, brand_id=send.brand_id)
    assert (detail.stranded, detail.last_activity_at) == (False, send.updated_at)


@pytest.mark.parametrize("before", ["failed", "excluded"])
def test_a_retry_counts_who_is_tried_again(db, world, scheduled, before):
    """Without an audience group too: they are mailed again, so they count
    against what an integration may send alone."""
    send = scheduled(3)[0]
    send.audience_group_id, send.status = None, "failed"
    rows = db.query(DeliveryExecutionDB).filter_by(send_instance_id=send.id)
    rows.update({"status": before, "exclusion_reason": "consent: no" if before == "excluded" else None})
    db.commit()
    assert delivery.recipients_now(db, send) == 3
    with machine([SENDS_EXECUTE], send.brand_id) as headers:
        ints.set_unattended_ceiling(db, _integration_of(db, headers).id, 2)
        answer = api.post(f"/delivery/send-instances/{send.id}/send", headers=headers)
    assert answer.json()["status"] == "pending_approval"
    [held] = _held(db, send)
    assert held.payload["held_for_size"] == {"recipients": 3, "ceiling": 2} and world["delivered"] == []
