"""Recipients carry gender, first name and last name (task-365; ADR-199).

The fields personalisation reads are real columns, written through the
recipients API that a CRM sync calls. Gender is female, male, diverse or
empty. A sync that leaves a field out keeps what it holds; one that sends null
clears it. A value the platform cannot use is ignored, cleared and named in the
answer, and the rest of the call is saved (task-446; ADR-199 addendum
2026-12-26): a consent change can arrive in the same call.
"""
import logging
import uuid

import pytest

from app.recipients.db_models import ConsentEventDB, RecipientDB
from app.recipients.service import clean_personal_fields, create_recipient
from tests import test_render_skip as fixtures
from tests.test_api_guard import signed_in

db = fixtures.db
world = fixtures.world


def _post(db, world, **fields):
    external_id = fields.pop("external_id", None) or f"t365-{uuid.uuid4().hex[:8]}"
    with signed_in(db) as (client, _token, csrf):
        response = client.post("/recipients/", headers={"X-CSRF-Token": csrf}, json={
            "brand_id": world["brand"].id, "external_id": external_id,
            "address": f"{external_id}@example.invalid", **fields})
    if response.status_code == 200:
        world["made"]["people"].append(response.json()["id"])
    return response


def test_the_api_takes_and_returns_the_three_fields(db, world):
    response = _post(db, world, gender="female", first_name="Anna", last_name="Müller")
    assert response.status_code == 200, response.text
    body = response.json()
    assert (body["gender"], body["first_name"], body["last_name"]) == ("female", "Anna", "Müller")


def _consents(db, person_id):
    db.rollback()
    return [e.status for e in
            db.query(ConsentEventDB).filter_by(recipient_id=person_id).order_by(ConsentEventDB.id)]


@pytest.mark.parametrize("unusable, named", [
    ({"gender": "Mr"}, ["gender"]),
    ({"gender": 1}, ["gender"]),
    ({"first_name": "x" * 256}, ["first_name"]),
    ({"last_name": 3}, ["last_name"]),
    ({"attributes": {"Phone_private": "0123", "segment": "gold"}}, ["attributes.Phone_private"]),
    ({"gender": "Mr", "attributes": {"iban": "DE1"}}, ["gender", "attributes.iban"]),
], ids=["gender", "gender code", "long name", "name not text", "blocked attribute", "two at once"])
def test_an_unusable_field_never_costs_the_unsubscribe_in_the_same_call(db, world, unusable, named):
    first = _post(db, world, consent_status="opted_in").json()
    response = _post(db, world, external_id=first["external_id"], consent_status="opted_out", **unusable)
    assert response.status_code == 200, response.text
    assert _consents(db, first["id"]) == ["opted_in", "opted_out"]
    assert response.json()["ignored_fields"] == named


def test_an_unusable_value_clears_the_old_one_and_keeps_the_rest(db, world):
    first = _post(db, world, gender="female", first_name="Anna", last_name="Berg").json()
    body = _post(db, world, external_id=first["external_id"], gender="Mr", first_name="y" * 256,
                 last_name="Koch").json()
    assert (body["gender"], body["first_name"], body["last_name"]) == (None, None, "Koch")


def test_a_blocked_attribute_is_not_stored_and_the_others_are(db, world):
    body = _post(db, world, attributes={"phone": "0123", "segment": "gold"}).json()
    assert body["attributes"] == {"segment": "gold"}
    db.rollback()
    assert db.get(RecipientDB, body["id"]).attributes == {"segment": "gold"}


def test_the_value_is_repeated_nowhere(db, world, caplog):
    with caplog.at_level(logging.INFO):
        response = _post(db, world, gender="Zeppelin", attributes={"phone": "0176-secret"})
    said = [r.getMessage() for r in caplog.records if r.name == "app.recipients.service"]
    assert len(said) == 1 and "gender" in said[0] and "attributes.phone" in said[0]
    for text in [response.text, *said]:
        assert "Zeppelin" not in text and "0176-secret" not in text


@pytest.mark.parametrize("sent, kept", [("Female", "female"), (" MALE ", "male"), ("", None), ("  ", None)])
def test_capitals_spaces_and_an_empty_gender_are_understood(db, world, sent, kept):
    body = _post(db, world, gender=sent).json()
    assert (body["gender"], body["ignored_fields"]) == (kept, [])


def test_a_name_of_exactly_255_characters_is_kept(db, world):
    body = _post(db, world, first_name="x" * 255).json()
    assert (body["first_name"], body["ignored_fields"]) == ("x" * 255, [])


def test_a_sync_that_leaves_them_out_keeps_them_and_null_clears(db, world):
    first = _post(db, world, gender="male", first_name="Jan", last_name="de Vries").json()
    again = _post(db, world, external_id=first["external_id"]).json()
    assert (again["gender"], again["first_name"], again["last_name"]) == ("male", "Jan", "de Vries")
    cleared = _post(db, world, external_id=first["external_id"], last_name=None).json()
    assert (cleared["first_name"], cleared["last_name"]) == ("Jan", None)


def test_text_is_trimmed_and_empty_is_none():
    assert clean_personal_fields({"first_name": "  Anna ", "last_name": "", "gender": ""}) == (
        {"first_name": "Anna", "last_name": None, "gender": None}, [])


def test_a_field_that_does_not_exist_is_the_callers_mistake(db, world):
    external_id = f"t365-{uuid.uuid4().hex[:8]}"
    with pytest.raises(ValueError):
        create_recipient(db, world["brand"].id, external_id, personal={"nickname": "A"})
    db.rollback()
    assert db.query(RecipientDB).filter(RecipientDB.external_id == external_id).count() == 0
