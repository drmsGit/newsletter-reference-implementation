"""A highest speed shared by all workers, and the limit a new installation starts
with (task-127.6, ADR-213)."""
import threading
import time

import pytest
from sqlalchemy import text

from app.audit.db_models import AuditEventDB
from app.database import SessionLocal
from app.delivery import pace, queue
from app.delivery import service as delivery
from app.delivery.db_models import SendPortionDB
from app.delivery.providers import mock as mock_module
from app.recipients.consent import record_consent
from app.settings import service as settings
from app.settings.db_models import AppConfigDB
from tests import test_send_queue as queued
from tests.test_api_guard import signed_in

db = queued.db
world = queued.world
planned = queued.planned
_accept, _statuses, _on_send = queued._accept, queued._statuses, queued._on_send
TEN_A_SECOND = 36_000


@pytest.fixture(autouse=True)
def as_it_was(db, monkeypatch):
    """Two mails per call, no turn taken yet, and every setting put back."""
    monkeypatch.setattr(mock_module.MockProvider, "batch_size", 2)
    keys = (settings.MAX_SEND_RECIPIENTS_KEY, settings.SEND_SPEED_KEY)
    before = {row.key: row.value for row in db.query(AppConfigDB).filter(AppConfigDB.key.in_(keys))}

    def clean():
        db.rollback()
        db.query(AppConfigDB).filter(AppConfigDB.key.in_(keys)).delete(synchronize_session=False)
        db.execute(text("DELETE FROM send_pace"))
        db.commit()
    clean()
    yield
    clean()
    for key, value in before.items():
        settings.set_config(db, key, value)


@pytest.fixture
def calls(monkeypatch):
    """When each call to the provider was made, and for how many."""
    made, real = [], mock_module.MockProvider.send_batch

    def send_batch(self, mails, key):
        made.append((time.monotonic(), len(mails)))
        return real(self, mails, key)
    monkeypatch.setattr(mock_module.MockProvider, "send_batch", send_batch)
    return made


def _never_faster(made, per_second):
    """After each call, its mails' share of the time passes before the next."""
    made = sorted(made)
    return all(later - at >= n / per_second - 0.03 for (at, n), (later, _) in zip(made, made[1:]))


def _first_call(made):
    """Until the first call was made, and a moment in which a second would come."""
    until = time.monotonic() + 15
    while not made and time.monotonic() < until:
        time.sleep(0.05)
    time.sleep(0.4)


# --- the speed --------------------------------------------------------------------------

def test_all_workers_and_sends_together_stay_below_the_speed(db, world, planned, calls):
    settings.save_send_speed(db, TEN_A_SECOND)
    sends = [planned(6)[0], planned(6)[0]]
    for send in sends:
        _accept(db, send)
    threads = [threading.Thread(target=queue.work_off, args=(send.id,)) for send in sends for _ in range(2)]
    [t.start() for t in threads]
    [t.join(20) for t in threads]
    assert [_statuses(db, send) for send in sends] == [["sent"] * 6] * 2
    assert sum(n for _, n in calls) == 12 and _never_faster(calls, 10), calls


def test_without_a_speed_nothing_waits(db, world, planned, calls, monkeypatch):
    monkeypatch.setattr(pace.time, "sleep", lambda _: pytest.fail("waited"))
    send, _, _ = planned(6)
    delivery.send_send_instance(db, send.id, brand_id=send.brand_id)
    assert _statuses(db, send) == ["sent"] * 6
    assert db.execute(text("SELECT count(*) FROM send_pace")).scalar() == 0


def test_a_changed_speed_counts_at_once(db, world, planned, calls):
    """Also for a worker that is waiting at the old one."""
    settings.save_send_speed(db, 60)
    send, _, _ = planned(2)
    _accept(db, send)
    at_work = threading.Thread(target=queue.work_off, args=(send.id,))
    at_work.start()
    _first_call(calls)
    assert len(calls) == 1, "the second waits a minute"
    with SessionLocal() as other:
        settings.save_send_speed(other, None)
    at_work.join(5)
    assert not at_work.is_alive() and len(calls) == 2


def test_a_low_speed_goes_in_small_steps():
    """What makes stopping useful for a small list."""
    assert [pace.step(speed) for speed in (60, 600, 6_000, 60_000)] == [1, 1, 10, 100]


def test_the_step_is_never_more_than_a_call_takes(db, world, planned, calls):
    settings.save_send_speed(db, 3_600_000)
    send, _, _ = planned(5)
    delivery.send_send_instance(db, send.id, brand_id=send.brand_id)
    assert [n for _, n in calls] == [2, 2, 1]


def test_a_full_batch_is_split_at_a_low_speed(db, world, planned, calls, monkeypatch):
    monkeypatch.setattr(pace, "step", lambda speed: 1)
    settings.save_send_speed(db, TEN_A_SECOND)
    send, _, _ = planned(3)
    delivery.send_send_instance(db, send.id, brand_id=send.brand_id)
    assert [n for _, n in calls] == [1, 1, 1] and _never_faster(calls, 10)


@pytest.mark.parametrize("speed, reached", [(TEN_A_SECOND, 4), (None, 6)])
def test_an_opt_out_counts_after_a_minute_at_a_low_speed(db, world, planned, monkeypatch, speed, reached):
    """Within one portion, where without a speed it is checked once at its start."""
    monkeypatch.setattr(pace, "LONGEST_TURN", 0)
    settings.save_send_speed(db, speed)
    send, people, _ = planned(6)

    def opt_out(n, _):
        if n == 1:
            with SessionLocal() as other:
                for person in people[-2:]:
                    record_consent(other, person.id, "opted_out", send.brand_id, channel="email",
                                   purpose="marketing", source="test")
                other.commit()
    _on_send(monkeypatch, opt_out)
    delivery.send_send_instance(db, send.id, brand_id=send.brand_id)
    assert _statuses(db, send) == ["sent"] * reached + ["excluded"] * (6 - reached)
    assert db.query(SendPortionDB).filter_by(send_instance_id=send.id).count() == 1


def test_a_small_send_does_not_wait_behind_a_slow_large_one(db, world, planned, monkeypatch):
    monkeypatch.setattr(pace, "LONGEST_TURN", 0)
    settings.save_send_speed(db, TEN_A_SECOND)
    large, small = planned(8)[0], planned(2)[0]
    _accept(db, large)
    _accept(db, small)
    ended = {}
    with queue.worker_session() as own:
        worker, step = queue.Worker(own), 0
        while len(ended) < 2 and step < 50:
            step += 1
            worker.work_once()
            db.expire_all()
            for name, send in (("large", large), ("small", small)):
                if send.status == "sent":
                    ended.setdefault(name, step)
    assert ended["small"] < ended["large"]


def test_two_workers_cannot_take_the_same_turn(db):
    settings.save_send_speed(db, 60)
    second = []

    def look():
        with SessionLocal() as other:
            second.append(pace._seconds_left(other, 1, 60))
    db.execute(text("INSERT INTO send_pace (id, mails) VALUES (1, 0)"))
    db.commit()
    assert pace._seconds_left(db, 1, 60) == 0       # and not saved yet
    looking = threading.Thread(target=look)
    looking.start()
    time.sleep(0.5)
    assert second == []
    db.commit()
    looking.join(5)
    assert 50 < second[0] <= 60


@pytest.mark.parametrize("how", ["person", "worker"])
def test_waiting_ends_when_it_is_stopped_and_nobody_is_uncertain(db, world, planned, calls, how):
    settings.save_send_speed(db, 60)
    send, _, _ = planned(3)
    _accept(db, send)
    told = []

    def work():
        with queue.worker_session() as own:
            worker = queue.Worker(own, lambda: bool(told))
            try:
                while worker.work_once(only=send.id):
                    pass
            except delivery.Stopping:
                pass
    at_work = threading.Thread(target=work)
    at_work.start()
    _first_call(calls)
    if how == "person":
        with SessionLocal() as other:
            delivery.stop_send(other, send.id, brand_id=send.brand_id)
    else:
        told.append(True)
    at_work.join(5)
    assert not at_work.is_alive() and len(calls) == 1
    assert _statuses(db, send) == ["sent", "created", "created"]
    assert send.status == ("stopped" if how == "person" else "sending")


@pytest.mark.parametrize("speed", [59, 0, -5])
def test_a_speed_too_low_is_refused(db, speed):
    with pytest.raises(settings.SettingsInvalid, match="60"):
        settings.save_send_speed(db, speed)


@pytest.mark.parametrize("stored", ["much", 0, 12, True])
def test_a_stored_value_nobody_could_set_is_no_speed(db, stored):
    settings.set_config(db, settings.SEND_SPEED_KEY, stored)
    assert settings.get_send_speed(db) is None


def test_an_administrator_sets_and_clears_it_and_the_audit_knows(db, planned):
    send, _, _ = planned(1)
    with signed_in(db) as (client, _token, csrf):
        def put(value):
            return client.put("/settings/send-speed", json={"mails_per_hour": value}, headers={"X-CSRF-Token": csrf})
        assert client.get("/settings").json()["send_speed"] is None
        assert put(6000).json() == {"mails_per_hour": 6000}
        assert client.get("/settings").json()["send_speed"] == 6000
        assert client.get(f"/delivery/send-instances/{send.id}/recipients-now").json()["send_speed"] == 6000
        assert client.get(f"/delivery/send-instances/{send.id}").json()["send_speed"] == 6000
        assert put(5).status_code == 422
        assert put(None).json() == {"mails_per_hour": None}
    last = db.query(AuditEventDB).order_by(AuditEventDB.id.desc()).first()
    assert "send_speed_per_hour" in str(last.detail)


# --- the limit a new installation starts with -------------------------------------------

def test_a_new_installation_starts_at_1000_and_says_that_it_does(db):
    assert settings.get_max_send_recipients(db) == 1000
    with signed_in(db) as (client, _token, csrf):
        assert client.get("/settings").json()["send_cap_is_starting_limit"] is True
        # Saved on purpose, the same number is the company's own.
        client.put("/settings/send-cap", json={"max_send_recipients": 1000}, headers={"X-CSRF-Token": csrf})
        assert client.get("/settings").json()["send_cap_is_starting_limit"] is False


@pytest.mark.parametrize("own", [False, True])
def test_a_send_over_the_starting_limit_says_what_it_is(db, world, planned, monkeypatch, own):
    """At planning, on the send screen, and when the audience has grown since."""
    monkeypatch.setattr(settings, "DEFAULT_MAX_SEND_RECIPIENTS", 1)
    send, _, group = planned(1)
    _accept(db, send)
    queued._joins(db, group, world["person"]())
    if own:
        settings.save_max_send_recipients(db, 1)
    with pytest.raises(ValueError) as refused:
        delivery.prepare_send_from_audience(db, send.snapshot_id, "again", group.id, "mock", brand_id=send.brand_id)
    with signed_in(db) as (client, _token, _csrf):
        note = client.get(f"/delivery/send-instances/{send.id}/recipients-now").json()["cap_note"]
    queue.work_off(send.id)
    db.expire_all()
    assert send.status == "failed" and world["delivered"] == []
    for said in (str(refused.value), send.outcome_reason, note or ""):
        assert ("safety limit" in said) is not own, said


def test_the_old_settings_page_does_not_take_the_note_away(db):
    """It sends the limit along with everything else it saves."""
    with signed_in(db) as (client, _token, csrf):
        client.post("/ui/settings", data={"csrf_token": csrf, "max_send_recipients": "1000"})
        assert settings.starting_limit_note(db)
        client.post("/ui/settings", data={"csrf_token": csrf, "max_send_recipients": "1500"})
        assert settings.starting_limit_note(db) is None and settings.get_max_send_recipients(db) == 1500
