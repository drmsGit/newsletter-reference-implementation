"""A later send outcome supersedes the earlier attempt's unsent alert."""

from app.delivery import notices, queue
from app.delivery.providers.base import SendResult
from app.delivery.providers.mock import MockProvider
from tests import test_send_notices as fixtures


db = fixtures.db
world = fixtures.world
planned = fixtures.planned
users = fixtures.users
mailbox = fixtures.mailbox
only_this_tests_notices = fixtures.only_this_tests_notices


def test_a_partial_retry_only_reports_the_current_outcome(db, world, planned, users, mailbox, monkeypatch):
    users()
    send = fixtures._over_the_limit(db, world, planned, monkeypatch)
    db.expire_all()
    assert send.status == "failed"

    original = MockProvider.send
    first_result = [SendResult(success=False, message="mailbox full")]

    def send_some(self, address, artifact):
        return first_result.pop() if first_result else original(self, address, artifact)

    monkeypatch.setattr(MockProvider, "send", send_some)
    assert fixtures._accept(db, send) == "queued"
    queue.work_off(send.id)
    db.expire_all()
    assert (send.status, send.sent_count, send.failed_count) == ("partial_failed", 2, 1)

    notices.run(fixtures._later())
    assert [mail.envelope["headers"]["X-Send-Alert"] for _, mail in mailbox.handed] == ["errors"]


def test_a_send_that_went_well_the_second_time_sends_no_alert(db, world, planned, users, mailbox, monkeypatch):
    users()
    send = fixtures._over_the_limit(db, world, planned, monkeypatch)
    assert fixtures._accept(db, send) == "queued"
    queue.work_off(send.id)
    db.expire_all()
    assert send.status == "sent"

    notices.run(fixtures._later())
    assert mailbox.handed == []


def test_starting_a_send_leaves_other_alerts_and_an_open_request_alone(db, world, planned, users, mailbox, monkeypatch):
    send = fixtures._over_the_limit(db, world, planned, monkeypatch)
    other, *_ = planned(1)
    notices.note(db, notices.ERRORS, other.id, "x")
    notices.note(db, notices.WAITING, send.id, "x")
    db.commit()
    assert fixtures._accept(db, send) == "queued"
    still_open = db.query(notices.SendNoticeDB).filter(
        notices.SendNoticeDB.done_at.is_(None), notices.SendNoticeDB.send_instance_id.in_([send.id, other.id]))
    assert {(row.send_instance_id, row.event) for row in still_open} == {
        (other.id, notices.ERRORS), (send.id, notices.WAITING)}
