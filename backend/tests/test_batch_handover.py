"""Mails go to the provider in batches where its adapter supports that, and a
call is repeated only where nobody can be mailed twice (ADR-213 point 6, task-127.3)."""
import threading

import httpx
import pytest

from app.delivery import handover, queue
from app.delivery import service as delivery
from app.delivery.db_models import DeliveryExecutionDB, SendPortionDB
from app.delivery.providers import mock as mock_module
from app.delivery.providers.base import BatchAnswer, BatchMail, BatchSending, DeliveryProvider, SendResult
from app.delivery.providers.resend import RESEND_BATCH_URL, ResendProvider
from app.delivery.providers.webpush import WebPushProvider
from app.rendering.renderers.base import RenderedArtifact
from tests import test_send_queue as fixtures

db = fixtures.db
world = fixtures.world
planned = fixtures.planned
_accept, _statuses = fixtures._accept, fixtures._statuses

INVALID, SLOW_DOWN, REFUSED, UNCLEAR = (
    BatchAnswer.INVALID, BatchAnswer.SLOW_DOWN, BatchAnswer.REFUSED, BatchAnswer.UNCLEAR)


def _mails(n):
    made = []
    for i in range(n):
        artifact = RenderedArtifact.email(f"<p>{i}</p>", subject=f"s{i}")
        artifact.idempotency_key = f"person-{i}"
        made.append(BatchMail(address={"email": f"p{i}@example.invalid"}, artifact=artifact))
    return made


class Provider(DeliveryProvider, BatchSending):
    """Answers each batch call with the next of `answers`; "all" accepts everyone."""
    batch_size = 100

    def __init__(self, *answers, repeat_is_safe=True, bad=(), alone=None):
        self.answers, self.repeat_is_safe, self.bad, self.alone = list(answers), repeat_is_safe, bad, alone or {}
        self.batches, self.singles = [], []

    def send_batch(self, mails, key):
        self.batches.append((key, [m.address["email"] for m in mails], [m.artifact.body for m in mails]))
        answer = self.answers.pop(0) if self.answers else "all"
        if answer == "all":
            return BatchAnswer(results=[SendResult(success=True, provider_message_id=f"b{i}")
                                        for i in range(len(mails))])
        return answer

    def send(self, address, artifact):
        self.singles.append((address["email"], artifact.idempotency_key))
        waiting = self.alone.get(address["email"])
        if waiting:
            return waiting.pop(0)
        if address["email"] in self.bad:
            return SendResult(success=False, message="invalid address")
        return SendResult(success=True, provider_message_id=address["email"])


@pytest.fixture
def slept(monkeypatch):
    seconds = []
    monkeypatch.setattr(handover.time, "sleep", seconds.append)
    return seconds


def _outcomes(results):
    return ["not handed over" if r is None else "sent" if r.success else "uncertain" if r.uncertain else "failed"
            for r in results]


# --- the rules for one call --------------------------------------------------------------

def test_a_batch_is_one_call_and_everyone_gets_their_own_answer(slept):
    provider = Provider(BatchAnswer(results=[
        SendResult(success=True, provider_message_id="a"), SendResult(success=False, message="blocked"),
        SendResult(success=False, uncertain=True)]))
    results = handover.hand_over(provider, _mails(3))
    assert _outcomes(results) == ["sent", "failed", "uncertain"]
    assert (len(provider.batches), provider.singles, slept) == (1, [], [])


def test_a_provider_without_batches_is_called_for_each_mail(slept):
    class OneByOne(DeliveryProvider):
        handed = []

        def send(self, address, artifact):
            self.handed.append((address["email"], artifact.idempotency_key))
            return SendResult(success=True)
    assert _outcomes(handover.hand_over(OneByOne(), _mails(2))) == ["sent"] * 2
    assert OneByOne.handed == [("p0@example.invalid", "person-0"), ("p1@example.invalid", "person-1")]


def test_no_answer_repeats_the_identical_call_with_the_same_key(slept):
    unclear = BatchAnswer(outcome=UNCLEAR, message="read timed out")
    provider = Provider(unclear, unclear)
    assert _outcomes(handover.hand_over(provider, _mails(2))) == ["sent"] * 2
    assert len(provider.batches) == 3 and provider.batches[0] == provider.batches[1] == provider.batches[2]
    assert provider.batches[0][0] and sum(slept) == 2 + 5 and provider.singles == []


def test_two_batches_never_share_a_key(slept):
    provider = Provider()
    mails = _mails(2)
    handover.hand_over(provider, mails)
    handover.hand_over(provider, mails)
    assert provider.batches[0][0] != provider.batches[1][0]


def test_still_no_answer_makes_the_whole_batch_uncertain(slept):
    provider = Provider(*[BatchAnswer(outcome=UNCLEAR, message="read timed out")] * 9)
    results = handover.hand_over(provider, _mails(2))
    assert _outcomes(results) == ["uncertain"] * 2 and results[0].message == "read timed out"
    assert len(provider.batches) == 4 and provider.singles == []


def test_no_answer_is_never_repeated_where_that_is_not_safe(slept):
    provider = Provider(BatchAnswer(outcome=UNCLEAR), repeat_is_safe=False)
    assert _outcomes(handover.hand_over(provider, _mails(2))) == ["uncertain"] * 2
    assert (len(provider.batches), slept) == (1, [])


@pytest.mark.parametrize("later", [
    BatchAnswer(outcome=INVALID), BatchAnswer(outcome=REFUSED),
    BatchAnswer(outcome=SLOW_DOWN, wait_seconds=10_000)])
def test_a_refusal_after_a_lost_answer_proves_nothing(slept, later):
    """The first call may have been accepted, so nobody is tried again."""
    provider = Provider(BatchAnswer(outcome=UNCLEAR), later)
    assert _outcomes(handover.hand_over(provider, _mails(2))) == ["uncertain"] * 2
    assert provider.singles == []


def test_one_bad_mail_does_not_stop_the_others(slept):
    provider = Provider(BatchAnswer(outcome=INVALID, message="invalid `to`"), bad=["p1@example.invalid"])
    assert _outcomes(handover.hand_over(provider, _mails(3))) == ["sent", "failed", "sent"]
    assert [key for _, key in provider.singles] == ["person-0", "person-1", "person-2"], "each with its own key"


def test_too_fast_is_waited_out(slept):
    provider = Provider(BatchAnswer(outcome=SLOW_DOWN, wait_seconds=2), BatchAnswer(outcome=SLOW_DOWN))
    assert _outcomes(handover.hand_over(provider, _mails(2))) == ["sent"] * 2
    assert sum(slept) >= 3 and provider.singles == []


def test_too_fast_is_not_waited_out_for_ever(slept):
    provider = Provider(*[BatchAnswer(outcome=SLOW_DOWN, wait_seconds=60, message="slow down")] * 50)
    results = handover.hand_over(provider, _mails(2))
    assert _outcomes(results) == ["failed"] * 2 and results[0].message == "slow down"
    assert 200 <= sum(slept) <= handover.LONGEST_WAIT


def test_a_refusal_of_everything_is_not_tried_one_by_one(slept):
    """The month's allowance is used up, or the key is wrong: waiting does not help."""
    provider = Provider(BatchAnswer(outcome=REFUSED, message="monthly quota"))
    results = handover.hand_over(provider, _mails(3))
    assert _outcomes(results) == ["failed"] * 3 and results[2].message == "monthly quota"
    assert (len(provider.batches), provider.singles, slept) == (1, [], [])


def test_one_by_one_waits_when_told_to_as_well(slept):
    provider = Provider(BatchAnswer(outcome=INVALID),
                        alone={"p1@example.invalid": [SendResult(success=False, wait_seconds=3)]})
    assert _outcomes(handover.hand_over(provider, _mails(2))) == ["sent"] * 2
    assert sum(slept) == 3


@pytest.mark.parametrize("answers, expected", [
    ([BatchAnswer(outcome=SLOW_DOWN, wait_seconds=60)], ["not handed over"] * 3),
    ([BatchAnswer(outcome=UNCLEAR)], ["uncertain"] * 3),
])
def test_a_worker_asked_to_stop_does_not_wait(slept, answers, expected):
    provider = Provider(*answers)
    assert _outcomes(handover.hand_over(provider, _mails(3), stopping=lambda: True)) == expected
    assert (len(provider.batches), slept) == (1, [])


def test_a_stop_after_a_lost_answer_does_not_open_the_batch_again(slept):
    """The first call may have been accepted, even though the repeat was refused."""
    provider = Provider(BatchAnswer(outcome=UNCLEAR), BatchAnswer(outcome=SLOW_DOWN, wait_seconds=60))
    results = handover.hand_over(provider, _mails(2), stopping=lambda: len(provider.batches) == 2)
    assert _outcomes(results) == ["uncertain"] * 2


def test_a_worker_asked_to_stop_leaves_the_rest_of_one_by_one(slept):
    provider = Provider(BatchAnswer(outcome=INVALID))
    results = handover.hand_over(provider, _mails(3), stopping=lambda: len(provider.singles) == 1)
    assert _outcomes(results) == ["sent", "not handed over", "not handed over"]


def test_an_answer_that_does_not_cover_everyone_leaves_the_rest_uncertain(slept):
    provider = Provider(BatchAnswer(results=[SendResult(success=True)]))
    assert _outcomes(handover.hand_over(provider, _mails(3))) == ["sent", "uncertain", "uncertain"]


# --- Resend, as its documentation describes it -------------------------------------------

class Answer:
    def __init__(self, status_code, payload=None, headers=None):
        self.status_code, self._payload, self.headers, self.text = status_code, payload, headers or {}, ""

    def json(self):
        if self._payload is None:
            raise ValueError("no json")
        return self._payload


def _resend(monkeypatch, answer):
    calls = []

    def post(url, **kwargs):
        calls.append((url, kwargs))
        if isinstance(answer, Exception):
            raise answer
        return answer
    monkeypatch.setattr(httpx, "post", post)
    return ResendProvider(api_key="re_test", from_address="N <n@d.example>"), calls


def test_resend_takes_a_hundred_mails_in_one_call(monkeypatch):
    provider, calls = _resend(monkeypatch, Answer(200, {"data": [{"id": "a"}, {"id": "b"}]}))
    mails = _mails(2)
    mails[1].artifact.envelope["list_unsubscribe"] = "https://m.example/u/x"
    answer = provider.send_batch(mails, "batch-1")
    [(url, sent)] = calls
    assert (url, sent["headers"]["Idempotency-Key"]) == (RESEND_BATCH_URL, "batch-1")
    assert (provider.batch_size, provider.repeat_is_safe) == (100, True)
    assert [r.provider_message_id for r in answer.results] == ["a", "b"] and answer.outcome == BatchAnswer.ANSWERED
    singles = []
    for mail in mails:
        alone, handed = _resend(monkeypatch, Answer(200, {"id": "a"}))
        alone.send(mail.address, mail.artifact)
        singles.append(handed[0][1]["json"])
    assert sent["json"] == singles, "a mail is the same whichever call carries it"
    assert singles[1]["headers"]["List-Unsubscribe"] == "<https://m.example/u/x>"


@pytest.mark.parametrize("answer, outcome, wait", [
    (Answer(422, {"name": "validation_error", "message": "x"}), INVALID, None),
    (Answer(400, {"name": "validation_error"}), INVALID, None),
    (Answer(403, {"name": "validation_error", "message": "only to yourself"}), INVALID, None),
    (Answer(413), INVALID, None),
    (Answer(401, {"name": "missing_api_key"}), REFUSED, None),
    (Answer(403, {"name": "invalid_api_key"}), REFUSED, None),
    (Answer(429, {"name": "rate_limit_exceeded"}, {"retry-after": "7"}), SLOW_DOWN, 7),
    (Answer(429, {"name": "rate_limit_exceeded"}, {"retry-after": "soon"}), SLOW_DOWN, None),
    (Answer(429), SLOW_DOWN, None),
    (Answer(429, {"name": "monthly_quota_exceeded"}, {"retry-after": "7"}), REFUSED, None),
    (Answer(429, {"name": "daily_quota_exceeded"}), REFUSED, None),
    (Answer(409, {"name": "concurrent_idempotent_requests"}), UNCLEAR, None),
    (Answer(500, {"name": "application_error"}), UNCLEAR, None),
    (Answer(503), UNCLEAR, None),
    (Answer(200), UNCLEAR, None),
    (Answer(200, {"data": "?"}), UNCLEAR, None),
    (httpx.ReadTimeout("x"), UNCLEAR, None),
    (httpx.ConnectError("x"), SLOW_DOWN, None),
])
def test_what_each_answer_of_resend_means(monkeypatch, answer, outcome, wait):
    provider, _ = _resend(monkeypatch, answer)
    got = provider.send_batch(_mails(2), "k")
    assert (got.outcome, got.wait_seconds) == (outcome, wait)


def test_resend_with_an_id_missing_leaves_that_person_uncertain(monkeypatch):
    provider, _ = _resend(monkeypatch, Answer(200, {"data": [{"id": "a"}, {}]}))
    assert _outcomes(provider.send_batch(_mails(2), "k").results) == ["sent", "uncertain"]


@pytest.mark.parametrize("bad", [{"email": ""}, {}])
def test_a_mail_that_cannot_be_written_is_found_without_a_call(monkeypatch, bad):
    provider, calls = _resend(monkeypatch, Answer(200))
    mails = _mails(2)
    mails[0] = BatchMail(address=bad, artifact=mails[0].artifact)
    assert (provider.send_batch(mails, "k").outcome, calls) == (INVALID, [])


def test_resend_without_a_key_refuses_everything(monkeypatch):
    _, calls = _resend(monkeypatch, Answer(200))
    assert ResendProvider(api_key="").send_batch(_mails(2), "k").outcome == REFUSED and calls == []


@pytest.mark.parametrize("answer, uncertain, wait", [
    (Answer(500), True, None), (Answer(409), True, None), (Answer(422), False, None),
    (httpx.ConnectError("x"), False, None),
    (Answer(429, {"name": "rate_limit_exceeded"}, {"retry-after": "2"}), False, 2),
    (Answer(429, {"name": "rate_limit_exceeded"}), False, 1),
    (Answer(429, {"name": "monthly_quota_exceeded"}, {"retry-after": "2"}), False, None),
])
def test_one_mail_alone_follows_the_same_rules(monkeypatch, answer, uncertain, wait):
    """A server error may come after the mail was accepted. The key of a later
    batch is another one, so only "uncertain" keeps it from going out twice."""
    provider, _ = _resend(monkeypatch, answer)
    result = provider.send({"email": "a@example.invalid"}, _mails(1)[0].artifact)
    assert (result.success, result.uncertain, result.wait_seconds) == (False, uncertain, wait)


def test_web_push_has_no_batches():
    assert not issubclass(WebPushProvider, BatchSending)


# --- a send ------------------------------------------------------------------------------

@pytest.fixture
def batches(monkeypatch):
    """Portions of six in batches of four; the people in each batch call."""
    monkeypatch.setattr(queue, "SEND_PORTION", 6)
    monkeypatch.setattr(mock_module.MockProvider, "batch_size", 4)
    real, seen = mock_module.MockProvider.send_batch, []

    def send_batch(self, mails, key):
        seen.append([m.address["email"] for m in mails])
        return real(self, mails, key)
    monkeypatch.setattr(mock_module.MockProvider, "send_batch", send_batch)
    return seen


def _rows(db, send):
    db.expire_all()
    return db.query(DeliveryExecutionDB).filter_by(send_instance_id=send.id).order_by(DeliveryExecutionDB.id).all()


def test_a_send_goes_out_in_batches_and_the_records_are_those_of_single_mails(
        db, world, planned, batches, monkeypatch):
    send, people, _ = planned(8)
    _accept(db, send)
    queue.work_off(send.id)
    assert [len(b) for b in batches] == [4, 2, 2]
    together = {r.recipient_id: r for r in _rows(db, send)}
    assert {r.status for r in together.values()} == {"sent"} and send.sent_count == 8

    monkeypatch.setattr(mock_module.MockProvider, "batch_size", 1)
    again, _, _ = planned(people)
    _accept(db, again)
    queue.work_off(again.id)
    for alone in _rows(db, again):
        row = together[alone.recipient_id]
        assert row.sent_at and row.provider_message_id and row.exclusion_reason is None
        assert row.delivery_record["unsubscribe"]["url"].endswith(row.unsubscribe_token), "the link in the mail works"
        one, other = dict(row.delivery_record), dict(alone.delivery_record)
        for record in (one, other):
            record.pop("unsubscribe"), record.pop("snapshot_id")
        assert one == other
        rebuilt = delivery.reconstruct_delivery(db, row.id, brand_id=send.brand_id)
        assert rebuilt["hash_matches"] is True


def test_the_links_of_a_whole_batch_are_saved_before_it_leaves(db, world, planned, batches, monkeypatch):
    """Also across a group boundary, where the session forgets what it holds."""
    monkeypatch.setattr(delivery, "SEND_GROUP", 3)
    send, _, _ = planned(4)
    saved = []
    real = mock_module.MockProvider.send_batch

    def look(self, mails, key):
        from app.database import SessionLocal
        with SessionLocal() as other:
            rows = other.query(DeliveryExecutionDB).filter_by(send_instance_id=send.id).all()
            saved.append({(r.status, bool(r.unsubscribe_token)) for r in rows})
            links = {m.artifact.envelope["list_unsubscribe"].rsplit("/", 1)[1] for m in mails}
            assert links == {r.unsubscribe_token for r in rows}
        return real(self, mails, key)
    monkeypatch.setattr(mock_module.MockProvider, "send_batch", look)
    _accept(db, send)
    queue.work_off(send.id)
    assert saved == [{("sending", True)}]


def test_only_the_batch_being_handed_over_can_become_uncertain(db, world, planned, batches, monkeypatch):
    send, _, _ = planned(12)
    real, calls = mock_module.MockProvider.send_batch, []

    def second_breaks(self, mails, key):
        calls.append(len(mails))
        if len(calls) == 2:
            raise RuntimeError("the worker died here")
        return real(self, mails, key)
    monkeypatch.setattr(mock_module.MockProvider, "send_batch", second_breaks)
    _accept(db, send)
    with pytest.raises(RuntimeError):
        queue.work_off(send.id)
    assert _statuses(db, send) == ["sent"] * 4 + ["sending"] * 2 + ["created"] * 6
    _accept(db, send)
    queue.work_off(send.id)
    assert _statuses(db, send) == ["sent"] * 4 + ["uncertain"] * 2 + ["sent"] * 6
    assert len(world["delivered"]) == 10


def test_an_error_while_preparing_leaves_nobody_uncertain(db, world, planned, batches, monkeypatch):
    import app.rendering.frame as frame

    send, _, _ = planned(6)
    real, built = frame.render_frame, []

    def third_fails(*args, **kwargs):
        built.append(1)
        if len(built) == 3:
            raise RuntimeError("render fell over")
        return real(*args, **kwargs)
    monkeypatch.setattr(frame, "render_frame", third_fails)
    _accept(db, send)
    with pytest.raises(RuntimeError):
        queue.work_off(send.id)
    assert _statuses(db, send) == ["created"] * 6 and world["delivered"] == []


def test_a_person_taken_out_while_the_batch_was_prepared_is_not_mailed(db, world, planned, batches, monkeypatch):
    """The state is asked again when the batch is marked: a second run of the
    send may have reached somebody meanwhile (ADR-192)."""
    import app.rendering.frame as frame
    from app.database import SessionLocal

    send, people, _ = planned(4)
    real, built = frame.render_frame, []

    def last_one_built(*args, **kwargs):
        built.append(kwargs["recipient_id"])
        if len(built) == 4:
            with SessionLocal() as other:
                other.query(DeliveryExecutionDB).filter_by(send_instance_id=send.id, recipient_id=built[0]).update(
                    {"status": "uncertain"})
                other.commit()
        return real(*args, **kwargs)
    monkeypatch.setattr(frame, "render_frame", last_one_built)
    _accept(db, send)
    queue.work_off(send.id)
    assert _statuses(db, send) == ["uncertain", "sent", "sent", "sent"]
    assert [len(b) for b in batches] == [3]


def test_a_stop_while_waiting_leaves_the_batch_for_the_next_worker(db, world, planned, batches, monkeypatch):
    send, _, _ = planned(4)
    told, real = threading.Event(), mock_module.MockProvider.send_batch

    def slow_down(self, mails, key):
        told.set()
        return BatchAnswer(outcome=SLOW_DOWN, wait_seconds=60)
    monkeypatch.setattr(mock_module.MockProvider, "send_batch", slow_down)
    _accept(db, send)
    with queue.worker_session() as own:
        worker = queue.Worker(own, told.is_set)
        worker.work_once(only=send.id)
        with pytest.raises(delivery.Stopping):
            worker.work_once(only=send.id)
    assert _statuses(db, send) == ["created"] * 4
    assert db.query(SendPortionDB).filter_by(send_instance_id=send.id).one().status == "open"
    monkeypatch.setattr(mock_module.MockProvider, "send_batch", real)
    queue.work_off(send.id)
    assert _statuses(db, send) == ["sent"] * 4 and len(world["delivered"]) == 4


def test_skipped_people_do_not_take_a_place_in_a_batch(db, world, planned, batches):
    from app.recipients.consent import record_consent

    send, people, _ = planned(6)
    _accept(db, send)
    with queue.worker_session() as own:
        queue.Worker(own).work_once(only=send.id)       # the audience is settled here
    record_consent(db, people[1].id, "opted_out", send.brand_id, source="test", channel="email", purpose="marketing")
    db.commit()
    queue.work_off(send.id)
    assert [len(b) for b in batches] == [4, 1]
    assert sorted(_statuses(db, send)) == ["excluded"] + ["sent"] * 5
