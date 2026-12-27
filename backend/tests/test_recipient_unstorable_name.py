"""An unusable CRM name must leave a simultaneous opt-out intact (task-446)."""

from tests import test_recipient_personal_fields as fixtures


db = fixtures.db
world = fixtures.world


def test_a_name_postgres_cannot_store_does_not_lose_an_unsubscribe(db, world):
    initial = fixtures._post(db, world, first_name="Anna", consent_status="opted_in")
    assert initial.status_code == 200, initial.text
    recipient = initial.json()

    response = fixtures._post(
        db,
        world,
        external_id=recipient["external_id"],
        first_name="An\x00na",
        consent_status="opted_out",
    )

    assert response.status_code == 200, response.text
    assert response.json()["ignored_fields"] == ["first_name"]
    assert response.json()["first_name"] is None
    assert fixtures._consents(db, recipient["id"]) == ["opted_in", "opted_out"]
