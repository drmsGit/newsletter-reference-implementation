"""Web Push intake, as the website's backend calls it (ADR-205 points 1, 2, 7;
task-428).

Driven through the JSON API with an integration credential, the way the
website's server will call it, so the permission, the brand header and the
route table are under test as well as the service.
"""
import base64
import uuid
from datetime import datetime, timedelta, timezone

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
    assert (event.wording, event.wording_accepted_at) == ("2026-12-v1", None), "the soft-ask wording is the consent proof"
    assert event.reason is None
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


# --- what proves a fresh opt-in after a refusal (task-447; ADR-205 addendum
# 2026-12-26): the time the visitor said yes, later than the last opt-out ---

def _refuse(db, person, brand_id=None):
    """An opt-out, and the moment the database gave it. That is when the
    transaction began, so one the test left open is ended first."""
    db.commit()
    event = record_consent(db, person.id, "opted_out", brand_id or ensure_default_brand(db).id,
                           source="test", channel="push", purpose="marketing")
    db.refresh(event)
    return event.created_at


def _statuses(db, person):
    db.expire_all()
    return [e.status for e in sorted(_push_events(db, person), key=lambda e: e.id)]


def test_repeating_an_old_sign_up_after_an_unsubscribe_grants_nothing(db):
    person = _person(db)
    endpoint = f"https://push.example.invalid/{uuid.uuid4().hex}"
    accepted = datetime.now(timezone.utc).isoformat()
    with machine([RECIPIENTS_PUSH_SUBSCRIBE]) as headers:
        first = _subscribe(headers, external_id=person.external_id, subscription=_subscription(endpoint),
                           accepted_at=accepted)
        _refuse(db, person)
        fresh_keys = _subscription(endpoint)
        again = _subscribe(headers, external_id=person.external_id, subscription=fresh_keys, accepted_at=accepted)

    assert first.json()["consent_status"] == "opted_in"
    assert again.status_code == 200, again.text
    assert (again.json()["consent_recorded"], again.json()["consent_status"]) == (False, "opted_out")
    assert _statuses(db, person) == ["opted_in", "opted_out"]
    [row] = _push_rows(db, person)
    assert (row.status, row.value["p256dh"]) == ("active", fresh_keys["keys"]["p256dh"]), "the keys are updated anyway"


def test_a_yes_later_than_the_unsubscribe_opts_in_again_and_keeps_its_time(db):
    person = _person(db)
    accepted = _refuse(db, person) + timedelta(milliseconds=1)
    with machine([RECIPIENTS_PUSH_SUBSCRIBE]) as headers:
        response = _subscribe(headers, external_id=person.external_id, accepted_at=accepted.isoformat())
    assert (response.json()["consent_recorded"], response.json()["consent_status"]) == (True, "opted_in")
    assert _statuses(db, person) == ["opted_out", "opted_in"]
    event = max(_push_events(db, person), key=lambda e: e.id)
    assert (event.wording, event.wording_accepted_at) == ("2026-12-v1", accepted)


@pytest.mark.parametrize("offset", [timedelta(0), None], ids=["the same moment", "no time sent"])
def test_a_yes_that_is_not_provably_later_leaves_the_refusal(db, offset):
    person = _person(db)
    refused = _refuse(db, person)
    body = {} if offset is None else {"accepted_at": (refused + offset).isoformat()}
    with machine([RECIPIENTS_PUSH_SUBSCRIBE]) as headers:
        response = _subscribe(headers, external_id=person.external_id, **body)
    assert response.json()["consent_recorded"] is False
    assert _statuses(db, person) == ["opted_out"]


def test_a_pending_consent_does_not_hide_an_earlier_refusal(db):
    person = _person(db)
    _refuse(db, person)
    record_consent(db, person.id, "pending", ensure_default_brand(db).id, source="test", channel="push",
                   purpose="marketing")
    with machine([RECIPIENTS_PUSH_SUBSCRIBE]) as headers:
        response = _subscribe(headers, external_id=person.external_id)
    assert (response.json()["consent_recorded"], response.json()["consent_status"]) == (False, "pending")


def test_a_pending_consent_alone_is_not_a_refusal(db):
    person = _person(db)
    record_consent(db, person.id, "pending", ensure_default_brand(db).id, source="test", channel="push",
                   purpose="marketing")
    with machine([RECIPIENTS_PUSH_SUBSCRIBE]) as headers:
        response = _subscribe(headers, external_id=person.external_id)
    assert (response.json()["consent_recorded"], response.json()["consent_status"]) == (True, "opted_in")


def test_a_refusal_of_email_does_not_block_a_first_push_sign_up(db):
    person = _person(db)
    record_consent(db, person.id, "opted_out", ensure_default_brand(db).id, source="test", channel="email",
                   purpose="marketing")
    with machine([RECIPIENTS_PUSH_SUBSCRIBE]) as headers:
        response = _subscribe(headers, external_id=person.external_id)
    assert response.json()["consent_recorded"] is True


def test_a_time_in_the_future_or_without_a_zone_is_refused_and_stores_nothing(db):
    person = _person(db)
    now = datetime.now(timezone.utc)
    with machine([RECIPIENTS_PUSH_SUBSCRIBE]) as headers:
        future = _subscribe(headers, external_id=person.external_id,
                            accepted_at=(now + timedelta(minutes=5)).isoformat())
        naive = _subscribe(headers, external_id=person.external_id, accepted_at="2026-12-20T10:00:00")
        assert (future.status_code, naive.status_code) == (422, 422)
        assert "future" in future.json()["detail"]
        assert _push_rows(db, person) == [] and _push_events(db, person) == []
        skewed = _subscribe(headers, external_id=person.external_id,
                            accepted_at=(datetime.now(timezone.utc) + timedelta(seconds=30)).isoformat())
    assert skewed.status_code == 200, "a clock half a minute ahead is tolerated"


# --- who holds a browser, and whether it is on (task-448; ADR-205 addendum
# 2026-12-26): only a later yes changes either ---

T0 = datetime(2026, 12, 20, 10, 0, tzinfo=timezone.utc)


def _at(minutes):
    return (T0 + timedelta(minutes=minutes)).isoformat()


def _states(db, *people):
    return [[r.status for r in _push_rows(db, person)] for person in people]


def _turn_off(headers, subscription):
    client.post(f"{URL}/unsubscribe", json={"endpoint": subscription["endpoint"]}, headers=headers)


def test_repeating_the_first_persons_sign_up_leaves_the_browser_with_the_second(db):
    anna, ben, browser = _person(db), _person(db), _subscription()
    with machine([RECIPIENTS_PUSH_SUBSCRIBE]) as headers:
        _subscribe(headers, external_id=anna.external_id, subscription=browser, accepted_at=_at(0))
        _subscribe(headers, external_id=ben.external_id, subscription=browser, accepted_at=_at(5))
        again = _subscribe(headers, external_id=anna.external_id, subscription=browser, accepted_at=_at(0))
    assert (again.status_code, again.json()["status"]) == (200, "invalid"), "the answer says it is not hers"
    assert _states(db, anna, ben) == [["invalid"], ["active"]]


@pytest.mark.parametrize("minutes", [0, 5], ids=["earlier", "the same moment"])
def test_a_sign_up_that_arrives_late_does_not_take_the_browser(db, minutes):
    anna, ben, browser = _person(db), _person(db), _subscription()
    with machine([RECIPIENTS_PUSH_SUBSCRIBE]) as headers:
        _subscribe(headers, external_id=ben.external_id, subscription=browser, accepted_at=_at(5))
        late = _subscribe(headers, external_id=anna.external_id, subscription=browser, accepted_at=_at(minutes))
        assert _states(db, anna, ben) == [["invalid"], ["active"]]
        _turn_off(headers, browser)
        _subscribe(headers, external_id=anna.external_id, subscription=browser, accepted_at=_at(minutes))
    assert late.json()["consent_recorded"] is True, "her yes counts, for her other browsers"
    assert _states(db, anna, ben) == [["invalid"], ["expired"]], "nor once he has turned it off"


def test_a_later_yes_moves_the_browser_back(db):
    anna, ben, browser = _person(db), _person(db), _subscription()
    with machine([RECIPIENTS_PUSH_SUBSCRIBE]) as headers:
        for person, minutes in ((anna, 0), (ben, 5), (anna, 10)):
            _subscribe(headers, external_id=person.external_id, subscription=browser, accepted_at=_at(minutes))
        assert _states(db, anna, ben) == [["active"], ["invalid"]]
        _subscribe(headers, external_id=ben.external_id, subscription=browser, accepted_at=_at(5))
    assert _states(db, anna, ben) == [["active"], ["invalid"]]


def test_a_browser_turned_off_comes_back_only_for_a_later_yes(db):
    person, browser = _person(db), _subscription()
    with machine([RECIPIENTS_PUSH_SUBSCRIBE]) as headers:
        _subscribe(headers, external_id=person.external_id, subscription=browser, accepted_at=_at(0))
        _turn_off(headers, browser)
        fresh = _subscription(browser["endpoint"])
        repeated = _subscribe(headers, external_id=person.external_id, subscription=fresh, accepted_at=_at(0))
        [row] = _push_rows(db, person)
        assert (repeated.json()["status"], row.status) == ("expired", "expired")
        assert row.value["p256dh"] == fresh["keys"]["p256dh"], "the keys are updated anyway"
        _subscribe(headers, external_id=person.external_id, subscription=browser, accepted_at=_at(5))
    assert _states(db, person) == [["active"]]


def test_a_browser_stored_without_a_time_moves_to_a_yes_that_has_one(db):
    anna, ben, browser = _person(db), _person(db), _subscription()
    with machine([RECIPIENTS_PUSH_SUBSCRIBE]) as headers:
        _subscribe(headers, external_id=anna.external_id, subscription=browser)
        _subscribe(headers, external_id=ben.external_id, subscription=browser, accepted_at=_at(5))
    assert _states(db, anna, ben) == [["invalid"], ["active"]]


def test_moving_on_keeps_the_record_that_the_first_person_turned_it_off(db):
    anna, ben, browser = _person(db), _person(db), _subscription()
    with machine([RECIPIENTS_PUSH_SUBSCRIBE]) as headers:
        _subscribe(headers, external_id=anna.external_id, subscription=browser, accepted_at=_at(0))
        _turn_off(headers, browser)
        _subscribe(headers, external_id=ben.external_id, subscription=browser, accepted_at=_at(5))
    assert _states(db, anna, ben) == [["expired"], ["active"]]


def test_an_older_or_timeless_repeat_by_the_holder_keeps_the_newest_yes(db):
    person, browser = _person(db), _subscription()
    fresh = _subscription(browser["endpoint"])
    with machine([RECIPIENTS_PUSH_SUBSCRIBE]) as headers:
        _subscribe(headers, external_id=person.external_id, subscription=browser, accepted_at=_at(5))
        _subscribe(headers, external_id=person.external_id, subscription=browser, accepted_at=_at(0))
        _subscribe(headers, external_id=person.external_id, subscription=fresh)
    [row] = _push_rows(db, person)
    assert (row.status, row.value["p256dh"]) == ("active", fresh["keys"]["p256dh"])
    assert datetime.fromisoformat(row.value["accepted_at"]) == T0 + timedelta(minutes=5)


def test_without_a_time_the_last_sign_up_wins_and_the_holder_can_repeat_it(db):
    anna, ben, browser = _person(db), _person(db), _subscription()
    with machine([RECIPIENTS_PUSH_SUBSCRIBE]) as headers:
        _subscribe(headers, external_id=ben.external_id, subscription=browser, accepted_at=_at(5))
        _subscribe(headers, external_id=anna.external_id, subscription=browser)
        assert _states(db, anna, ben) == [["active"], ["invalid"]]
        # Hers already, so an older time takes nothing away from her.
        _subscribe(headers, external_id=anna.external_id, subscription=browser, accepted_at=_at(0))
    assert _states(db, anna, ben) == [["active"], ["invalid"]]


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
