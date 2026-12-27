"""A person stops a send and continues it (ADR-213 point 8, task-127.4)."""
import threading
import uuid
from datetime import datetime, timedelta, timezone

import pytest

from app.approvals.db_models import PendingActionDB
from app.audience.db_models import AudienceGroupMemberDB
from app.audit.db_models import AuditEventDB
from app.auth import integrations as ints
from app.auth.db_models import RoleDB, RolePermissionDB
from app.auth.permissions import SENDS_EXECUTE, SENDS_PLAN, VIEW
from app.campaigns.db_models import VariantDB
from app.campaigns.monitoring import _variant_stage
from app.campaigns.results import campaign_results
from app.database import SessionLocal
from app.delivery import handover, notices, queue
from app.delivery import service as delivery
from app.delivery.db_models import DeliveryExecutionDB, SendNoticeDB, SendPortionDB
from app.delivery.providers import mock as mock_module
from app.delivery.providers.base import BatchAnswer, SendResult
from app.recipients.consent import record_consent
from app.snapshots.db_models import SnapshotDB
from tests import test_send_queue as queued
from tests.machine import machine
from tests.test_api_guard import signed_in
from tests.test_unattended_ceiling import _integration_of

db = queued.db
world = queued.world
planned = queued.planned
worker = queued.worker
_accept, _statuses, _on_send = queued._accept, queued._statuses, queued._on_send


@pytest.fixture(autouse=True)
def batches_of_two(monkeypatch):
    """Portions of four, two mails per call."""
    monkeypatch.setattr(queue, "SEND_PORTION", 4)
    monkeypatch.setattr(mock_module.MockProvider, "batch_size", 2)


def _stop(send):
    """As the route does it: another session, in the middle of whatever runs."""
    with SessionLocal() as other:
        return delivery.stop_send(other, send.id, brand_id=send.brand_id)


def _stop_during(monkeypatch, send, n):
    said = []
    _on_send(monkeypatch, lambda count, _: said.append(_stop(send)) if count == n else None)
    return said


def _state(db, send):
    db.expire_all()
    return send.status, send.sent_count, send.failed_count, send.excluded_count


@pytest.fixture
def planner(db):
    """A role that may prepare sends and not start them."""
    key = f"planner-{uuid.uuid4().hex[:8]}"
    role = RoleDB(key=key, name=key)
    db.add(role)
    db.flush()
    db.add_all(RolePermissionDB(role_id=role.id, permission=p) for p in (VIEW, SENDS_PLAN))
    db.commit()
    yield key
    db.rollback()
    db.query(RolePermissionDB).filter_by(role_id=role.id).delete()
    db.query(RoleDB).filter_by(id=role.id).delete()
    db.commit()


# --- stopping ---------------------------------------------------------------------------

def test_a_stopped_send_ends_after_the_batch_in_hand(db, world, planned, monkeypatch):
    send, _, _ = planned(10)
    _accept(db, send)
    said = _stop_during(monkeypatch, send, 3)
    queue.work_off(send.id)
    assert said == ["stopping"]
    assert _statuses(db, send) == ["sent"] * 4 + ["created"] * 6
    assert _state(db, send) == ("stopped", 4, 0, 0)
    assert send.outcome_reason == "Stopped by a person: 4 of 10 people were mailed, 6 are left."
    # The first portion was full when the stop came; none of the others begins.
    assert [p.status for p in db.query(SendPortionDB).filter_by(send_instance_id=send.id)
            .order_by(SendPortionDB.position)] == ["done", "dropped", "dropped"]
    assert db.query(SendNoticeDB).filter_by(send_instance_id=send.id).count() == 0, "it was meant"


@pytest.mark.usefixtures("one_mail_per_call")
def test_without_batches_it_ends_after_the_person_in_hand(db, planned, monkeypatch):
    send, _, _ = planned(4)
    _accept(db, send)
    _stop_during(monkeypatch, send, 2)
    queue.work_off(send.id)
    assert _statuses(db, send) == ["sent", "sent", "created", "created"]


def test_a_waiting_send_stops_at_once_and_mails_nobody(db, world, planned):
    send, _, _ = planned(3)
    _accept(db, send)
    assert _stop(send) == "stopped"
    queue.work_off(send.id)
    assert _state(db, send) == ("stopped", 0, 0, 0) and world["delivered"] == []


def test_a_running_send_no_worker_has_stops_at_once(db, world, planned):
    """No worker is needed to stop, also when they are all gone."""
    send, _, _ = planned(8)
    _accept(db, send)
    with queue.worker_session() as own:
        working = queue.Worker(own)
        working.work_once(only=send.id)
        working.work_once(only=send.id)
    assert _stop(send) == "stopped"
    assert _state(db, send)[:2] == ("stopped", 4)


def test_a_stop_while_the_audience_is_worked_out_mails_nobody(db, world, planned, monkeypatch):
    send, _, _ = planned(3)
    _accept(db, send)
    real = delivery.reconcile_executions_to_audience
    said = []

    def reconcile(own, instance):
        said.append(_stop(send))
        return real(own, instance)
    monkeypatch.setattr(delivery, "reconcile_executions_to_audience", reconcile)
    queue.work_off(send.id)
    assert said == ["stopping"] and _state(db, send)[0] == "stopped" and world["delivered"] == []


def test_a_stop_is_not_lost_when_the_send_is_begun_at_the_same_moment(db, world, planned):
    """The worker has read the send as waiting and holds it; the stop comes
    before it says that the send is under way."""
    send, _, _ = planned(2)
    _accept(db, send)
    with queue.worker_session() as own:
        assert queue._lock(own, queue.SEND_LOCK, send.id)
        own.commit()
        assert _stop(send) == "stopping"
        queue.Worker(own)._resolve_or_finish(send.id)
    assert _state(db, send)[0] == "stopped" and world["delivered"] == []


def test_a_stop_waits_for_the_moment_in_which_a_send_begins(db, world, planned, monkeypatch):
    """Between reading that it waits and saying that it runs, the row is held."""
    send, _, _ = planned(2)
    _accept(db, send)
    real, asked = queue.Worker._send, []

    def read(self, send_id, *, lock=False):
        found = real(self, send_id, lock=lock)
        if not asked:
            asked.append(threading.Thread(target=_stop, args=(send,)))
            asked[0].start()
            asked[0].join(0.5)
        return found
    monkeypatch.setattr(queue.Worker, "_send", read)
    queue.work_off(send.id)
    asked[0].join()
    assert _state(db, send)[0] == "stopped" and world["delivered"] == []


def test_a_worker_with_nothing_in_hand_leaves_the_end_to_the_others(db, planned, monkeypatch):
    send, _, _ = planned(4)
    _accept(db, send)
    seen = []

    def second_worker(count, _):
        if count == 1:
            _stop(send)
            with queue.worker_session() as own:
                seen.append(queue.Worker(own).work_once(only=send.id))
            with SessionLocal() as other:
                seen.append(other.get(delivery.SendInstanceDB, send.id).status)
    _on_send(monkeypatch, second_worker)
    queue.work_off(send.id)
    assert seen == [False, "stopping"] and _state(db, send)[:2] == ("stopped", 2)


def test_a_retry_stopped_before_it_begins_is_stopped_and_counts_who_failed(db, planned, monkeypatch):
    send, _, _ = planned(2)
    real = mock_module.MockProvider.send
    monkeypatch.setattr(mock_module.MockProvider, "send",
                        lambda self, address, artifact: SendResult(success=False, message="no"))
    delivery.send_send_instance(db, send.id, brand_id=send.brand_id)
    monkeypatch.setattr(mock_module.MockProvider, "send", real)
    _accept(db, send)
    assert _stop(send) == "stopped"
    _state(db, send)
    assert send.outcome_reason == "Stopped by a person: 0 of 2 people were mailed, 2 are left."


def test_a_retry_of_a_send_that_excluded_everybody_stops_like_any_other(db, planned):
    send, people, _ = planned(1)
    row = db.query(DeliveryExecutionDB).filter_by(send_instance_id=send.id).one()
    row.status, row.exclusion_reason = "excluded", "suppression: test"
    db.commit()
    _accept(db, send)
    assert _stop(send) == "stopped"
    assert db.query(SendNoticeDB).filter_by(send_instance_id=send.id).count() == 0


def test_a_stop_is_not_lost_when_the_send_goes_back_to_approval(db, world, planned, monkeypatch):
    from app.settings import service as settings

    send, _, _ = planned(3)
    _accept(db, send, ceiling=1)
    real = settings.get_max_send_recipients
    monkeypatch.setattr(settings, "get_max_send_recipients", lambda own: (_stop(send), real(own))[1])
    queue.work_off(send.id)
    assert _state(db, send)[0] == "stopped"
    assert db.query(PendingActionDB).filter_by(subject_type="send_instance", subject_id=send.id).count() == 0


def test_a_stop_in_the_last_batch_leaves_the_usual_outcome(db, planned, monkeypatch):
    send, _, _ = planned(4)
    _accept(db, send)
    _stop_during(monkeypatch, send, 4)
    queue.work_off(send.id)
    assert _state(db, send) == ("sent", 4, 0, 0) and send.outcome_reason is None


def test_other_sends_go_on(db, planned, monkeypatch):
    first, second = planned(6)[0], planned(3)[0]
    _accept(db, first)
    _accept(db, second)
    _stop_during(monkeypatch, first, 1)
    with queue.worker_session() as own:
        working = queue.Worker(own)
        for _ in range(20):
            for send in (first, second):
                working.work_once(only=send.id)
    assert _state(db, first)[0] == "stopped"
    assert _state(db, second)[:2] == ("sent", 3)


def test_an_error_during_the_stop_is_still_said(db, planned, monkeypatch):
    send, _, _ = planned(6)
    _accept(db, send)

    def fail(count, _):
        if count == 3:
            _stop(send)
            raise RuntimeError("broken")
    _on_send(monkeypatch, fail)
    with pytest.raises(RuntimeError):
        queue.work_off(send.id)
    assert _state(db, send) == ("stopped", 2, 2, 0)
    assert "RuntimeError" in send.outcome_reason and "2 are left" in send.outcome_reason


def test_whoever_a_dead_worker_was_handing_over_is_uncertain_once_it_is_stopped(db, planned, worker):
    send, _, _ = planned(6)
    _accept(db, send)
    dying = worker(2, 2)
    queued._until(lambda: len(worker.handed()) == 3)
    assert _stop(send) == "stopping", "a living worker holds it"
    dying.kill()
    dying.wait()
    assert _stop(send) == "stopped", "asked again, nobody holds it"
    assert _statuses(db, send) == ["sent", "sent", "uncertain", "uncertain", "created", "created"]
    assert _state(db, send) == ("stopped", 2, 2, 0)


@pytest.mark.parametrize("repeat_is_safe, outcome", [(True, "sent"), (False, "uncertain")])
def test_a_lost_answer_is_cleared_up_before_the_stop(db, planned, monkeypatch, repeat_is_safe, outcome):
    """Leaving it would make a whole batch uncertain for nothing."""
    monkeypatch.setattr(handover.time, "sleep", lambda s: None)
    monkeypatch.setattr(mock_module.MockProvider, "repeat_is_safe", repeat_is_safe)
    real, calls = mock_module.MockProvider.send_batch, []
    send, _, _ = planned(4)
    _accept(db, send)

    def send_batch(self, mails, key):
        calls.append(key)
        if len(calls) == 1:
            _stop(send)
            return BatchAnswer(outcome=BatchAnswer.UNCLEAR, message="lost")
        return real(self, mails, key)
    monkeypatch.setattr(mock_module.MockProvider, "send_batch", send_batch)
    queue.work_off(send.id)
    assert _statuses(db, send) == [outcome] * 2 + ["created"] * 2
    assert _state(db, send)[0] == "stopped"


@pytest.mark.parametrize("together", [True, False])
def test_a_provider_that_says_too_fast_is_not_waited_for(db, planned, monkeypatch, together):
    slept = []
    monkeypatch.setattr(handover.time, "sleep", slept.append)
    send, _, _ = planned(4)
    _accept(db, send)

    def too_fast(self, *_):
        _stop(send)
        return (BatchAnswer(outcome=BatchAnswer.SLOW_DOWN, wait_seconds=60) if together
                else SendResult(success=False, wait_seconds=60))
    monkeypatch.setattr(mock_module.MockProvider, "send_batch", too_fast if together else (
        lambda self, mails, key: BatchAnswer(outcome=BatchAnswer.INVALID)))
    if not together:
        monkeypatch.setattr(mock_module.MockProvider, "send", too_fast)
    queue.work_off(send.id)
    assert slept == [] and _statuses(db, send) == ["created"] * 4 and _state(db, send)[0] == "stopped"


def test_a_batch_going_out_one_by_one_stops_between_two(db, planned, monkeypatch):
    monkeypatch.setattr(mock_module.MockProvider, "batch_size", 4)
    monkeypatch.setattr(mock_module.MockProvider, "send_batch",
                        lambda self, mails, key: BatchAnswer(outcome=BatchAnswer.INVALID))
    send, _, _ = planned(4)
    _accept(db, send)
    _stop_during(monkeypatch, send, 2)
    queue.work_off(send.id)
    assert _statuses(db, send) == ["sent", "sent", "created", "created"]


@pytest.mark.parametrize("status", ["draft", "scheduled", "sent", "partial_failed", "failed", "stopped"])
def test_there_is_nothing_to_stop(db, planned, status):
    send, _, _ = planned(1)
    send.status = status
    db.commit()
    with pytest.raises(ValueError, match="nothing to stop"):
        _stop(send)
    assert _state(db, send)[0] == status


# --- continuing -------------------------------------------------------------------------

def test_continuing_mails_only_who_is_left_with_consent_and_audience_as_of_now(db, world, planned, monkeypatch):
    send, people, group = planned(8)
    _accept(db, send)
    _stop_during(monkeypatch, send, 1)
    queue.work_off(send.id)
    assert _statuses(db, send) == ["sent"] * 2 + ["created"] * 6
    maybe = db.query(DeliveryExecutionDB).filter_by(send_instance_id=send.id, recipient_id=people[2].id).one()
    maybe.status = "uncertain"
    record_consent(db, people[3].id, "opted_out", send.brand_id, source="test", channel="email", purpose="marketing")
    db.query(AudienceGroupMemberDB).filter_by(group_id=group.id, recipient_id=people[4].id).delete()
    new = world["person"]()
    db.add(AudienceGroupMemberDB(group_id=group.id, recipient_id=new.id))
    db.commit()
    before = [mail["email"] for mail in world["delivered"]]
    _accept(db, send)
    assert send.outcome_reason is None
    queue.work_off(send.id)
    after = [mail["email"] for mail in world["delivered"]]
    assert _statuses(db, send) == ["sent", "sent", "uncertain", "sent", "sent", "sent", "sent"]
    assert sorted(after[len(before):]) == sorted(queued._address(db, p) for p in [*people[5:], new])


def test_a_send_can_be_stopped_again_after_it_was_continued(db, planned, monkeypatch):
    send, _, _ = planned(6)
    _accept(db, send)
    _stop_during(monkeypatch, send, 1)
    queue.work_off(send.id)
    _accept(db, send)
    assert _stop(send) == "stopped"
    assert _state(db, send)[:2] == ("stopped", 2)


# --- who may, and the record ------------------------------------------------------------

def _post(client, send, what, csrf):
    return client.post(f"/delivery/send-instances/{send.id}/{what}", headers={"X-CSRF-Token": csrf})


def _audited(db, send, action):
    # A send of an earlier test can have had the same number (test_demo_reset).
    return db.query(AuditEventDB).filter_by(action=action, subject_type="send_instance", subject_id=send.id).filter(
        AuditEventDB.created_at >= send.created_at).all()


def test_both_are_in_the_audit_with_the_person(db, planned, monkeypatch):
    send, _, _ = planned(4)
    with signed_in(db) as (client, _token, csrf):
        assert _post(client, send, "send", csrf).status_code == 202
        stopped = _post(client, send, "stop", csrf)
        assert (stopped.status_code, stopped.json()) == (202, {"status": "stopped"})
        again = _post(client, send, "stop", csrf)
        assert again.status_code == 409 and "nothing to stop" in again.json()["detail"]
        assert client.get(f"/delivery/send-instances/{send.id}").json()["status"] == "stopped"
        assert _post(client, send, "send", csrf).json() == {"status": "queued"}
        assert client.post("/delivery/send-instances/99999999/stop", headers={"X-CSRF-Token": csrf}).status_code == 404
    [stop], [go_on], [start] = (_audited(db, send, a) for a in ("send.stopped", "send.continued", "send.fired"))
    assert stop.actor_type == go_on.actor_type == "user" and stop.actor_id == go_on.actor_id == start.actor_id
    [ended] = _audited(db, send, "send.finished")
    assert ended.detail["outcome"] == "stopped" and ended.detail["left"] == 4


def test_without_the_right_to_start_sends_neither_is_possible(db, planned, planner):
    send, _, _ = planned(2)
    _accept(db, send)
    with signed_in(db, planner) as (client, _token, csrf):
        assert _post(client, send, "stop", csrf).status_code == 403
        _stop(send)
        assert _post(client, send, "send", csrf).status_code == 403
    assert _state(db, send)[0] == "stopped"


def test_a_send_of_another_brand_is_not_found(db, planned):
    send, _, _ = planned(1)
    _accept(db, send)
    with pytest.raises(LookupError):
        delivery.stop_send(db, send.id, brand_id=send.brand_id + 1000)
    assert _state(db, send)[0] == "queued"


@pytest.mark.parametrize("ceiling", [0, 100])
def test_an_integration_neither_stops_nor_continues(db, planned, ceiling):
    """A person stopped it, maybe for a mistake; a scheduler's retry must not
    start it again, and must not ask for approval of it either."""
    send, _, _ = planned(2)
    _accept(db, send)
    from fastapi.testclient import TestClient

    from main import app
    with machine([SENDS_EXECUTE], send.brand_id) as headers:
        client = TestClient(app)
        ints.set_unattended_ceiling(db, _integration_of(db, headers).id, ceiling)
        assert client.post(f"/delivery/send-instances/{send.id}/stop", headers=headers).status_code == 403
        # While the last mails go out too, or an approval given later continued it.
        send.status = "stopping"
        db.commit()
        early = client.post(f"/delivery/send-instances/{send.id}/send", headers=headers)
        assert early.status_code == 409 and "already stopping" in early.json()["detail"]
        _stop(send)
        answer = client.post(f"/delivery/send-instances/{send.id}/send", headers=headers)
        assert answer.status_code == 409 and "a person stopped it" in answer.json()["detail"]
    assert _state(db, send)[0] == "stopped"
    assert db.query(PendingActionDB).filter_by(subject_type="send_instance", subject_id=send.id).count() == 0
    assert db.query(SendNoticeDB).filter_by(send_instance_id=send.id).count() == 0


# --- what else reads the status ---------------------------------------------------------

@pytest.mark.parametrize("status, stage", [("stopping", "sending"), ("stopped", "sent")])
def test_the_campaign_overview_counts_a_stopped_send_as_ended(status, stage):
    send = delivery.SendInstanceDB(status=status)
    assert _variant_stage([send], False) == stage


def test_a_stop_that_nobody_ends_is_reported(db, planned):
    send, _, _ = planned(1)
    send.status = "stopping"
    long_ago = datetime.now(timezone.utc) - timedelta(hours=2)
    db.query(DeliveryExecutionDB).filter_by(send_instance_id=send.id).update({"updated_at": long_ago})
    send.queued_at = send.updated_at = long_ago
    db.commit()
    notices.note_standing_still(db)
    [notice] = db.query(SendNoticeDB).filter_by(send_instance_id=send.id)
    assert notice.event == notices.STANDING_STILL


@pytest.mark.parametrize("status", ["stopping", "stopped"])
def test_the_results_count_whom_a_stopped_send_reached(db, planned, monkeypatch, status):
    send, _, _ = planned(6)
    _accept(db, send)
    _stop_during(monkeypatch, send, 1)
    queue.work_off(send.id)
    db.expire_all()
    send.status = status
    db.commit()
    snapshot = db.get(SnapshotDB, send.snapshot_id)
    campaign = db.get(VariantDB, snapshot.variant_id).campaign_id
    assert campaign_results(db, campaign, brand_id=send.brand_id)["campaign"]["sent"] == 2


def test_a_corrected_mail_can_leave_out_whom_a_stopped_send_reached(db, planned, monkeypatch):
    """The rule offers the send, and finds exactly those who got the mail."""
    from app.audience import service as audience

    send, people, _ = planned(6)
    untouched, _, _ = planned(1)
    _accept(db, send)
    _stop_during(monkeypatch, send, 1)
    queue.work_off(send.id)
    db.expire_all()
    with signed_in(db) as (client, _token, _csrf):
        offered = {s["id"] for s in client.get("/delivery/send-instances?reached=true&limit=100").json()["items"]}
    assert send.id in offered and untouched.id not in offered
    query = audience._engaged({"event": "received", "send_instance_id": send.id}, send.brand_id, "email")
    assert {row[0] for row in db.execute(query)} == {p.id for p in people[:2]}


def test_a_stopping_send_cannot_be_started(db, planned):
    send, _, _ = planned(1)
    send.status = "stopping"
    db.commit()
    with pytest.raises(ValueError, match="already stopping"):
        _accept(db, send)


def test_approving_a_stopped_send_says_so_and_is_audited_as_continuing(db, planned):
    from app.approvals.actions import send_fire

    send, _, _ = planned(2)
    _accept(db, send)
    _stop(send)
    payload = {"send_instance_id": send.id}
    db.expire_all()
    seen = send_fire.describe(db, payload, brand_id=send.brand_id)
    assert seen.blocked_reason is None and any("stopped by a person" in w for w in seen.warnings)
    done = send_fire.execute(db, payload, brand_id=send.brand_id)
    assert done.ok and done.audit_action == "send.continued"


# --- how many mails one call takes ------------------------------------------------------

@pytest.mark.parametrize("most, expected", [(None, 2), (1, 1), (50, 2)])
def test_a_company_can_make_the_batches_smaller_but_not_larger_than_the_provider_takes(monkeypatch, most, expected):
    monkeypatch.setattr(handover, "MAILS_PER_CALL", most)
    assert handover.batch_size(mock_module.MockProvider()) == expected
