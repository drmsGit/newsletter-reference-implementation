"""An earlier Web Push refusal belongs to its brand (task-447)."""

from app.auth.permissions import RECIPIENTS_PUSH_SUBSCRIBE
from app.auth.service import ensure_default_brand
from tests import test_push_intake as fixtures
from tests.machine import machine


db = fixtures.db


def test_a_refusal_on_one_brand_does_not_block_another_brand(db, temp_brand):
    person = fixtures._person(db)
    refusing_brand = ensure_default_brand(db)
    other_brand = temp_brand()
    fixtures._refuse(db, person, refusing_brand.id)

    with machine([RECIPIENTS_PUSH_SUBSCRIBE], brand_id=other_brand.id) as headers:
        response = fixtures._subscribe(headers, external_id=person.external_id)

    assert response.status_code == 200, response.text
    assert response.json()["consent_recorded"] is True
    assert response.json()["consent_status"] == "opted_in"
    db.expire_all()
    assert {(event.brand_id, event.status) for event in fixtures._push_events(db, person)} == {
        (refusing_brand.id, "opted_out"),
        (other_brand.id, "opted_in"),
    }
