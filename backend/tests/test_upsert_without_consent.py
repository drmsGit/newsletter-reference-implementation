"""A recipient create or update that does not mention consent leaves it alone
(task-449; ADR-150 point 5, ADR-163 point 1).

Consent left out used to be read as "pending", so an update that changed a
name took an opted-in person out of every audience, and a connection allowed
to import contacts but not consent was refused every time.
"""
import uuid

import pytest
from fastapi.testclient import TestClient

from app.audit.db_models import AuditEventDB
from app.auth.permissions import RECIPIENTS_CONSENT, RECIPIENTS_MANAGE
from app.auth.service import ensure_default_brand
from app.recipients.db_models import ConsentEventDB, RecipientDB
from main import app
from tests import test_push_intake
from tests.machine import machine

client = TestClient(app)
db = test_push_intake.db
BOTH = [RECIPIENTS_MANAGE, RECIPIENTS_CONSENT]


def _save(db, headers, external_id=None, **fields):
    external_id = external_id or f"t449-{uuid.uuid4().hex[:8]}"
    fields.setdefault("brand_id", ensure_default_brand(db).id)
    response = client.post("/recipients/", headers=headers, json={
        "external_id": external_id, "address": f"{external_id}@example.invalid", **fields})
    if response.status_code == 200:
        db.made.append(response.json()["id"])
    return response


def _statuses(db, person_id):
    db.rollback()
    return [e.status for e in
            db.query(ConsentEventDB).filter_by(recipient_id=person_id).order_by(ConsentEventDB.id)]


@pytest.mark.parametrize("before", ["opted_in", "opted_out"])
@pytest.mark.parametrize("consent", [{}, {"consent_status": None}], ids=["left out", "null"])
def test_an_update_without_consent_leaves_it_as_it_was(db, before, consent):
    with machine(BOTH) as headers:
        first = _save(db, headers, consent_status=before).json()
        response = _save(db, headers, external_id=first["external_id"], last_name="Koch", **consent)
    assert response.status_code == 200, response.text
    assert (response.json()["last_name"], response.json()["email_consent_status"]) == ("Koch", before)
    assert _statuses(db, first["id"]) == [before]


def test_a_new_person_without_consent_has_no_event_and_is_not_opted_in(db):
    with machine(BOTH) as headers:
        body = _save(db, headers).json()
    assert body["email_consent_status"] == "pending"
    assert not any(cell["consenting"] for cell in body["consent"])
    assert _statuses(db, body["id"]) == []
    assert db.query(AuditEventDB).filter_by(subject_type="recipient", subject_id=body["id"],
                                            action="consent.recorded").count() == 0


def test_a_pending_the_crm_states_is_recorded(db):
    with machine(BOTH) as headers:
        first = _save(db, headers, consent_status="opted_in").json()
        _save(db, headers, external_id=first["external_id"], consent_status="pending")
    assert _statuses(db, first["id"]) == ["opted_in", "pending"]


def test_a_contacts_only_connection_imports_contacts_but_no_consent(db):
    with machine([RECIPIENTS_MANAGE]) as headers:
        contact = _save(db, headers)
        asserted = {status: _save(db, headers, consent_status=status).status_code
                    for status in ("opted_in", "opted_out", "pending")}
    assert contact.status_code == 200, contact.text
    assert asserted == {"opted_in": 403, "opted_out": 403, "pending": 403}


def test_a_contacts_only_connection_cannot_ask_about_another_brand(db):
    """The answer shows the person's consent for the brand in the body."""
    other = ensure_default_brand(db).id + 999_999
    external_id = f"t449-{uuid.uuid4().hex[:8]}"
    with machine([RECIPIENTS_MANAGE]) as headers:
        response = _save(db, headers, external_id=external_id, brand_id=other)
    assert response.status_code == 409
    db.rollback()
    assert db.query(RecipientDB).filter_by(external_id=external_id).count() == 0


def test_an_unknown_consent_value_is_still_refused(db):
    with machine(BOTH) as headers:
        assert _save(db, headers, consent_status="yes").status_code == 422
