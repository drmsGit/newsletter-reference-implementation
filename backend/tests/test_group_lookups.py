"""Choosing content asks once per group for what is the same for everyone
(task-127.9), and for every person what is theirs.

The sending brand, the candidates, the settings and the picked content were
read again for each person, about half the time a mail took. Inside a send
they are now remembered until the next group of people; outside one, never.
"""
import pytest

import app.delivery.service as delivery
from app.campaigns.db_models import DecisionResolutionDB
from app.content.db_models import ContentCategoryAssignmentDB, ContentRecordDB
from app.content.service import delete_content_record
from app.database import SessionLocal
from app.decision.strategies import base
from app.delivery.db_models import DeliveryExecutionDB
from app.group_lookups import begin_group, group_lookups, remembered
from app.insight.signals import record_contribution
from app.recipients.consent import record_consent
from app.recipients.db_models import AddressabilityDB, SignalContributionDB
from tests import test_several_picks as picks
from tests import test_render_skip as fixtures
from tests.test_send_group_lookups import _during_delivery, _picked, _statements

db = fixtures.db
world = fixtures.world
catalogue = picks.catalogue


@pytest.fixture
def liking(db, world, catalogue):
    """`liking(tastes)`: a mail with one personalised slot over two topics,
    sent to one person per taste ("a" or "b"). Returns people and records."""
    (cat_a, [a]), (cat_b, [b]) = catalogue([5]), catalogue([5])
    people = []

    def make(tastes, *, slots=1, up_to=1):
        variant = world["variant"](static=True, slots=slots)
        for slot in picks._slots(db, variant):
            slot.decision_strategy = "recipient_top_score"
            picks._configure(db, slot, [cat_a, cat_b], up_to)
        for taste in tastes:
            person = world["person"]()
            record_contribution(db, person.id, cat_a if taste == "a" else cat_b, "manual")
            people.append(person)
        make.people = people
        world["send"](variant, people)
        return people, a, b
    make.records = (a, b)
    make.people = people
    yield make
    db.rollback()
    db.query(SignalContributionDB).filter(SignalContributionDB.recipient_id.in_([p.id for p in people])).delete(
        synchronize_session=False)
    db.commit()


# --- the helper -------------------------------------------------------------------------

def test_nothing_is_remembered_outside_a_send(db):
    asked = []
    for _ in range(2):
        remembered(db, "key", lambda: asked.append(1))
    assert len(asked) == 2


def test_an_answer_lasts_for_its_group_and_its_session_only(db):
    asked = []

    def ask():
        asked.append(1)
        return len(asked)
    with SessionLocal() as other, group_lookups(db):
        assert [remembered(db, "key", ask) for _ in range(3)] == [1, 1, 1]
        assert remembered(other, "key", ask) == 2, "another session asks for itself"
        begin_group(db)
        assert remembered(db, "key", ask) == 3
    assert remembered(db, "key", ask) == 4


def test_an_empty_answer_is_an_answer_and_a_failure_is_not(db):
    asked = []

    def fail():
        asked.append(1)
        raise ValueError("no")
    with group_lookups(db):
        assert [remembered(db, "none", lambda: asked.append(1)) for _ in range(2)] == [None, None]
        assert len(asked) == 1
        for _ in range(2):
            with pytest.raises(ValueError):
                remembered(db, "fails", fail)
        assert len(asked) == 3


@pytest.mark.parametrize("fails", [False, True])
def test_a_send_leaves_nothing_remembered(db, liking, monkeypatch, fails):
    seen = {}

    # The send works on a session of its own (ADR-213), so it is asked there.
    real = delivery._deliver_claimed

    def noted(session, *args):
        seen["session"] = session
        return real(session, *args)
    monkeypatch.setattr(delivery, "_deliver_claimed", noted)

    def act():
        db = seen["session"]
        seen["during"] = remembered(db, "test", lambda: "kept") and remembered(db, "test", lambda: "asked again")
        if fails:
            raise RuntimeError("the provider fell over")
    _during_delivery(monkeypatch, 1, act)
    if fails:
        with pytest.raises(RuntimeError):
            liking("ab")
    else:
        liking("ab")
    assert seen["during"] == "kept"
    assert remembered(seen["session"], "test", lambda: "asked again") == "asked again"


# --- once per group ---------------------------------------------------------------------

def test_a_person_costs_few_statements(liking, monkeypatch):
    counts = {}
    real = delivery._deliver_claimed
    for size in (2, 12):
        def counted(*args, size=size):
            counts[len(liking.people)] = _statements(lambda: real(*args))
        monkeypatch.setattr("app.delivery.service._deliver_claimed", counted)
        liking("ab" * (size // 2))
    (few, first), (many, second) = sorted(counts.items())
    each = (second - first) / (many - few)
    # 30 before. What is left is the person's own: status, consent, interests,
    # the picks stored for them, and two updates.
    assert each <= 13, f"{each} statements per person"


@pytest.mark.parametrize("group, expected", [(100, 1), (2, 3)])
def test_the_candidates_are_read_once_per_group(liking, monkeypatch, group, expected):
    monkeypatch.setattr(delivery, "SEND_GROUP", group)
    calls = []
    real = base.takeable

    def spy(*args, **kwargs):
        calls.append(1)
        return real(*args, **kwargs)
    monkeypatch.setattr(base, "takeable", spy)
    liking("ababa")
    assert len(calls) == expected


# --- the person's own is read for each of them ------------------------------------------

def test_everyone_gets_what_suits_them_with_their_own_reason(db, liking):
    people, a, b = liking("abba")
    assert [_picked(db, p) for p in people] == [[a], [b], [b], [a]]
    for person in people:
        [row] = db.query(DecisionResolutionDB).filter_by(recipient_id=person.id)
        assert f"recipient={person.id}," in row.reason


def test_two_personalised_slots_keep_their_own_candidates(db, world, catalogue, liking):
    people, a, b = liking("a")
    category, [c] = catalogue([5])
    [anna] = people
    record_contribution(db, anna.id, category, "manual")
    variant = world["variant"](slots=2)
    for slot, topics in zip(picks._slots(db, variant), ([category], [db.query(ContentCategoryAssignmentDB)
                                                                     .filter_by(content_id=a).one().category_id])):
        slot.decision_strategy = "recipient_top_score"
        picks._configure(db, slot, topics, 1)
    world["send"](variant, [anna])
    assert _picked(db, anna) == [c, a]


def test_remembering_changes_no_pick_and_no_mail(db, world, liking, monkeypatch):
    """The same people, once with the helper and once with it asking always."""
    people, *_ = liking("abab", slots=2, up_to=2)
    made = [(e.delivery_record["picks"][0]["variables"], _picked(db, p))
            for p in people for e in [picks._execution(db, p)]]
    monkeypatch.setattr("app.group_lookups._kept", lambda db: None)
    liking("")
    assert [(e.delivery_record["picks"][0]["variables"], _picked(db, p))
            for p in people for e in [picks._execution(db, p)]] == made


@pytest.mark.usefixtures("one_mail_per_call")
def test_consent_withdrawn_inside_a_group_still_stops_that_person(db, world, liking, monkeypatch):
    """The gate ran for everyone at the start; the check before each decision
    is what sees this, and it refuses loudly (ADR-163 point 8)."""
    from app.recipients.consent import ConsentDenied

    def opt_out():
        with SessionLocal() as other:
            record_consent(other, liking.people[1].id, "opted_out", world["brand"].id, channel="email",
                           purpose="marketing", source="test")
    _during_delivery(monkeypatch, 1, opt_out)
    with pytest.raises(ConsentDenied):
        liking("aa")
    assert len(world["delivered"]) == 1


# --- and never older than a group -------------------------------------------------------

@pytest.mark.usefixtures("one_mail_per_call")
def test_content_withdrawn_drops_out_of_a_personalised_slot_at_the_next_group(db, liking, monkeypatch):
    monkeypatch.setattr(delivery, "SEND_GROUP", 2)
    a, _ = liking.records

    def withdraw():
        with SessionLocal() as other:
            other.get(ContentRecordDB, a).status = "archived"
            other.commit()
    _during_delivery(monkeypatch, 1, withdraw)
    people, *_ = liking("aaaa")
    assert [_picked(db, p) for p in people] == [[a], [a], [], []]


@pytest.mark.usefixtures("one_mail_per_call")
def test_content_deleted_inside_a_group_costs_one_person_the_slot_and_never_the_send(db, world, liking, monkeypatch):
    """Only content nobody was ever shown can be deleted, so it is one the
    group has as a candidate and first picks for the third person."""
    a, b = liking.records

    def delete():
        with SessionLocal() as other:
            delete_content_record(other, b, force=True, brand_id=world["brand"].id)
    _during_delivery(monkeypatch, 1, delete)
    people, *_ = liking("abba")
    assert [_picked(db, p) for p in people] == [[a], [], [], [a]]
    statuses = [picks._execution(db, p).status for p in people]
    assert statuses == ["sent"] * 4, "typed-in content still goes out"


@pytest.mark.usefixtures("one_mail_per_call")
def test_after_deleted_content_the_next_person_gets_their_second_choice(db, world, liking, monkeypatch):
    a, b = liking.records
    topic = {r: db.query(ContentCategoryAssignmentDB).filter_by(content_id=r).one().category_id for r in (a, b)}

    def delete():
        with SessionLocal() as other:
            for person in liking.people[1:]:
                record_contribution(other, person.id, topic[a], "click")     # likes `a` too, but less
            delete_content_record(other, b, force=True, brand_id=world["brand"].id)
    _during_delivery(monkeypatch, 1, delete)
    people, *_ = liking("abbb")
    assert [_picked(db, p) for p in people] == [[a], [], [a], [a]]


@pytest.mark.usefixtures("one_mail_per_call")
def test_an_address_changed_during_a_send_counts_from_the_next_group(db, world, liking, monkeypatch):
    monkeypatch.setattr(delivery, "SEND_GROUP", 2)
    before = {}

    def move():
        with SessionLocal() as other:
            for person in liking.people:
                [row] = other.query(AddressabilityDB).filter_by(recipient_id=person.id)
                before[person.id] = row.value["email"]
                row.value = {"email": f"new-{row.value['email']}"}
            other.commit()
    _during_delivery(monkeypatch, 1, move)
    people, *_ = liking("abab")
    old = [before[p.id] for p in people]
    assert [a["email"] for a in world["delivered"]] == [old[0], old[1], f"new-{old[2]}", f"new-{old[3]}"]
