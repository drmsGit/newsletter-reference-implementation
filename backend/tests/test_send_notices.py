"""A send that needs a person is reported by system mail (task-127.10, ADR-204, ADR-213)."""
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.approvals import service as approvals
from app.audience.db_models import AudienceGroupMemberDB
from app.audit import service as audit
from app.audit.db_models import AuditEventDB
from app.auth import integrations as ints
from app.auth.db_models import BrandDB, RoleAssignmentDB, RoleDB, UserDB
from app.auth.permissions import SENDS_EXECUTE
from app.delivery import notices, queue
from app.delivery import service as delivery
from app.delivery.db_models import DeliveryExecutionDB, SendNoticeDB
from app.delivery.providers import mock as mock_module
from app.delivery.providers.base import SendResult
from app.settings import service as settings
from main import app
from tests import test_send_queue as queued
from tests.machine import machine
from tests.test_unattended_ceiling import _integration_of

api = TestClient(app, raise_server_exceptions=False)
db = queued.db
world = queued.world
planned = queued.planned
small_portions = queued.small_portions
_accept = queued._accept

#: What mail rules are written against (docs/how-to-choose-your-send-engine.md).
#: **Never change a word here or there:** it breaks rules nobody knows about.
STARTS = {
    "not_sent": "Send alert: did not go out",
    "waiting": "Send alert: waiting for approval",
    "standing_still": "Send alert: standing still",
    "errors": "Send alert: finished with errors",
}


@pytest.fixture(autouse=True)
def only_this_tests_notices(db):
    db.query(SendNoticeDB).delete()
    db.commit()
    yield
    db.rollback()
    db.query(SendNoticeDB).delete()
    db.commit()


@pytest.fixture
def users(db, world):
    """Accounts on a really mailed domain; `users(role, brand)` makes one."""
    made, brands = [], []

    def make(role="operator", brand_id=None, active=True):
        user = UserDB(email=f"{role}-{uuid.uuid4().hex[:8]}@company.de", is_active=active)
        db.add(user)
        db.flush()
        role_id = _role(db, role)
        db.add(RoleAssignmentDB(user_id=user.id, role_id=role_id, brand_id=brand_id or world["brand"].id))
        db.commit()
        made.append(user.id)
        return user

    def other_brand():
        brand = BrandDB(key=f"n-{uuid.uuid4().hex[:8]}", name="Other")
        db.add(brand)
        db.commit()
        brands.append(brand.id)
        return brand.id
    make.other_brand = other_brand
    yield make
    db.rollback()
    db.query(AuditEventDB).filter(AuditEventDB.subject_type == "user", AuditEventDB.subject_id.in_(made)).delete()
    db.query(RoleAssignmentDB).filter(RoleAssignmentDB.user_id.in_(made)).delete()
    db.query(UserDB).filter(UserDB.id.in_(made)).delete()
    db.query(BrandDB).filter(BrandDB.id.in_(brands)).delete()
    db.commit()


def _role(db, kind):
    """A built-in role that may start sends, or one that may not."""
    from app.auth.db_models import RolePermissionDB

    may = {r for (r,) in db.query(RolePermissionDB.role_id).filter_by(permission=SENDS_EXECUTE)}
    roles = {r.id for r in db.query(RoleDB)}
    return min(may if kind == "operator" else roles - may)


@pytest.fixture
def mailbox(monkeypatch):
    """Stands in for the real provider of system mail; sends keep the mock."""
    from app.delivery.providers import factory

    class Box:
        handed: list = []
        answer = SendResult(success=True, provider_message_id="pm-1")

        def send(self, address, artifact):
            self.handed.append((address["email"], artifact))
            return self.answer(address) if callable(self.answer) else self.answer
    box = Box()
    box.handed = []
    real = factory.get_provider
    monkeypatch.setattr(factory, "get_provider", lambda name, *a, **k: box if name == "resend" else real(name, *a, **k))
    monkeypatch.setenv("SYSTEM_MAIL_PROVIDER", "resend")
    return box


def _later(**delta):
    return datetime.now(timezone.utc) + timedelta(**(delta or {"minutes": 1}))


def _subjects(box):
    return [mail.envelope["subject"] for _, mail in box.handed]


def _over_the_limit(db, world, planned, monkeypatch):
    send, _, group = planned(2)
    _accept(db, send)
    queued._joins(db, group, world["person"]())
    with monkeypatch.context() as patch:
        patch.setattr(settings, "get_max_send_recipients", lambda db: 2)
        queue.work_off(send.id)
    return send


# --- the four events ----------------------------------------------------------------------

def test_a_send_over_the_limit_is_reported_to_who_may_send_and_nobody_else(
        db, world, planned, users, mailbox, monkeypatch):
    first, second = users(), users()
    users("viewer")
    users(brand_id=users.other_brand())
    users(active=False)
    send = _over_the_limit(db, world, planned, monkeypatch)
    assert mailbox.handed == [], "the worker only notes it"

    notices.run(_later())
    assert sorted(to for to, _ in mailbox.handed) == sorted([first.email, second.email])
    mail = mailbox.handed[0][1]
    assert mail.envelope["subject"] == f"{STARTS['not_sent']} – {world['brand'].name} – {send.name}"
    assert "the audience has 3 people now, over the limit of 2" in mail.body
    assert f"http://localhost:8000/manager/deliveries/{send.id}" in mail.body
    assert mail.envelope["headers"] == {"X-Send-Alert": "not-sent", "X-Send-Alert-Brand": world["brand"].key}
    # Once, not every minute.
    notices.run(_later(hours=3))
    assert len(mailbox.handed) == 2


def test_a_send_nobody_matches_any_more_is_reported(db, planned, users, mailbox):
    users()
    send, _, group = planned(1)
    _accept(db, send)
    db.query(AudienceGroupMemberDB).filter_by(group_id=group.id).delete()
    db.commit()
    queue.work_off(send.id)
    notices.run(_later())
    [subject] = _subjects(mailbox)
    assert subject.startswith(STARTS["not_sent"])


def test_a_due_send_that_is_refused_is_reported_once_per_reason(db, planned, users, mailbox, monkeypatch):
    """It stays scheduled and is refused again on every sweep; only the server's
    log ever said so."""
    users()
    send, _, _ = planned(1)
    send.status, send.scheduled_at = "scheduled", datetime.now(timezone.utc) - timedelta(minutes=5)
    db.commit()
    reason = ["no legal details"]
    monkeypatch.setattr("app.rendering.frame.profile_refusal", lambda frame: reason[0])
    for _ in range(3):
        assert delivery.process_due_scheduled_sends(db, brand_id=send.brand_id) == []
        notices.run(_later())
    [subject] = _subjects(mailbox)
    assert subject.startswith(STARTS["not_sent"]) and "no legal details" in mailbox.handed[0][1].body
    reason[0] = "something else"
    delivery.process_due_scheduled_sends(db, brand_id=send.brand_id)
    notices.run(_later())
    assert len(mailbox.handed) == 2


def test_an_integrations_refused_start_is_reported_and_a_persons_is_not(db, planned, users, mailbox, monkeypatch):
    users()
    send, _, _ = planned(1)
    with monkeypatch.context() as patch:
        patch.setattr("app.rendering.frame.profile_refusal", lambda frame: "no legal details")
        with queued.signed_in(db) as (client, _token, csrf):
            assert client.post(f"/delivery/send-instances/{send.id}/send",
                               headers={"X-CSRF-Token": csrf}).status_code == 409
        notices.run(_later())
        assert mailbox.handed == [], "the person saw the refusal"
        with machine([SENDS_EXECUTE], brand_id=send.brand_id) as headers:
            ints.set_unattended_ceiling(db, _integration_of(db, headers).id, 100)
            assert api.post(f"/delivery/send-instances/{send.id}/send", headers=headers).status_code == 409
    notices.run(_later())
    assert len(mailbox.handed) == 1
    # Asking twice for a send under way is no send that did not go out.
    send_two, _, _ = planned(1)
    with machine([SENDS_EXECUTE], brand_id=send.brand_id) as headers:
        ints.set_unattended_ceiling(db, _integration_of(db, headers).id, 100)
        assert [api.post(f"/delivery/send-instances/{send_two.id}/send", headers=headers).status_code
                for _ in range(2)] == [202, 409]
    assert db.query(SendNoticeDB).filter_by(send_instance_id=send_two.id).count() == 0
    notices.run(_later())
    assert len(mailbox.handed) == 1


def test_a_held_send_is_reported_with_its_deadline(db, planned, users, mailbox):
    users()
    send, _, _ = planned(1)
    with machine([SENDS_EXECUTE], brand_id=send.brand_id) as headers:
        for _ in range(2):      # a scheduler that asks again changes nothing
            assert api.post(f"/delivery/send-instances/{send.id}/send", headers=headers
                            ).json()["status"] == "pending_approval"
        held = db.query(approvals.PendingActionDB).filter_by(subject_type="send_instance", subject_id=send.id).one()
        notices.run(_later())
        notices.run(_later(hours=2))
    [(_, mail)] = mailbox.handed
    assert mail.envelope["subject"] == f"{STARTS['waiting']} – {_brand_name(db, send)} – {send.name}"
    assert f"/manager/approvals/{held.id}" in mail.body
    assert f"{held.expires_at.astimezone(timezone.utc):%H:%M} UTC" in mail.body
    assert mail.envelope["headers"]["X-Send-Alert"] == "waiting-for-approval"


def test_a_send_grown_over_an_integrations_limit_is_reported_as_waiting(db, world, planned, users, mailbox):
    users()
    send, _, group = planned(1)
    with machine([SENDS_EXECUTE], brand_id=send.brand_id) as headers:
        ints.set_unattended_ceiling(db, _integration_of(db, headers).id, 1)
        api.post(f"/delivery/send-instances/{send.id}/send", headers=headers)
        queued._joins(db, group, world["person"]())
        queue.work_off(send.id)
        notices.run(_later())
    [(_, mail)] = mailbox.handed
    assert mail.envelope["subject"].startswith(STARTS["waiting"]) and "limit of 1" in mail.body


def test_several_sends_held_together_make_one_mail(db, planned, users, mailbox):
    users()
    sends = [planned(1)[0] for _ in range(3)]
    with machine([SENDS_EXECUTE], brand_id=sends[0].brand_id) as headers:
        for send in sends:
            api.post(f"/delivery/send-instances/{send.id}/send", headers=headers)
        notices.run()       # too soon: the sweep may still be holding more
        assert mailbox.handed == []
        notices.run(_later())
    [(_, mail)] = mailbox.handed
    assert mail.envelope["subject"] == f"{STARTS['waiting']} – {_brand_name(db, sends[0])} – 3 sends"
    assert mail.body.count("/manager/approvals/") == 3


def test_what_was_settled_before_the_mail_left_sends_none(db, planned, users, mailbox):
    users()
    send, _, _ = planned(1)
    with machine([SENDS_EXECUTE], brand_id=send.brand_id) as headers:
        api.post(f"/delivery/send-instances/{send.id}/send", headers=headers)
        db.query(approvals.PendingActionDB).filter_by(subject_id=send.id).update(
            {"status": "rejected", "decided_at": datetime.now(timezone.utc)})
        db.commit()
        notices.run(_later())
        notices.run(_later(hours=1))
    assert mailbox.handed == []
    assert db.query(SendNoticeDB).filter(SendNoticeDB.done_at.is_(None)).count() == 0


def test_a_send_started_again_before_the_mail_left_is_not_reported(db, world, planned, users, mailbox, monkeypatch):
    users()
    send = _over_the_limit(db, world, planned, monkeypatch)
    _accept(db, send)
    notices.run(_later())
    assert mailbox.handed == []


@pytest.mark.parametrize("answers", [
    [SendResult(success=False, message="full")],
    [SendResult(success=False, uncertain=True, message="no answer")],
])
def test_a_send_that_ended_with_errors_is_reported(db, planned, users, mailbox, monkeypatch, answers):
    users()
    send, _, _ = planned(3)
    capture = mock_module.MockProvider.send
    monkeypatch.setattr(mock_module.MockProvider, "send",
                        lambda self, address, artifact: answers.pop() if answers else capture(self, address, artifact))
    delivery.send_send_instance(db, send.id, brand_id=send.brand_id)
    notices.run(_later())
    [(_, mail)] = mailbox.handed
    assert mail.envelope["subject"].startswith(STARTS["errors"]) and "1 of 3" in mail.body


def test_a_send_stopped_by_an_error_is_reported(db, planned, users, mailbox, monkeypatch):
    users()
    send, _, _ = planned(3)

    def broken(*a, **k):
        raise RuntimeError("somebody@company.de broke it")
    monkeypatch.setattr(mock_module.MockProvider, "send", broken)
    with pytest.raises(RuntimeError):
        delivery.send_send_instance(db, send.id, brand_id=send.brand_id)
    notices.run(_later())
    [(_, mail)] = mailbox.handed
    assert mail.envelope["subject"].startswith(STARTS["errors"]) and "somebody" not in mail.body


def test_a_send_that_went_well_sends_no_mail(db, planned, users, mailbox):
    users()
    send, _, _ = planned(2)
    delivery.send_send_instance(db, send.id, brand_id=send.brand_id)
    notices.run(_later(hours=5))
    assert mailbox.handed == [] and db.query(SendNoticeDB).count() == 0


# --- standing still -----------------------------------------------------------------------

def _quiet_for(db, send, minutes):
    """Nothing about this send has moved for so long."""
    then = datetime.now(timezone.utc) - timedelta(minutes=minutes)
    db.execute(text("UPDATE send_instances SET updated_at = :t, queued_at = :t, last_served_at = "
                    "CASE WHEN last_served_at IS NULL THEN NULL ELSE CAST(:t AS timestamptz) END WHERE id = :s"),
               {"t": then, "s": send.id})
    db.execute(text("UPDATE delivery_executions SET updated_at = :t WHERE send_instance_id = :s"),
               {"t": then, "s": send.id})
    db.commit()


def test_a_send_nobody_picks_up_is_reported_once(db, planned, users, mailbox):
    users()
    send, _, _ = planned(1)
    _accept(db, send)
    _quiet_for(db, send, 9)
    notices.run()
    notices.run(_later())
    assert mailbox.handed == [], "nine minutes are not yet an incident"
    _quiet_for(db, send, 11)
    for minutes in (0, 1, 2, 60):
        notices.run(_later(minutes=minutes))
    [(_, mail)] = mailbox.handed
    assert mail.envelope["subject"] == f"{STARTS['standing_still']} – {_brand_name(db, send)} – {send.name}"
    assert "worker" in mail.body


def test_it_is_reported_again_after_it_moved_and_stopped_again(db, planned, users, mailbox):
    users()
    send, _, _ = planned(1)
    _accept(db, send)
    _quiet_for(db, send, 40)
    notices.run()
    db.execute(text("UPDATE send_notices SET created_at = now() - interval '30 minutes'"))
    db.commit()
    notices.run()
    assert len(mailbox.handed) == 1
    _quiet_for(db, send, 11)        # it moved after the first report
    notices.run()
    notices.run(_later())
    assert len(mailbox.handed) == 2


def test_one_quiet_send_beside_a_running_one_gets_thirty_minutes(db, planned, users, mailbox):
    """With many sends at once, one waits its turn while others move."""
    users()
    quiet, moving = planned(1)[0], planned(1)[0]
    for send in (quiet, moving):
        _accept(db, send)
    _quiet_for(db, quiet, 20)
    _quiet_for(db, moving, 1)
    notices.run()
    notices.run(_later())
    assert mailbox.handed == []
    _quiet_for(db, quiet, 31)
    notices.run()
    notices.run(_later())
    [(_, mail)] = mailbox.handed
    assert f"/deliveries/{quiet.id}" in mail.body and f"/deliveries/{moving.id}" not in mail.body


@pytest.mark.parametrize("ends", [True, False])
def test_a_send_that_moves_again_before_the_mail_left_is_not_reported(db, planned, users, mailbox, ends):
    users()
    send, _, _ = planned(1)
    _accept(db, send)
    _quiet_for(db, send, 11)
    notices.run()
    if ends:
        queue.work_off(send.id)
    else:
        with queue.worker_session() as own:
            assert queue.Worker(own).work_once(only=send.id)
    notices.run(_later())
    assert mailbox.handed == []


# --- the mail itself ----------------------------------------------------------------------

def test_a_mail_that_fails_is_tried_again_only_for_who_missed_it(db, world, planned, users, mailbox, monkeypatch):
    lucky, unlucky = users(), users()
    send = _over_the_limit(db, world, planned, monkeypatch)
    db.expire_all()
    status = send.status
    mailbox.answer = lambda address: SendResult(success=address["email"] == lucky.email, message="down")
    notices.run(_later(minutes=1))
    notices.run(_later(minutes=2))
    assert sorted(to for to, _ in mailbox.handed) == sorted([lucky.email, unlucky.email])
    mailbox.answer = SendResult(success=True)
    notices.run(_later(minutes=7))
    notices.run(_later(hours=9))
    assert [to for to, _ in mailbox.handed[2:]] == [unlucky.email]
    keys = [mail.idempotency_key for to, mail in mailbox.handed if to == unlucky.email]
    assert len(set(keys)) == 1 and keys[0] and lucky.email not in keys[0]
    db.expire_all()
    assert send.status == status == "failed"
    actions = [e.action for e in db.query(AuditEventDB).filter_by(subject_type="user", subject_id=unlucky.id)
               .order_by(AuditEventDB.id)]
    assert actions == [audit.SYSTEM_MAIL_FAILED, audit.SYSTEM_MAIL_SENT]
    [entry] = db.query(AuditEventDB).filter_by(subject_type="user", subject_id=lucky.id).all()
    assert entry.detail == {"mail": "send_alert_not_sent"}


def test_it_gives_up_after_four_tries(db, world, planned, users, mailbox, monkeypatch):
    users()
    _over_the_limit(db, world, planned, monkeypatch)

    def down(address):
        raise RuntimeError("no network")
    mailbox.answer = down
    for minutes in (1, 7, 23, 84, 200, 900):
        notices.run(_later(minutes=minutes))
    assert len(mailbox.handed) == 4


def test_nobody_to_tell_is_recorded(db, world, planned, mailbox, monkeypatch, caplog):
    monkeypatch.setattr("app.auth.service.users_with_permission", lambda *a: [])
    before = db.query(AuditEventDB).filter_by(action=audit.SYSTEM_MAIL_FAILED).count()
    _over_the_limit(db, world, planned, monkeypatch)
    notices.run(_later())
    assert "nobody may start sends" in caplog.text
    assert db.query(AuditEventDB).filter_by(action=audit.SYSTEM_MAIL_FAILED).count() == before + 1
    assert db.query(SendNoticeDB).filter(SendNoticeDB.done_at.is_(None)).count() == 0


def test_a_development_machine_logs_it_and_mails_nobody(db, world, planned, users, mailbox, monkeypatch, caplog):
    user = users()
    monkeypatch.setenv("SYSTEM_MAIL_PROVIDER", "mock")
    _over_the_limit(db, world, planned, monkeypatch)
    with caplog.at_level("INFO"):
        notices.run(_later())
    assert mailbox.handed == [] and STARTS["not_sent"] in caplog.text
    assert db.query(AuditEventDB).filter_by(subject_type="user", subject_id=user.id).count() == 0


def test_two_app_processes_do_not_both_mail(db, world, planned, users, mailbox, monkeypatch):
    from app.database import engine

    users()
    _over_the_limit(db, world, planned, monkeypatch)
    with engine.connect() as other:
        other.execute(text("SELECT pg_advisory_lock(:k)"), {"k": notices.RUN_LOCK})
        notices.run(_later())
        assert mailbox.handed == []
        other.execute(text("SELECT pg_advisory_unlock(:k)"), {"k": notices.RUN_LOCK})
    notices.run(_later())
    assert len(mailbox.handed) == 1


def test_names_are_escaped_and_stay_on_one_line(db, world, planned, users, mailbox, monkeypatch):
    users()
    send = _over_the_limit(db, world, planned, monkeypatch)
    send.name = "Sale <b>&\r\nBcc: x"
    db.commit()
    notices.run(_later())
    [(_, mail)] = mailbox.handed
    assert "\n" not in mail.envelope["subject"] and mail.envelope["subject"].endswith("Sale <b>& Bcc: x")
    assert "<b>&" not in mail.body and "{#" not in mail.body and "ADR-" not in mail.body


def test_the_headers_reach_the_provider(monkeypatch):
    from app.delivery.providers import resend
    from app.rendering.renderers.base import RenderedArtifact

    posted = {}

    class Answer:
        status_code = 200

        def json(self):
            return {"id": "x"}
    monkeypatch.setattr(resend.httpx, "post", lambda url, **k: posted.update(k) or Answer())
    mail = RenderedArtifact.email("<p>x</p>", "s")
    mail.envelope["headers"] = {"X-Send-Alert": "errors"}
    mail.envelope["list_unsubscribe"] = "https://x.example/u"
    resend.ResendProvider(api_key="k").send({"email": "a@company.de"}, mail)
    assert posted["json"]["headers"]["X-Send-Alert"] == "errors"
    assert posted["json"]["headers"]["List-Unsubscribe"] == "<https://x.example/u>"


def test_every_alert_has_its_fixed_words_and_header_value():
    from app.system_mail.service import compose

    assert notices.HEADER == {"not_sent": "not-sent", "waiting": "waiting-for-approval",
                              "standing_still": "standing-still", "errors": "errors"}
    for event, start in STARTS.items():
        mail = compose(f"send_alert_{event}", brand="B", sends=[{"name": "S", "reason": "", "url": "u"}])
        assert mail.envelope["subject"] == f"{start} – B – S"


def test_the_guide_names_the_fixed_words():
    from pathlib import Path

    guide = (Path(__file__).resolve().parents[2] / "docs" / "how-to-choose-your-send-engine.md").read_text()
    for start in STARTS.values():
        assert f"`{start}`" in guide
    for value in (*notices.HEADER.values(), "X-Send-Alert", "X-Send-Alert-Brand"):
        assert f"`{value}`" in guide


# --- the clock ----------------------------------------------------------------------------

def test_the_app_checks_while_it_runs_and_not_when_only_imported(monkeypatch):
    import threading

    ran = threading.Event()
    monkeypatch.setattr(notices, "run", lambda *a: ran.set())
    monkeypatch.setattr(notices, "EVERY_SECONDS", 0.01)
    assert not [t for t in threading.enumerate() if t.name == notices.THREAD_NAME]
    with TestClient(app):
        assert ran.wait(2)
    assert not [t for t in threading.enumerate() if t.name == notices.THREAD_NAME and t.is_alive()]


def test_an_error_does_not_stop_the_clock(monkeypatch):
    import threading

    count, enough = [], threading.Event()

    def failing(*a):
        count.append(1)
        if len(count) == 3:
            enough.set()
        raise RuntimeError("database gone")
    monkeypatch.setattr(notices, "run", failing)
    monkeypatch.setattr(notices, "EVERY_SECONDS", 0.01)
    with TestClient(app):
        assert enough.wait(2)


def _brand_name(db, send):
    return db.get(BrandDB, send.brand_id).name
