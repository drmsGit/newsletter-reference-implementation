"""One person: why did they get this mail (task-440.3).

Each delivery says which audience it was sent through, what was chosen for the
person and why in plain words, and what a click taught.
"""
import uuid

import pytest
from fastapi.testclient import TestClient

from app.decision.strategies.registry import explain, get_strategy
from app.recipients.consent import record_consent
from main import app
from tests import test_read_models as fixtures
from tests import test_slot_candidacy
from tests.machine import machine

client = TestClient(app)
person, world = fixtures.person, test_slot_candidacy.world

MATCH = ("recipient_top_score: recipient=7, category_ids=[1, 2], content_score=9×1 + "
         "preference_score=38.7×10 = 396.0")


def _activity(person_id):
    with machine([fixtures.VIEW]) as headers:
        return client.get(f"/recipients/{person_id}/activity", headers=headers).json()


@pytest.mark.parametrize("stored, words", [
    (MATCH, "The best match of their interests and the content score."),
    (MATCH + " (tied at score 396.0 between 4 candidates, ordered randomly)",
     "The best match of their interests and the content score. Equal scores were put in random order."),
    ("recipient_top_score: recipient=7, category_ids=[], content_score=9×1 + preference_score=38.7×0 = 9.0",
     "The highest content score. Their interests counted for nothing here."),
    ("recipient_top_score: recipient=7, category_ids=[], content_score=9×0 + preference_score=38.7×10 = 387.0",
     "The best match of their interests."),
    ("top_score: highest scored content in category_ids=[3]", "The highest content score, whatever their interests."),
    ("top_score: highest scored content in category_ids=[3], rank 2",
     "Number 2 by content score, whatever their interests."),
    # Nothing we can read is never guessed at.
    ("recipient_top_score: something older", None),
    ("retired_strategy: whatever", None),
    ("", None),
    (None, None),
])
def test_a_stored_reason_in_plain_words(stored, words):
    assert explain(stored) == words


@pytest.mark.parametrize("name, words", [
    ("top_score", "The highest content score, whatever their interests."),
    ("recipient_top_score", "The best match of their interests and the content score."),
])
def test_what_a_strategy_writes_it_can_explain(db, world, name, words):
    """The words are read back out of the reason, so the two must stay in step."""
    from app.recipients.db_models import RecipientDB, SignalContributionDB

    world["make"]()
    slot = world["slots"]["email"]
    reader = RecipientDB(external_id=f"why-{uuid.uuid4()}", status="active")
    db.add(reader); db.flush()
    db.add(SignalContributionDB(recipient_id=reader.id, category_id=slot.candidate_filter["category_ids"][0],
                                contribution_type="manual", base_weight=20))
    db.flush()
    [pick] = get_strategy(name).rank(db, slot, reader.id)
    db.rollback()
    assert explain(pick.reason) == words


@pytest.fixture
def mail(db, person):
    """This brand's mail: sent through a group, one pick in it, opened and clicked."""
    from app.audience.db_models import AudienceGroupDB
    from app.campaigns.db_models import DecisionResolutionDB
    from app.content.db_models import CategoryDB
    from app.delivery.db_models import DeliveryExecutionDB
    from app.insight.db_models import EngagementEventDB
    from app.recipients.db_models import SignalContributionDB

    reader, made = person
    send, content, slot = made["sends"][0], made["content"][0], made["slots"][0]
    group = AudienceGroupDB(name=f"Families {uuid.uuid4().hex[:4]}", brand_id=send.brand_id)
    category = CategoryDB(name=f"Family {uuid.uuid4().hex[:4]}", type="main")
    db.add_all([group, category]); db.flush()
    send.audience_group_id = group.id
    choice = db.query(DecisionResolutionDB).filter_by(decision_slot_id=slot.id, recipient_id=reader.id).one()
    choice.reason = MATCH
    delivery = db.query(DeliveryExecutionDB).filter_by(send_instance_id=send.id).one()
    delivery.delivery_record = {"picks": [
        {"module_id": 1, "rank": 1, "decision_resolution_id": choice.id, "content_record_id": content.id}]}
    click = EngagementEventDB(delivery_execution_id=delivery.id, event_type="click",
                              event_data={"content_record_id": content.id})
    db.add(click); db.flush()
    db.add(SignalContributionDB(recipient_id=reader.id, category_id=category.id, contribution_type="click",
                                source="engagement", base_weight=3, event_id=click.id))
    db.commit()
    yield {"reader": reader, "group": group, "category": category, "content": content, "delivery": delivery,
           "choice": choice, "send": send}
    db.rollback()
    db.query(SignalContributionDB).filter_by(category_id=category.id).delete()
    db.query(EngagementEventDB).filter_by(delivery_execution_id=delivery.id).delete()
    send.audience_group_id = None; db.flush()
    db.delete(group); db.delete(category); db.commit()


def _mail(mail):
    [delivery] = _activity(mail["reader"].id)["deliveries"]
    return delivery


def test_a_mail_says_the_audience_the_choice_and_what_a_click_taught(mail):
    delivery = _mail(mail)
    assert (delivery["audience_group_id"], delivery["audience_group_name"]) == (mail["group"].id, mail["group"].name)
    assert delivery["choices"] == [{
        "content_record_id": mail["content"].id, "content_title": mail["content"].title,
        "why": "The best match of their interests and the content score."}]
    [click] = delivery["events"]
    assert click["content_title"] == mail["content"].title
    assert [c["category_name"] for c in click["contributions"]] == [mail["category"].name]


def test_a_choice_made_again_since_does_not_explain_the_old_mail(db, mail):
    """A resolution can be overwritten by a later run with other content; its
    reason is then about that content, not about what the mail carried."""
    from app.content.db_models import ContentRecordDB

    other = ContentRecordDB(title="other", content={}, status="active", brand_id=mail["send"].brand_id)
    db.add(other); db.flush()
    mail["choice"].content_record_id = other.id
    db.commit()
    try:
        [choice] = _mail(mail)["choices"]
        assert (choice["content_title"], choice["why"]) == (mail["content"].title, None)
    finally:
        mail["choice"].content_record_id = mail["content"].id
        db.delete(other); db.commit()


def test_a_mail_without_a_record_of_its_choices_says_nothing(db, mail):
    mail["delivery"].delivery_record = None
    mail["send"].audience_group_id = None
    db.commit()
    delivery = _mail(mail)
    assert delivery["choices"] == [] and delivery["audience_group_name"] is None


def test_who_they_are_and_why_they_opted_out(db, person, default_brand):
    from app.recipients.db_models import AddressabilityDB

    reader, _made = person
    reader.language = "de"
    db.add(AddressabilityDB(recipient_id=reader.id, channel="email", status="active", is_primary=True,
                            value={"email": "reader@example.invalid"}))
    record_consent(db, reader.id, "opted_out", default_brand.id, source="provider", purpose="marketing",
                   reason="bounced")
    try:
        body = _activity(reader.id)
        assert (body["language"], body["status"]) == ("de", "active")
        assert [(a["channel"], a["value"]) for a in body["addresses"]] == [("email", "reader@example.invalid")]
        assert "bounced" in [e["reason"] for e in body["consent_history"]]
        assert None in [e["reason"] for e in body["consent_history"]]
    finally:
        db.query(AddressabilityDB).filter_by(recipient_id=reader.id).delete(); db.commit()
