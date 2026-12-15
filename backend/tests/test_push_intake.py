"""Web Push intake, as the website's backend calls it (ADR-205 points 1, 2, 7;
task-428).

Driven through the JSON API with an integration credential, the way the
website's server will call it, so the permission, the brand header and the
route table are under test as well as the service.
"""
import base64
import uuid

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi.testclient import TestClient

from app.audit.db_models import AuditEventDB as AuditLogDB
from app.auth.permissions import RECIPIENTS_MANAGE, RECIPIENTS_PUSH_SUBSCRIBE
from app.auth.service import ensure_default_brand
from app.database import SessionLocal
from app.recipients.consent import record_consent
from app.recipients.db_models import AddressabilityDB, ConsentEventDB, RecipientDB
from main import app
from tests.machine import machine

client = TestClient(app)
URL = "/recipients/push-subscriptions"
TAG = f"pi{uuid.uuid4().hex[:6]}"


def _b64url(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def _subscription(endpoint=None) -> dict:
    """What a browser's `PushSubscription.toJSON()` returns."""
    key = ec.generate_private_key(ec.SECP256R1()).public_key().public_bytes(
        serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
    return {"endpoint": endpoint or f"https://push.example.invalid/{uuid.uuid4().hex}",
            "keys": {"p256dh": _b64url(key), "auth": _b64url(b"0123456789abcdef")}}


@pytest.fixture
def db():
    session = SessionLocal()
    made: list[int] = []
    session.made = made
    try:
        yield session
    finally:
        session.rollback()
        session.query(AuditLogDB).filter(AuditLogDB.subject_type == "recipient",
                                         AuditLogDB.subject_id.in_(made)).delete(synchronize_session=False)
        session.query(ConsentEventDB).filter(ConsentEventDB.recipient_id.in_(made)).delete(synchronize_session=False)
        session.query(AddressabilityDB).filter(AddressabilityDB.recipient_id.in_(made)).delete(synchronize_session=False)
        session.query(RecipientDB).filter(RecipientDB.id.in_(made)).delete(synchronize_session=False)
        session.commit()
        session.close()


def _person(db, email=None):
    person = RecipientDB(external_id=f"{TAG}-{uuid.uuid4().hex[:8]}", status="active")
    db.add(person); db.flush()
    db.add(AddressabilityDB(recipient_id=person.id, channel="email", status="active", is_primary=True,
                            value={"email": email or f"{uuid.uuid4().hex[:8]}@example.invalid"}))
    db.commit()
    db.made.append(person.id)
    return person


def _push_rows(db, person):
    db.expire_all()
    return db.query(AddressabilityDB).filter_by(recipient_id=person.id, channel="push").all()


def _push_events(db, person):
    return db.query(ConsentEventDB).filter_by(recipient_id=person.id, channel="push").all()


def _subscribe(headers, **body):
    body.setdefault("subscription", _subscription())
    body.setdefault("consent_wording", "2026-12-v1")
    return client.post(URL, json=body, headers=headers)


def test_a_subscription_becomes_a_push_address_with_its_opt_in(db):
    person = _person(db)
    subscription = _subscription()
    with machine([RECIPIENTS_PUSH_SUBSCRIBE]) as headers:
        response = _subscribe(headers, external_id=person.external_id, subscription=subscription)

    assert response.status_code == 200, response.text
    assert response.json()["consent_recorded"] is True
    [row] = _push_rows(db, person)
    assert row.status == "active"
    assert row.value == {"token": subscription["endpoint"], "platform": "webpush",
                         "p256dh": subscription["keys"]["p256dh"], "auth": subscription["keys"]["auth"]}
    [event] = _push_events(db, person)
    assert (event.status, event.purpose, event.source) == ("opted_in", "marketing", "web_push")
    assert event.brand_id == ensure_default_brand(db).id
    assert "2026-12-v1" in event.note, "the soft-ask wording is the consent proof"
    audit = db.query(AuditLogDB).filter_by(subject_type="recipient", subject_id=person.id).all()
    assert [a.actor_type for a in audit] == ["integration"], "the audit row names the integration"


def test_the_person_can_be_named_by_email(db):
    person = _person(db, email=f"Anna.{uuid.uuid4().hex[:6]}@Example.invalid")
    email = db.query(AddressabilityDB).filter_by(recipient_id=person.id, channel="email").one().value["email"]
    with machine([RECIPIENTS_PUSH_SUBSCRIBE]) as headers:
        response = _subscribe(headers, email=email.lower())
    assert response.status_code == 200, response.text
    assert response.json()["external_id"] == person.external_id


def test_the_same_browser_again_updates_and_a_second_device_records_no_new_consent(db):
    person = _person(db)
    endpoint = f"https://push.example.invalid/{uuid.uuid4().hex}"
    with machine([RECIPIENTS_PUSH_SUBSCRIBE]) as headers:
        _subscribe(headers, external_id=person.external_id, subscription=_subscription(endpoint))
        again = _subscribe(headers, external_id=person.external_id, subscription=_subscription(endpoint))
        phone = _subscribe(headers, external_id=person.external_id)

    assert again.json()["consent_recorded"] is False and phone.json()["consent_recorded"] is False
    rows = _push_rows(db, person)
    assert len(rows) == 2, "one row per endpoint: the laptop once, the phone once"
    assert len(_push_events(db, person)) == 1


def test_an_expired_subscription_comes_back(db):
    person = _person(db)
    subscription = _subscription()
    with machine([RECIPIENTS_PUSH_SUBSCRIBE]) as headers:
        _subscribe(headers, external_id=person.external_id, subscription=subscription)
        [row] = _push_rows(db, person)
        row.status = "expired"; db.commit()
        _subscribe(headers, external_id=person.external_id, subscription=subscription)
    assert [r.status for r in _push_rows(db, person)] == ["active"]


def test_a_browser_that_changes_hands_moves_to_the_new_person(db):
    anna, ben = _person(db), _person(db)
    subscription = _subscription()
    with machine([RECIPIENTS_PUSH_SUBSCRIBE]) as headers:
        _subscribe(headers, external_id=anna.external_id, subscription=subscription)
        _subscribe(headers, external_id=ben.external_id, subscription=subscription)
    assert [r.status for r in _push_rows(db, anna)] == ["invalid"], "marked, never deleted"
    assert [r.status for r in _push_rows(db, ben)] == ["active"]


def test_a_withdrawn_push_consent_is_granted_again_on_subscribe(db):
    person = _person(db)
    brand = ensure_default_brand(db).id
    record_consent(db, person.id, "opted_out", brand, source="test", channel="push", purpose="marketing")
    with machine([RECIPIENTS_PUSH_SUBSCRIBE]) as headers:
        response = _subscribe(headers, external_id=person.external_id)
    assert response.json()["consent_recorded"] is True


def test_unsubscribe_expires_the_address_and_writes_no_opt_out(db):
    person = _person(db)
    subscription, phone = _subscription(), _subscription()
    with machine([RECIPIENTS_PUSH_SUBSCRIBE]) as headers:
        _subscribe(headers, external_id=person.external_id, subscription=subscription)
        _subscribe(headers, external_id=person.external_id, subscription=phone)
        response = client.post(f"{URL}/unsubscribe", json={"endpoint": subscription["endpoint"]}, headers=headers)
        nobody = client.post(f"{URL}/unsubscribe", json={"endpoint": "https://push.example.invalid/none"},
                             headers=headers)

    assert response.status_code == 200 and response.json()[0]["status"] == "expired"
    assert nobody.status_code == 200 and nobody.json() == []
    statuses = {r.value["token"]: r.status for r in _push_rows(db, person)}
    assert statuses == {subscription["endpoint"]: "expired", phone["endpoint"]: "active"}
    assert [e.status for e in _push_events(db, person)] == ["opted_in"]


def test_an_unknown_person_is_refused_not_created(db):
    with machine([RECIPIENTS_PUSH_SUBSCRIBE]) as headers:
        response = _subscribe(headers, external_id=f"{TAG}-nobody")
    assert response.status_code == 404
    assert "CRM" in response.json()["detail"]


def test_an_email_two_people_share_is_refused(db):
    shared = f"team-{uuid.uuid4().hex[:6]}@example.invalid"
    _person(db, email=shared), _person(db, email=shared)
    with machine([RECIPIENTS_PUSH_SUBSCRIBE]) as headers:
        response = _subscribe(headers, email=shared)
    assert response.status_code == 409


def test_both_or_neither_name_is_refused(db):
    person = _person(db)
    with machine([RECIPIENTS_PUSH_SUBSCRIBE]) as headers:
        neither = _subscribe(headers)
        both = _subscribe(headers, external_id=person.external_id, email="x@example.invalid")
    assert (neither.status_code, both.status_code) == (422, 422)


@pytest.mark.parametrize("broken", [
    {"endpoint": "http://push.example.invalid/x"},
    {"keys": {"p256dh": _b64url(b"\x04" + b"x" * 10), "auth": _b64url(b"0123456789abcdef")}},
    {"keys": {"p256dh": _b64url(b"\x04" + b"x" * 64), "auth": _b64url(b"short")}},
])
def test_a_subscription_that_could_never_be_sent_to_is_refused(db, broken):
    person = _person(db)
    with machine([RECIPIENTS_PUSH_SUBSCRIBE]) as headers:
        response = _subscribe(headers, external_id=person.external_id, subscription={**_subscription(), **broken})
    assert response.status_code == 422
    assert _push_rows(db, person) == []


def test_it_needs_its_own_permission(db):
    """`recipients.manage` alone is not enough: the route sits above the broad
    `/recipients/` prefix in the policy table."""
    person = _person(db)
    with machine([RECIPIENTS_MANAGE]) as headers:
        response = _subscribe(headers, external_id=person.external_id)
    assert response.status_code == 403
    assert _push_rows(db, person) == []


def test_the_public_key_is_handed_out(monkeypatch):
    monkeypatch.setenv("VAPID_PUBLIC_KEY", "BPublicKeyForTests")
    with machine([RECIPIENTS_PUSH_SUBSCRIBE]) as headers:
        response = client.get(f"{URL}/vapid-public-key", headers=headers)
    assert response.status_code == 200 and response.json() == {"public_key": "BPublicKeyForTests"}


def test_no_public_key_means_no_push(monkeypatch):
    monkeypatch.delenv("VAPID_PUBLIC_KEY", raising=False)
    with machine([RECIPIENTS_PUSH_SUBSCRIBE]) as headers:
        response = client.get(f"{URL}/vapid-public-key", headers=headers)
    assert response.status_code == 503
