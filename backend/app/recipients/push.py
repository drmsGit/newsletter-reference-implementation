"""Web Push intake: a browser's subscription becomes a push address (ADR-205
points 1, 2 and 7; task-428).

The visitor allows notifications on the website; the browser hands the site a
`PushSubscription`; the website's **backend** passes it here with an
integration credential holding `recipients.push_subscribe` for the brand. Never
from a browser (ADR-205 point 1, the ADR-203 pattern), so the machine key stays
on the website's server.

**Known people only, for now.** The person is named by the CRM's id or by an
email address they already have here. A visitor the platform does not know is
refused, not created: creating a person in the CRM with no email is not in the
CRM contract yet (task-430), and ADR-167 point 1 still holds — no recipient the
CRM does not own.

What a subscription writes:
  - one `push` address per endpoint, `{"token": endpoint, "platform":
    "webpush", "p256dh", "auth"}` (ADR-205 point 2), and `accepted_at` when
    the website sent it. The endpoint is the identity: a repeat updates the
    keys. **Who holds the browser, and whether it is on, changes only for a
    later yes** (ADR-205 addendum 2026-12-26, task-448): then an expired row
    comes back active, and an endpoint another person held moves to this one.
    Without a time a repeat looks like a new sign-up, so the last one wins.
  - a (brand, push, marketing) opt-in, source `web_push`, only when the latest
    push consent for the brand is not already a grant: a second device is a
    new address, not a new consent. The proof is the event's time, the audit
    row's actor (the integration) and, in `wording` and
    `wording_accepted_at`, the soft ask the visitor accepted and when. No IP address (ADR-203 point 10).
  - **after an opt-out, only when the visitor said yes later than it**
    (`accepted_at`; ADR-205 addendum 2026-12-26, task-447). A website repeats a
    subscription when a reply is lost or the browser's keys change, and a
    repeat carries the old time, so it cannot undo an unsubscribe. No time, or
    the same moment, leaves the refusal standing, and so does a yes already
    recorded, whatever its time (addendum 2026-12-27, task-464). The keys are
    stored either way.

An unsubscribe marks that address expired and writes no opt-out: the person's
other devices keep their push, the same reading as a push service's 410
(ADR-205 point 5).
"""
import base64
import hashlib
import os
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, text
from sqlalchemy.orm import Session

from app.recipients.consent import (
    CONSENTING_STATUS, latest_consent_event, latest_consent_status, one_at_a_time, record_consent,
)
from app.recipients.db_models import AddressabilityDB, ConsentEventDB, RecipientDB

CHANNEL = "push"
PLATFORM = "webpush"
PURPOSE = "marketing"
SOURCE = "web_push"
#: How far ahead of ours the website's clock may be. Small on purpose: within
#: it, the repeat of a sign-up that never arrived still beats an unsubscribe
#: made in the same minute. One that did arrive is recognised.
CLOCK_TOLERANCE = timedelta(minutes=1)
#: The first of an advisory lock's two numbers, as in `delivery/queue.py`; the
#: second stands for the browser. Any number works that nothing else here uses.
BROWSER_LOCK = 20501


class PushIntakeError(ValueError):
    """A request this intake refuses, with the HTTP status that says why."""

    def __init__(self, status_code: int, detail: str):
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


def _b64url_decode(value: str) -> bytes | None:
    try:
        return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))
    except (ValueError, TypeError):
        return None


def _validate_subscription(endpoint: str, p256dh: str, auth: str) -> None:
    """Refused here rather than stored and failing at every send: a push
    service endpoint is https, the browser key an uncompressed P-256 point
    (65 bytes, first byte 0x04) and the auth secret 16 bytes (RFC 8291)."""
    if not endpoint.startswith("https://"):
        raise PushIntakeError(422, "the subscription endpoint must be an https URL")
    point = _b64url_decode(p256dh)
    if point is None or len(point) != 65 or point[0] != 0x04:
        raise PushIntakeError(422, "keys.p256dh is not a P-256 public key")
    secret = _b64url_decode(auth)
    if secret is None or len(secret) != 16:
        raise PushIntakeError(422, "keys.auth is not a 16-byte secret")


def find_person(db: Session, *, external_id: str | None, email: str | None) -> RecipientDB:
    """The recipient a subscription belongs to, by the CRM's id or by an email
    address they have here — exactly one of the two."""
    if bool(external_id) == bool(email):
        raise PushIntakeError(422, "name the person by exactly one of external_id or email")
    if external_id:
        person = db.query(RecipientDB).filter(RecipientDB.external_id == external_id).first()
    else:
        # Distinct ids, not rows: a recipient row has JSON columns, which
        # Postgres cannot compare for DISTINCT.
        ids = [rid for (rid,) in (
            db.query(AddressabilityDB.recipient_id)
            .filter(
                AddressabilityDB.channel == "email",
                AddressabilityDB.status == "active",
                func.lower(AddressabilityDB.value["email"].as_string()) == email.strip().lower(),
            )
            .distinct()
            .limit(2)
            .all()
        )]
        # Two people may share an inbox (ADR-163's 2026-09-12 addendum point
        # 3); guessing which one subscribed would put a device on the wrong
        # person.
        if len(ids) > 1:
            raise PushIntakeError(409, "more than one person has this email address; name them by external_id")
        person = db.get(RecipientDB, ids[0]) if ids else None
    if person is None:
        raise PushIntakeError(
            404, "no such person here; they must exist in the CRM and reach the platform through the sync first")
    return person


def _one_at_a_time_per_browser(db: Session, endpoint: str) -> None:
    """Hold this browser until the transaction ends: whoever signs up or
    unsubscribes in it next waits, and then sees who has it (task-459). A lock
    on the rows would not do, because a new browser has none yet. Two browsers
    that share a number only wait for each other."""
    number = int.from_bytes(hashlib.sha256(endpoint.encode()).digest()[:4], signed=True)
    db.execute(text("SELECT pg_advisory_xact_lock(:kind, :browser)"), {"kind": BROWSER_LOCK, "browser": number})


def _rows_for_endpoint(db: Session, endpoint: str) -> list[AddressabilityDB]:
    return (
        db.query(AddressabilityDB)
        .filter(
            AddressabilityDB.channel == CHANNEL,
            AddressabilityDB.value["token"].as_string() == endpoint,
        )
        .all()
    )


def _is_fresh_opt_in(db: Session, recipient_id: int, brand_id: int, accepted_at: datetime | None,
                     known: datetime | None) -> bool:
    """Whether this yes may become a grant: nobody refused before, or the yes
    is later than the last refusal and not one we already have. The last
    *refusal*, not the latest event: a `pending` written after an opt-out does
    not lift it.

    A clock ahead of ours makes a repeat look later than the refusal
    (task-464), so a yes is also looked up: by its time in the consent events,
    and by `known`, the person's last yes in this browser. A second device's
    yes is only there, because it writes no event."""
    refusal = latest_consent_event(db, recipient_id, brand_id, channel=CHANNEL, purpose=PURPOSE, status="opted_out")
    if refusal is None:
        return True
    if accepted_at is None or accepted_at <= refusal.created_at or (known and accepted_at <= known):
        return False
    return not db.query(ConsentEventDB.id).filter(
        ConsentEventDB.recipient_id == recipient_id, ConsentEventDB.brand_id == brand_id,
        ConsentEventDB.channel == CHANNEL, ConsentEventDB.purpose == PURPOSE,
        ConsentEventDB.wording_accepted_at == accepted_at,
    ).first()


def _accepted(row: AddressabilityDB) -> datetime | None:
    """When this row's person said yes in this browser, if the website said."""
    stored = (row.value or {}).get("accepted_at")
    return datetime.fromisoformat(stored) if stored else None


def _takes_browser(rows: list[AddressabilityDB], accepted_at: datetime | None) -> bool:
    """Whether this yes is later than every yes known for the browser. A time
    that is missing on either side proves nothing, and the last one wins."""
    if accepted_at is None:
        return True
    return all(known is None or accepted_at > known for known in map(_accepted, rows))


def subscribe(
    db: Session,
    brand_id: int,
    *,
    external_id: str | None,
    email: str | None,
    endpoint: str,
    p256dh: str,
    auth: str,
    consent_wording: str,
    accepted_at: datetime | None = None,
    actor: tuple[str, int | None] | None,
) -> tuple[RecipientDB, AddressabilityDB, bool, str]:
    """Store the subscription and, when it is one, the push opt-in. Returns the
    person, their address row, whether a consent event was written, and the
    push consent they now have."""
    from app.recipients.service import _audit_consent

    _validate_subscription(endpoint, p256dh, auth)
    if accepted_at is not None and accepted_at > datetime.now(timezone.utc) + CLOCK_TOLERANCE:
        raise PushIntakeError(422, "accepted_at is in the future; send the time the visitor accepted")
    person = find_person(db, external_id=external_id, email=email)
    value = {"token": endpoint, "platform": PLATFORM, "p256dh": p256dh, "auth": auth}

    # Before the person's own lock below, always in this order, so two requests
    # never hold what the other one needs.
    _one_at_a_time_per_browser(db, endpoint)
    rows = _rows_for_endpoint(db, endpoint)
    mine = next((row for row in rows if row.recipient_id == person.id), None)
    takes = _takes_browser(rows, accepted_at)
    known = _accepted(mine) if mine else None
    newest = max((t for t in (accepted_at, known) if t), default=None)
    if newest:
        value["accepted_at"] = newest.astimezone(timezone.utc).isoformat()
    if mine is None:
        # Somebody said yes in this browser after them: the row records that it
        # was theirs once, and is never sent to.
        mine = AddressabilityDB(recipient_id=person.id, channel=CHANNEL, value=value, status="invalid")
        db.add(mine)
    mine.value = value
    # Not taking it leaves every status alone, so the holder's own older repeat
    # updates the keys and costs them nothing.
    if takes:
        for row in rows:
            if row is not mine and row.status == "active":
                # The browser subscribed for someone else now. Marked, not
                # deleted, so what was addressable when stays readable
                # (ADR-163 point 2).
                row.status = "invalid"
        mine.status = "active"

    # Before looking for a refusal: one saved after the look must come later.
    one_at_a_time(db, person.id)
    status = latest_consent_status(db, person.id, brand_id, channel=CHANNEL, purpose=PURPOSE)
    record = status != CONSENTING_STATUS and _is_fresh_opt_in(db, person.id, brand_id, accepted_at, known)
    if record:
        status = CONSENTING_STATUS
        record_consent(
            db, person.id, status, brand_id, source=SOURCE, channel=CHANNEL, purpose=PURPOSE,
            wording=consent_wording, wording_accepted_at=accepted_at, commit=False,
        )
        _audit_consent(db, actor, person.id, brand_id, status=status, channel=CHANNEL,
                       purpose=PURPOSE, source=SOURCE)
    db.commit()
    db.refresh(mine)
    return person, mine, record, status


def unsubscribe(db: Session, *, endpoint: str) -> list[AddressabilityDB]:
    """Mark every active row for this endpoint expired. Nothing found is not
    an error: the browser may unsubscribe a subscription that was never handed
    in, or already expired at a send."""
    _one_at_a_time_per_browser(db, endpoint)
    rows = [row for row in _rows_for_endpoint(db, endpoint) if row.status == "active"]
    for row in rows:
        row.status = "expired"
    db.commit()
    return rows


def vapid_public_key() -> str | None:
    """The key a browser subscribes with (ADR-205 point 7). Not a secret; read
    from the environment beside the private key it belongs to (ADR-152)."""
    return os.environ.get("VAPID_PUBLIC_KEY") or None
