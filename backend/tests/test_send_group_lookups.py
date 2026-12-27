"""What is the same for everyone is looked up once per group of people, not once
per person (task-127.1, task-234), and what protects a person is still read
fresh for each of them.

A send reloaded every record after each of its two commits per person, ranked a
slot again although its answer does not depend on who receives, looked at the
module files on disk for every module, and compiled every template anew. The
group is also the limit of how old such a lookup may be: content withdrawn
during a send drops out at the next group.
"""
import pytest
from sqlalchemy import event

import app.delivery.service as delivery
from app.content.db_models import ContentRecordDB
from app.database import SessionLocal, engine
from app.decision.strategies.base import StrategyResult
from app.decision.strategies.registry import get_strategy
from app.delivery.db_models import DeliveryExecutionDB, SendInstanceDB
from app.delivery.providers import mock as mock_module
from app.modules import registry
from app.rendering import service as rendering
from tests import test_render_skip as fixtures
from tests import test_several_picks as picks

db = fixtures.db
world = fixtures.world
catalogue = picks.catalogue


@pytest.fixture
def slot_send(db, world, catalogue):
    """`slot_send(people, strategy)`: an email with one slot over two records,
    sent to that many new people. Returns (people, record ids, execution of)."""
    category, records = catalogue([9, 5])

    def make(count, strategy="top_score"):
        variant = world["variant"](static=True, slots=1)
        [slot] = picks._slots(db, variant)
        slot.decision_strategy = strategy
        picks._configure(db, slot, [category], 1)
        people = [world["person"]() for _ in range(count)]
        world["send"](variant, people)
        return people, records
    return make


def _statements(run):
    seen = []

    def note(conn, cursor, statement, *_):
        seen.append(statement)
    event.listen(engine, "before_cursor_execute", note)
    try:
        run()
    finally:
        event.remove(engine, "before_cursor_execute", note)
    return len(seen)


def _counted(monkeypatch, owner, name):
    calls = []
    real = getattr(owner, name)

    def spy(*args, **kwargs):
        calls.append(1)
        return real(*args, **kwargs)
    monkeypatch.setattr(owner, name, spy)
    return calls


def _during_delivery(monkeypatch, number, act):
    """Runs `act()` inside the provider call for the `number`th person."""
    real = mock_module.MockProvider.send
    seen = []

    def send(self, address, artifact):
        seen.append(1)
        if len(seen) == number:
            act()
        return real(self, address, artifact)
    monkeypatch.setattr(mock_module.MockProvider, "send", send)


def _picked(db, person):
    return [record for record, _ in picks._picked(picks._execution(db, person))]


# --- once per group ---------------------------------------------------------------------

def test_a_person_costs_few_statements(db, world, slot_send, monkeypatch):
    """Measured inside the send only: the fixtures' own statements are apart."""
    counts = {}
    real = delivery._deliver_claimed
    for size in (2, 12):
        def counted(*args, size=size):
            counts[size] = _statements(lambda: real(*args))
        monkeypatch.setattr("app.delivery.service._deliver_claimed", counted)
        slot_send(size)
    each = (counts[12] - counts[2]) / 10
    # 36 before task-127.1. What is left is the person's own, or belongs to
    # building each distinct mail once (task-127.8).
    assert each <= 18, f"{each} statements per person"


@pytest.mark.parametrize("group, expected", [(100, 1), (2, 3)])
def test_a_slot_that_ignores_the_person_is_ranked_once_per_group(slot_send, monkeypatch, group, expected):
    monkeypatch.setattr(delivery, "SEND_GROUP", group, raising=False)
    calls = _counted(monkeypatch, type(get_strategy("top_score")), "rank")
    slot_send(5)
    assert len(calls) == expected


def test_a_personalised_slot_is_still_ranked_for_every_person(slot_send, monkeypatch):
    calls = _counted(monkeypatch, type(get_strategy("recipient_top_score")), "rank")
    slot_send(5, "recipient_top_score")
    assert len(calls) == 5


def test_what_an_earlier_slot_shows_is_passed_over_for_each_person_apart(db, world, catalogue, monkeypatch):
    """A shared slot below a personalised one leaves out what that one shows,
    and that differs between people of one group."""
    category, (a, b, c) = catalogue([9, 7, 5])
    variant = world["variant"](slots=2)
    upper, lower = picks._slots(db, variant)
    upper.decision_strategy = "recipient_top_score"
    lower.decision_strategy = "top_score"
    picks._configure(db, upper, [category], 1)
    picks._configure(db, lower, [category], 2)
    anna, ben = world["person"](), world["person"]()
    own = {anna.id: a, ben.id: b}
    monkeypatch.setattr(type(get_strategy("recipient_top_score")), "rank",
                        lambda self, db, slot, recipient_id=None, **_: [StrategyResult(own[recipient_id], None, 1.0, "test")])
    world["send"](variant, [anna, ben])
    assert _picked(db, anna) == [a, b, c]
    assert _picked(db, ben) == [b, a, c]


@pytest.mark.parametrize("group, expected", [(100, 1), (2, 3)])
def test_the_module_files_are_checked_once_per_group(slot_send, monkeypatch, group, expected):
    monkeypatch.setattr(delivery, "SEND_GROUP", group, raising=False)
    calls = _counted(monkeypatch, registry, "_dir_mtime")
    real = delivery._deliver_claimed
    inside = {}

    def counted(*args):
        before = len(calls)
        real(*args)
        inside["checks"] = len(calls) - before
    monkeypatch.setattr("app.delivery.service._deliver_claimed", counted)
    slot_send(5)
    # One more is allowed for what runs before the first group.
    assert expected <= inside["checks"] <= expected + 1

    before = len(calls)
    registry.get_manifest("email", "cta")
    registry.get_manifest("email", "cta")
    assert len(calls) - before == 2, "outside a send every lookup checks the files again"


def test_a_template_is_compiled_once_per_text(slot_send, monkeypatch):
    slot_send(1)
    compiled = _counted(monkeypatch, rendering._jinja, "from_string")
    slot_send(3)
    assert compiled == []


# --- and never older than a group -------------------------------------------------------

@pytest.mark.usefixtures("one_mail_per_call")
def test_content_withdrawn_during_a_send_drops_out_at_the_next_group(db, slot_send, monkeypatch):
    monkeypatch.setattr(delivery, "SEND_GROUP", 2, raising=False)
    withdrawn = {}

    def withdraw():
        with SessionLocal() as other:
            best = max(other.query(ContentRecordDB).filter(ContentRecordDB.title.like("picks-9-%")), key=lambda r: r.id)
            best.status = "archived"
            other.commit()
            withdrawn["id"] = best.id
    _during_delivery(monkeypatch, 2, withdraw)
    people, (best, second) = slot_send(4)
    assert withdrawn["id"] == best
    assert [_picked(db, p) for p in people] == [[best], [best], [second], [second]]


# --- what protects a person is read for each of them ------------------------------------

@pytest.mark.usefixtures("one_mail_per_call")
def test_someone_another_run_has_sent_to_meanwhile_is_not_mailed(db, world, slot_send, monkeypatch):
    """Two runs of one send are not meant to happen, but a person can release a
    send that is slow rather than dead (ADR-192). The status read right before
    each person is what then prevents a second mail."""
    loaded = []

    def other_run_sends_the_rest():
        send_id = max(world["made"]["sends"])
        # The send has everybody's row in memory by now, as anything reading
        # the list would leave it; only a read at each turn is fresh.
        loaded.extend((row, row.status) for row in db.query(DeliveryExecutionDB).filter_by(send_instance_id=send_id))
        with SessionLocal() as other:
            for row in other.query(DeliveryExecutionDB).filter_by(send_instance_id=send_id, status="created"):
                row.status = "sent"
                row.provider_message_id = f"other-run-{row.id}"
            other.commit()
    _during_delivery(monkeypatch, 1, other_run_sends_the_rest)
    people, _ = slot_send(3)
    assert len(world["delivered"]) == 1, "someone was mailed twice"
    assert [picks._execution(db, p).provider_message_id.startswith("other-run") for p in people] == [False, True, True]
    send = db.get(SendInstanceDB, max(world["made"]["sends"]))
    assert (send.status, send.sent_count) == ("sent", 3), "the counts are what is stored, not what this run remembers"


@pytest.mark.parametrize("fails", [False, True])
def test_the_session_behaves_as_before_after_a_send(db, slot_send, monkeypatch, fails):
    def act():
        if fails:
            raise RuntimeError("the provider fell over")
    _during_delivery(monkeypatch, 1, act)
    if fails:
        with pytest.raises(RuntimeError):
            slot_send(2)
    else:
        slot_send(2)
    assert db.expire_on_commit is True
    calls = _counted(monkeypatch, registry, "_dir_mtime")
    registry.get_manifest("email", "cta")
    registry.get_manifest("email", "cta")
    assert len(calls) == 2
