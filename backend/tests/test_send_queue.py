"""Sends are queued and worked off in portions by workers (ADR-213, task-127.2)."""
import os
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.audience import service as audience
from app.audience.db_models import AudienceGroupMemberDB
from app.approvals.db_models import PendingActionDB
from app.auth import integrations as ints
from app.auth.permissions import SENDS_EXECUTE
from app.database import SessionLocal, engine
from app.delivery import queue
from app.delivery import service as delivery
from app.delivery.db_models import DeliveryExecutionDB, SendInstanceDB, SendPortionDB
from app.delivery.providers import mock as mock_module
from app.recipients.consent import record_consent
from app.recipients.db_models import AddressabilityDB
from app.settings import service as settings
from main import app
from tests import test_render_skip as fixtures
from tests import test_retry_audience as groups
from tests.machine import machine
from tests.test_api_guard import signed_in

api = TestClient(app, raise_server_exceptions=False)
db = fixtures.db
world = fixtures.world


@pytest.fixture(autouse=True)
def small_portions(monkeypatch):
    monkeypatch.setattr(queue, "SEND_PORTION", 2)


@pytest.fixture
def planned(db, world):
    """`planned(n)`: a send to n people of one audience group, not started."""
    def make(people):
        people = [world["person"]() for _ in range(people)] if isinstance(people, int) else people
        send, group = groups._planned_to_group(db, world, people)
        return send, people, group
    yield make
    db.rollback()
    db.query(PendingActionDB).filter(PendingActionDB.subject_type == "send_instance",
                                     PendingActionDB.subject_id.in_(world["made"]["sends"])).delete(
        synchronize_session=False)
    db.commit()


def _accept(db, send, **kwargs):
    return delivery.accept_send(db, send.id, brand_id=send.brand_id, **kwargs)


def _statuses(db, send):
    db.expire_all()
    return [row.status for row in db.query(DeliveryExecutionDB).filter_by(send_instance_id=send.id)
            .order_by(DeliveryExecutionDB.recipient_id)]


def _address(db, person):
    return db.query(AddressabilityDB).filter_by(recipient_id=person.id).one().value["email"]


def _on_send(monkeypatch, act):
    """`act(n, address)` before the n-th person is handed over."""
    real, count = mock_module.MockProvider.send, []
    lock = threading.Lock()

    def send(self, address, artifact):
        with lock:
            count.append(address)
            n = len(count)
        act(n, address["email"])
        return real(self, address, artifact)
    monkeypatch.setattr(mock_module.MockProvider, "send", send)


# --- accepting --------------------------------------------------------------------------

@pytest.mark.parametrize("size", [1, 5])
def test_starting_a_send_answers_accepted_and_mails_nobody(db, world, planned, size):
    """A small send takes the same path as a large one."""
    send, _, _ = planned(size)
    with signed_in(db) as (client, _token, csrf):
        response = client.post(f"/delivery/send-instances/{send.id}/send", headers={"X-CSRF-Token": csrf})
        assert (response.status_code, response.json()) == (202, {"status": "queued"})
        assert world["delivered"] == [] and _statuses(db, send) == ["created"] * size
        again = client.post(f"/delivery/send-instances/{send.id}/send", headers={"X-CSRF-Token": csrf})
        assert again.status_code == 409 and "already queued" in again.json()["detail"]
        queue.work_off(send.id)
        after = client.get(f"/delivery/send-instances/{send.id}").json()
    assert (after["status"], after["sent_count"], after["outcome_reason"]) == ("sent", size, None)
    assert len(world["delivered"]) == size


def test_what_refuses_a_send_still_refuses_it_before_it_is_queued(db, planned, monkeypatch):
    send, _, _ = planned(1)
    monkeypatch.setattr("app.rendering.frame.profile_refusal", lambda frame: "no legal details")
    with pytest.raises(ValueError, match="no legal details"):
        _accept(db, send)
    db.expire_all()
    assert (send.status, send.queued_at) == ("draft", None)


def test_the_old_screen_says_accepted(db, planned):
    send, _, _ = planned(1)
    with signed_in(db) as (client, _token, csrf):
        page = client.post(f"/ui/send-instances/{send.id}/send", data={"csrf_token": csrf})
    assert page.status_code == 200 and "Accepted." in page.text


def test_a_send_no_worker_was_told_about_is_left_alone(db, planned):
    """A send left "sending" from before there were workers stays for a person."""
    send, _, _ = planned(1)
    send.status = "sending"
    db.commit()
    with queue.worker_session() as own:
        assert queue.Worker(own).work_once(only=send.id) is False
    assert _statuses(db, send) == ["created"]


# --- portions ---------------------------------------------------------------------------

def test_a_send_is_split_into_portions(db, world, planned):
    send, _, _ = planned(5)
    delivery.send_send_instance(db, send.id, brand_id=send.brand_id)
    portions = db.query(SendPortionDB).filter_by(send_instance_id=send.id).order_by(SendPortionDB.position).all()
    assert [(p.position, p.status) for p in portions] == [(0, "done"), (1, "done"), (2, "done")]
    assert len(set(map(str, world["delivered"]))) == 5


def test_an_opt_out_during_a_send_counts_for_every_portion_not_begun(db, world, planned, monkeypatch):
    send, people, _ = planned(6)
    late = people[-1]

    def opt_out(n, _):
        if n == 1:
            with SessionLocal() as other:
                record_consent(other, late.id, "opted_out", send.brand_id, channel="email", purpose="marketing",
                               source="test")
                other.commit()
    _on_send(monkeypatch, opt_out)
    delivery.send_send_instance(db, send.id, brand_id=send.brand_id)
    assert _statuses(db, send) == ["sent"] * 5 + ["excluded"]


def test_a_small_send_does_not_wait_for_a_large_one(db, world, planned):
    large, small = planned(8)[0], planned(1)[0]
    _accept(db, large)
    with queue.worker_session() as own:
        worker = queue.Worker(own)
        worker.work_once(only=large.id)
        worker.work_once(only=large.id)
        _accept(db, small)
        for _ in range(4):
            worker.work_once()
        db.expire_all()
        assert small.status == "sent" and large.status == "sending"
    queue.work_off(large.id)
    assert _statuses(db, large) == ["sent"] * 8


# --- one address, one mail --------------------------------------------------------------

def _share(db, first, second):
    row = db.query(AddressabilityDB).filter_by(recipient_id=second.id).one()
    row.value = {"email": _address(db, first)}
    db.commit()


def test_two_people_with_one_address_in_different_portions_get_one_mail(db, world, planned):
    send, people, _ = planned(5)
    _share(db, people[0], people[4])
    delivery.send_send_instance(db, send.id, brand_id=send.brand_id)
    assert _statuses(db, send) == ["sent"] * 4 + ["excluded"]
    row = db.query(DeliveryExecutionDB).filter_by(send_instance_id=send.id, recipient_id=people[4].id).one()
    assert row.exclusion_reason == (
        f"addressability: duplicate email address, already covered by recipient {people[0].id}")


def test_two_workers_reaching_one_address_at_once_send_one_mail(db, world, planned, monkeypatch):
    """Both have looked and found the address free; the database decides."""
    send, people, _ = planned(4)
    _share(db, people[0], people[2])
    _accept(db, send)
    both = threading.Barrier(2)
    real = delivery._claim_addresses
    waited = threading.local()

    def together(session, *args):
        execute = session.execute

        def held(statement, *rest, **more):
            if not getattr(waited, "done", False) and str(statement).startswith("UPDATE delivery_executions"):
                waited.done = True
                both.wait(timeout=10)
            return execute(statement, *rest, **more)
        session.execute = held
        try:
            return real(session, *args)
        finally:
            del session.execute
    monkeypatch.setattr(delivery, "_claim_addresses", together)
    with queue.worker_session() as own:
        queue.Worker(own).work_once(only=send.id)       # who is mailed, and the portions
    errors = []

    def work():
        try:
            with queue.worker_session() as own:
                queue.Worker(own).work_once(only=send.id)
        except Exception as error:
            errors.append(error)
    threads = [threading.Thread(target=work) for _ in range(2)]
    [t.start() for t in threads]
    [t.join(20) for t in threads]
    assert errors == []
    queue.work_off(send.id)
    assert sorted(_statuses(db, send)) == ["excluded", "sent", "sent", "sent"]
    assert len({a["email"] for a in world["delivered"]}) == len(world["delivered"]) == 3


def test_an_address_is_free_again_when_the_first_person_was_never_mailed(db, world, planned, monkeypatch):
    """A retry starts anew: who failed and then left the audience covers nobody."""
    from app.delivery.providers.base import SendResult

    send, people, group = planned(4)
    _share(db, people[0], people[2])
    capture = mock_module.MockProvider.send
    monkeypatch.setattr(mock_module.MockProvider, "send",
                        lambda self, address, artifact: SendResult(success=False, message="no"))
    delivery.send_send_instance(db, send.id, brand_id=send.brand_id)
    assert _statuses(db, send) == ["failed", "failed", "excluded", "failed"]
    monkeypatch.setattr(mock_module.MockProvider, "send", capture)
    db.query(AudienceGroupMemberDB).filter_by(group_id=group.id, recipient_id=people[0].id).delete()
    db.commit()
    delivery.send_send_instance(db, send.id, brand_id=send.brand_id)
    assert _statuses(db, send) == ["excluded", "sent", "sent", "sent"]


# --- the audience grew between accepting and beginning ----------------------------------

def _joins(db, group, *people):
    db.add_all([AudienceGroupMemberDB(group_id=group.id, recipient_id=p.id) for p in people])
    db.commit()


def test_grown_over_the_limit_nobody_is_mailed_and_the_send_says_why(db, world, planned, monkeypatch):
    send, _, group = planned(2)
    _accept(db, send)
    _joins(db, group, world["person"]())
    monkeypatch.setattr(settings, "get_max_send_recipients", lambda db: 2)
    queue.work_off(send.id)
    db.expire_all()
    assert (send.status, send.sent_count) == ("failed", 0) and world["delivered"] == []
    assert send.outcome_reason.startswith("Nobody was mailed: the audience has 3 people now, over the limit of 2.")
    monkeypatch.undo()
    # Corrected, it can be started again.
    assert _accept(db, send) == "queued"
    db.expire_all()
    assert send.outcome_reason is None


def test_grown_within_the_limit_everyone_who_matches_is_mailed(db, world, planned):
    send, _, group = planned(2)
    _accept(db, send)
    _joins(db, group, world["person"]())
    queue.work_off(send.id)
    assert _statuses(db, send) == ["sent"] * 3


def test_grown_over_an_integrations_limit_it_waits_for_a_person(db, world, planned):
    send, _, group = planned(2)
    with machine([SENDS_EXECUTE], brand_id=send.brand_id) as headers:
        from tests.test_unattended_ceiling import _integration_of

        integration = _integration_of(db, headers)
        ints.set_unattended_ceiling(db, integration.id, 2)
        response = api.post(f"/delivery/send-instances/{send.id}/send", headers=headers)
        assert response.json() == {"status": "queued"}
        _joins(db, group, world["person"]())
        queue.work_off(send.id)
        db.expire_all()
        assert send.status == "draft" and world["delivered"] == []
        [held] = db.query(PendingActionDB).filter_by(subject_type="send_instance", subject_id=send.id).all()
        assert (held.status, held.requested_by_id) == ("pending", integration.id)
        assert held.payload["held_for_size"] == {"recipients": 3, "ceiling": 2}
        # A person who starts it has no such limit.
        delivery.send_send_instance(db, send.id, brand_id=send.brand_id)
    assert _statuses(db, send) == ["sent"] * 3


def test_an_audience_that_emptied_mails_nobody(db, world, planned):
    send, _, group = planned(2)
    _accept(db, send)
    db.query(AudienceGroupMemberDB).filter_by(group_id=group.id).delete()
    db.commit()
    queue.work_off(send.id)
    db.expire_all()
    assert send.status == "no_recipients"


# --- an error ----------------------------------------------------------------------------

@pytest.mark.usefixtures("one_mail_per_call")
def test_an_error_stops_the_send_and_a_retry_mails_the_rest(db, world, planned, monkeypatch):
    send, _, _ = planned(5)

    def fail(n, _):
        if n == 3:
            raise RuntimeError("someone@example.invalid is not to be repeated")
    _on_send(monkeypatch, fail)
    with pytest.raises(RuntimeError):
        delivery.send_send_instance(db, send.id, brand_id=send.brand_id)
    db.expire_all()
    assert (send.status, send.sent_count) == ("failed", 2)
    assert send.outcome_reason == "Stopped by an error (RuntimeError); the server log says more."
    assert _statuses(db, send) == ["sent", "sent", "sending", "created", "created"]
    assert delivery.send_send_instance(db, send.id, brand_id=send.brand_id) == "partial_failed"
    assert _statuses(db, send) == ["sent", "sent", "uncertain", "sent", "sent"]
    assert len(world["delivered"]) == 4


# --- workers that die, and workers that stop ---------------------------------------------

@pytest.fixture
def worker(tmp_path):
    """`worker(hang_after)`: a real worker process. Its log says whom it was handed."""
    log = tmp_path / "handed.log"
    log.touch()
    running = []

    def start(hang_after=0, batch=1):
        process = subprocess.Popen(
            [sys.executable, "-m", "tests.queue_worker", str(log), str(hang_after), str(batch)],
            cwd=Path(__file__).parents[1], env={**os.environ, "DATABASE_URL": engine.url.render_as_string(False)},
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        running.append(process)
        return process
    start.handed = lambda: [line.split()[1] for line in log.read_text().splitlines()]
    yield start
    for process in running:
        if process.poll() is None:
            process.kill()
        process.wait()


def _until(check, seconds=20):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if check():
            return
        time.sleep(0.05)
    raise AssertionError("it did not happen in time")


@pytest.mark.parametrize("batch, left", [
    (1, ["sent", "sent", "uncertain", "sent", "sent", "sent"]),
    # Killed in the middle of a call for three: all of them may have been mailed.
    (3, ["uncertain"] * 3 + ["sent"] * 3),
])
def test_a_killed_workers_portion_is_finished_by_another_and_nobody_is_mailed_twice(
        db, world, planned, worker, monkeypatch, batch, left):
    monkeypatch.setattr(queue, "SEND_PORTION", 4)
    send, people, _ = planned(6)
    addresses = [_address(db, p) for p in people]
    _accept(db, send)
    with queue.worker_session() as own:
        queue.Worker(own).work_once(only=send.id)       # portions of four, made here
    dying = worker(2, batch)
    _until(lambda: len(worker.handed()) == 3)
    with pytest.raises(ValueError, match="still working|not stranded"):
        delivery.release_send_instance(db, send.id, brand_id=send.brand_id)
    os.kill(dying.pid, signal.SIGKILL)
    dying.wait()
    worker(batch=batch)
    _until(lambda: _status(send.id) not in ("queued", "sending"))
    assert _statuses(db, send) == left
    assert sorted(worker.handed()) == sorted(addresses), "everyone was handed over exactly once"
    assert _status(send.id) == "partial_failed"


def _status(send_id):
    with SessionLocal() as other:
        return other.get(SendInstanceDB, send_id).status


@pytest.mark.parametrize("batch, delivered, left", [
    (1, 2, ["sent", "uncertain", "sent", "sent"]),
    (2, 2, ["uncertain", "uncertain", "sent", "sent"]),
])
def test_a_worker_that_loses_its_connection_mails_nobody_more(
        db, world, planned, monkeypatch, batch, delivered, left):
    """The other half of taking over: the first worker is still running, only its
    lock is gone. SQLAlchemy would reconnect and carry on beside the second."""
    monkeypatch.setattr(queue, "SEND_PORTION", 4)
    send, _, _ = planned(4)
    _accept(db, send)
    monkeypatch.setattr(mock_module.MockProvider, "batch_size", batch)
    pids = {}

    def cut(n, _):
        if n == 2:
            with SessionLocal() as other:
                other.execute(text("SELECT pg_terminate_backend(:p)"), {"p": pids["worker"]})
    _on_send(monkeypatch, cut)
    with pytest.raises(queue.ConnectionLost), queue.worker_session() as own:
        pids["worker"] = own.execute(text("SELECT pg_backend_pid()")).scalar()
        own.commit()
        first = queue.Worker(own)
        first.work_once(only=send.id)
        first.work_once(only=send.id)
    assert len(world["delivered"]) == delivered
    queue.work_off(send.id)
    assert _statuses(db, send) == left
    assert len(world["delivered"]) == 4


def test_a_session_never_moves_to_another_connection():
    with queue.worker_session() as own:
        pid = own.execute(text("SELECT pg_backend_pid()")).scalar()
        own.commit()
        with SessionLocal() as other:
            other.execute(text("SELECT pg_terminate_backend(:p)"), {"p": pid})
        for _ in range(3):
            with pytest.raises(Exception):
                own.execute(text("SELECT 1"))
            own.rollback()


@pytest.mark.usefixtures("one_mail_per_call")
def test_a_worker_asked_to_stop_leaves_nobody_uncertain(db, world, planned, monkeypatch):
    monkeypatch.setattr(queue, "SEND_PORTION", 4)
    send, _, _ = planned(4)
    _accept(db, send)
    told = []
    _on_send(monkeypatch, lambda n, _: told.append(True) if n == 2 else None)
    with queue.worker_session() as own:
        worker = queue.Worker(own, lambda: bool(told))
        worker.work_once(only=send.id)
        with pytest.raises(delivery.Stopping):
            worker.work_once(only=send.id)
    assert _statuses(db, send) == ["sent", "sent", "created", "created"]
    assert db.query(SendPortionDB).filter_by(send_instance_id=send.id).one().status == "open"
    queue.work_off(send.id)
    assert _statuses(db, send) == ["sent"] * 4


def test_a_send_a_worker_holds_cannot_be_released_and_one_left_can(db, world, planned):
    """ADR-192: quiet for half an hour looks stranded, and a worker waiting on one
    slow answer is quiet too. Its lock says that it lives."""
    send, _, _ = planned(3)
    _accept(db, send)
    with queue.worker_session() as own:
        worker = queue.Worker(own)
        worker.work_once(only=send.id)
        portion = worker._take_portion(send.id)
        db.execute(text("UPDATE send_instances SET updated_at = now() - interval '2 hours' WHERE id = :s"),
                   {"s": send.id})
        db.execute(text("UPDATE delivery_executions SET updated_at = now() - interval '2 hours' "
                        "WHERE send_instance_id = :s"), {"s": send.id})
        db.commit()
        db.expire_all()
        with pytest.raises(ValueError, match="a worker is still working on it"):
            delivery.release_send_instance(db, send.id, brand_id=send.brand_id)
        assert portion is not None and _status(send.id) == "sending"
    delivery.release_send_instance(db, send.id, brand_id=send.brand_id)
    assert _status(send.id) == "failed"
    with queue.worker_session() as own:
        assert queue.Worker(own).work_once(only=send.id) is False
    assert {p.status for p in db.query(SendPortionDB).filter_by(send_instance_id=send.id)} == {"dropped"}


def test_a_portion_closed_while_a_worker_reaches_for_it_is_left_alone(db, planned, monkeypatch):
    """Released, or finished by another, between reading the list and getting the lock."""
    send, _, _ = planned(1)
    _accept(db, send)
    with queue.worker_session() as own:
        worker = queue.Worker(own)
        worker.work_once(only=send.id)
        real = queue._lock

        def late(session, kind, row_id):
            if kind == queue.PORTION_LOCK:
                with SessionLocal() as other:
                    queue.close_portions(other, send.id)
                    other.commit()
            return real(session, kind, row_id)
        monkeypatch.setattr(queue, "_lock", late)
        assert worker._take_portion(send.id) is None


# --- the audience in slices --------------------------------------------------------------

def test_the_slices_together_are_the_audience(db, monkeypatch):
    from app.audience.db_models import AudienceGroupDB

    whole = {g.id: {r.id for r in audience.resolve_audience(db, g.id, "email")} for g in db.query(AudienceGroupDB)}
    assert any(whole.values())
    monkeypatch.setattr(audience, "AUDIENCE_SLICE", 7)
    for group_id, ids in whole.items():
        slices = [found for _, found in audience.audience_slices(db, group_id, "email")]
        assert sum(map(len, slices)) == len(ids) and set().union(*slices) == ids
        assert audience.audience_size(db, group_id, "email") == len(ids)


def test_a_refused_plan_leaves_nothing_behind(db, world, planned, monkeypatch):
    before = db.query(SendInstanceDB).count(), db.query(DeliveryExecutionDB).count()
    monkeypatch.setattr(settings, "get_max_send_recipients", lambda db: 1)
    with pytest.raises(ValueError, match="has 2 recipients, over the send cap of 1"):
        planned(2)
    db.commit()
    assert (db.query(SendInstanceDB).count(), db.query(DeliveryExecutionDB).count()) == before


# --- the program --------------------------------------------------------------------------

def test_the_worker_waits_for_the_app_to_prepare_the_database(monkeypatch):
    from app import schema_migrations, send_worker

    assert send_worker.database_ready() is True
    monkeypatch.setattr(schema_migrations, "pending", lambda db: ["migrate_9999_x.sql"])
    assert send_worker.database_ready() is False


def test_the_number_of_workers_is_a_setting(monkeypatch):
    from app.send_worker import worker_count

    monkeypatch.delenv("SEND_WORKERS", raising=False)
    assert worker_count() == 2
    monkeypatch.setenv("SEND_WORKERS", "5")
    assert worker_count() == 5
    for wrong in ("0", "-1", "two"):
        monkeypatch.setenv("SEND_WORKERS", wrong)
        with pytest.raises(SystemExit):
            worker_count()


def test_a_start_reads_the_status_as_it_is_once_it_has_the_lock(db, planned):
    """Two overlapping sweeps: each read the send as due before either queued
    it. The second must see what the first did, not what it read earlier."""
    send, _, _ = planned(1)
    assert send.status == "draft"       # read by this session, in this transaction
    with SessionLocal() as other:
        delivery.accept_send(other, send.id, brand_id=send.brand_id)
    with pytest.raises(ValueError, match="already queued"):
        _accept(db, send)
