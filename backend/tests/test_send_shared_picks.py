"""A slot that is the same for everyone is ranked again while a send runs: each
mail shows the picks that were checked for it (task-463; ADR-084 addendum
2026-10-11, point 3). Beside Codex's test_send_group_concurrent_picks.py."""
import pytest

from app.content.db_models import ContentRecordDB
from app.database import SessionLocal
from app.decision.service import execute_decision_slot
from app.decision.strategies.base import StrategyResult
from app.decision.strategies.registry import get_strategy
from app.delivery import service as delivery
from app.delivery.providers.mock import MockProvider
from tests import test_render_skip as fixtures
from tests import test_several_picks as picks

db, world, catalogue = fixtures.db, fixtures.world, picks.catalogue


@pytest.fixture
def after_the_first(monkeypatch):
    """`after_the_first(slot_id, record_id)`: once one mail is out, that record
    is withdrawn and the slot ranked again, by another session."""
    def arrange(slot_id, record_id):
        monkeypatch.setattr(MockProvider, "batch_size", 1)
        real, sent = MockProvider.send, []

        def send(self, address, artifact):
            result = real(self, address, artifact)
            sent.append(1)
            if len(sent) == 1:
                with SessionLocal() as other:
                    other.get(ContentRecordDB, record_id).status = "archived"
                    other.commit()
                    execute_decision_slot(other, slot_id)
            return result
        monkeypatch.setattr(MockProvider, "send", send)
    return arrange


def _records(db, person):
    return [record for record, _ in picks._picked(picks._execution(db, person))]


@pytest.mark.parametrize("group, second", [(100, [0, 1]), (1, [1, 2])])
def test_a_new_ranking_counts_from_the_next_group(db, world, catalogue, monkeypatch, after_the_first, group, second):
    monkeypatch.setattr(delivery, "SEND_GROUP", group)
    category, records = catalogue([9, 7, 5])
    variant = world["variant"](slots=1)
    [slot] = picks._slots(db, variant)
    picks._configure(db, slot, [category], 2)
    after_the_first(slot.id, records[0])
    people = [world["person"](), world["person"]()]
    world["send"](variant, people)
    assert _records(db, people[0]) == records[:2]
    assert _records(db, people[1]) == [records[i] for i in second]


def test_fewer_picks_after_the_new_ranking_take_none_away_from_the_group(db, world, catalogue, after_the_first):
    """The rows of the picks that are no longer there are gone by then."""
    category, records = catalogue([9, 7])
    variant = world["variant"](slots=1)
    [slot] = picks._slots(db, variant)
    picks._configure(db, slot, [category], 2)
    after_the_first(slot.id, records[1])
    people = [world["person"](), world["person"]()]
    world["send"](variant, people)
    assert [_records(db, person) for person in people] == [records, records]


def test_whose_mail_already_shows_it_gets_a_set_of_their_own_and_the_others_do_not(
        db, world, catalogue, monkeypatch, after_the_first):
    category, (best, other, third) = catalogue([9, 7, 5])
    variant = world["variant"](slots=2)
    upper, lower = picks._slots(db, variant)
    upper.decision_strategy = "recipient_top_score"
    picks._configure(db, upper, [category], 1)
    picks._configure(db, lower, [category], 1)
    people = [world["person"]() for _ in range(3)]
    liked = {people[0].id: third, people[1].id: best, people[2].id: third}
    monkeypatch.setattr(type(get_strategy("recipient_top_score")), "rank",
                        lambda self, db_, slot, person, **_: [StrategyResult(liked[person], None, 1.0, "test")])
    after_the_first(lower.id, other)
    world["send"](variant, people)
    assert _records(db, people[0]) == _records(db, people[2]) == [third, best]
    mine = _records(db, people[1])
    assert mine[0] == best and mine[1] != best


def test_ranked_by_somebody_else_in_the_moment_it_is_stored(db, world, catalogue, monkeypatch):
    """What is checked are the stored picks, whoever stored them last."""
    from app.decision import service as decision

    category, (best, other, third) = catalogue([9, 7, 5])
    variant = world["variant"](slots=2)
    upper, lower = picks._slots(db, variant)
    upper.decision_strategy = "recipient_top_score"
    picks._configure(db, upper, [category], 1)
    picks._configure(db, lower, [category], 1)
    lower_id, done, real = lower.id, [], decision._store
    monkeypatch.setattr(type(get_strategy("recipient_top_score")), "rank",
                        lambda *_, **__: [StrategyResult(other, None, 1.0, "test")])

    def store(db_, slot, owner, results):
        head = real(db_, slot, owner, results)
        if slot.id == lower_id and owner is None and not done:
            done.append(1)
            with SessionLocal() as session:
                session.get(ContentRecordDB, best).status = "archived"
                session.commit()
                execute_decision_slot(session, lower_id)
        return head
    monkeypatch.setattr(decision, "_store", store)
    person = world["person"]()
    world["send"](variant, [person])
    assert _records(db, person) == [other, third]


def test_a_slot_that_finds_nothing_now_does_not_show_what_it_once_found(db, world, catalogue):
    category, [only] = catalogue([9])
    variant = world["variant"](slots=1, static=True)
    [slot] = picks._slots(db, variant)
    picks._configure(db, slot, [category], 1)
    assert execute_decision_slot(db, slot.id).content_record_id == only
    db.get(ContentRecordDB, only).status = "archived"
    db.commit()
    person = world["person"]()
    _, outcomes = world["send"](variant, [person])
    assert outcomes[person.id][0] == "sent" and _records(db, person) == []
