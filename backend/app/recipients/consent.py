"""Consent and addressability primitives (ADR-163).

Consent is an append-only event log, latest row wins per
`(recipient, channel, purpose)`. Nothing here mutates a status: a change is a
new row, because a column cannot carry the source and timestamp that make
consent provable, and ADR-154 requires proof of consent to survive an erasure
in minimised form.

Two properties this module is responsible for, both fail-closed:

* **No event means no consent.** The absence of a decision is not a grant, so a
  recipient with no row for a cell is excluded — including by the SQL filter,
  where the scalar subquery returns NULL and `NULL = 'opted_in'` is not true.
* **The reason is recoverable.** `ConsentDenied` is raised rather than a bare
  `ValueError`, so a caller can tell a consent refusal apart from "the strategy
  resolved nothing". Conflating those two is the root of the open P0, where
  `send_send_instance` catches `ValueError` and continues.

`ConsentDenied` subclasses `ValueError` deliberately: every existing caller
still catches it, so this can land without a flag day, while new code can catch
the precise type. ADR-163 point 8 requires the exclusion *reason* to be
recorded, which this makes possible — the recording itself lands with the
exclusion stack.
"""
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.recipients.db_models import AddressabilityDB, ConsentEventDB, RecipientDB
from app.recipients.reasons import OPT_OUT_REASONS

# The system's only channel and purpose until a second one is built. Named
# constants rather than literals so the call sites already read correctly when
# push or transfer arrives — those are rows, not migrations (ADR-163 point 1).
DEFAULT_CHANNEL = "email"
#: The one purpose that exists today. **Not a default** (task-42): every
#: consent function takes `purpose` as a required argument, for the reason the
#: 2026-09-15 addendum gave for `brand_id` — "a consent row whose brand was
#: assumed is a consent record nobody gave". A row whose purpose was assumed is
#: a marketing grant nobody gave. ADR-163 point 3's `transfer` is not in the
#: vocabulary yet; task-134 owns the transactional-consent model.
MARKETING = "marketing"
#: A send whose brand profile is transactional (ADR-195): it skips the
#: marketing opt-in check, and asks no grant of its own; its floor is an
#: address plus not being provider-suppressed.
TRANSACTIONAL = "transactional"
#: Where a provider's delivery feedback (a hard bounce, a spam complaint) is
#: recorded from (`recipients.service.suppress_recipient`).
PROVIDER_SOURCE = "provider"

# The only status that is a grant.
CONSENTING_STATUS = "opted_in"


class ConsentDenied(ValueError):
    """A recipient has no grant for this (brand, channel, purpose).

    A ValueError subclass so existing `except ValueError` callers keep working
    unchanged; catch this type to distinguish a compliance refusal from an
    ordinary "nothing resolved".
    """

    def __init__(
        self,
        recipient_id: int,
        brand_id: int,
        channel: str,
        purpose: str,
        status: str | None = None,
    ):
        self.recipient_id = recipient_id
        self.brand_id = brand_id
        self.channel = channel
        self.purpose = purpose
        self.status = status
        super().__init__(
            f"Recipient {recipient_id} is not opted-in for "
            f"(brand {brand_id}, {channel}, {purpose}) — current consent is "
            f"{status or 'no recorded grant'!r}. Consent is to a SENDER: a "
            "grant on another brand is not a grant here. Consent is gated at "
            "audience-resolution time and must not be bypassed."
        )


def one_at_a_time(db: Session, recipient_id: int) -> None:
    """Hold this person's consent until the transaction ends: whoever writes or
    decides next waits, and then sees what was saved (ADR-163 addendum
    2026-12-27). Sends don't take this lock and don't wait for it."""
    db.query(RecipientDB.id).filter(RecipientDB.id == recipient_id).with_for_update(key_share=True).all()


def record_consent(
    db: Session,
    recipient_id: int,
    status: str,
    brand_id: int,
    *,
    source: str,
    channel: str = DEFAULT_CHANNEL,
    purpose: str,
    reason: str | None = None,
    wording: str | None = None,
    wording_accepted_at: datetime | None = None,
    commit: bool = True,
    delivery_execution_id: int | None = None,
) -> ConsentEventDB:
    """Append a consent event. Never updates an existing row.

    `source` is load-bearing rather than decorative: it is what separates a CRM
    assertion from a provider suppression from a signup form, and therefore
    what makes drift computable without the sync log storing consent values
    (ADR-163 addendum 2026-09-12, points 2 and 4).

    `delivery_execution_id` is the delivery it came through, when it came
    through one — so a send can count its unsubscribes (ADR-196 point 6).

    `reason` is a code from the fixed list and belongs to an opt-out only.
    Anything else is a mistake in our own code: what comes from outside goes
    through `reasons.reason_from_outside` first, which never refuses.

    Entries for one person are written one after the other, so the newest is
    the one saved last.
    """
    if reason is not None and (reason not in OPT_OUT_REASONS or status != "opted_out"):
        raise ValueError("a consent reason is a code from the fixed list, on an opt-out")
    one_at_a_time(db, recipient_id)
    event = ConsentEventDB(
        recipient_id=recipient_id,
        brand_id=brand_id,
        channel=channel,
        purpose=purpose,
        status=status,
        source=source,
        reason=reason,
        wording=wording,
        wording_accepted_at=wording_accepted_at,
        delivery_execution_id=delivery_execution_id,
    )
    db.add(event)
    if commit:
        db.commit()
    else:
        db.flush()
    return event


def latest_consent_event(
    db: Session,
    recipient_id: int,
    brand_id: int,
    *,
    channel: str = DEFAULT_CHANNEL,
    purpose: str,
    source: str | None = None,
    status: str | None = None,
) -> ConsentEventDB | None:
    """The newest event for one cell, or None if the cell has never been set.

    `source` narrows to one origin — `source="provider"` gives the provider's last
    word. `status` narrows to one
    answer — `status="opted_out"` gives the person's last refusal, which is
    what a fresh push opt-in has to be later than (task-447).
    """
    q = db.query(ConsentEventDB).filter(
        ConsentEventDB.recipient_id == recipient_id,
        ConsentEventDB.brand_id == brand_id,
        ConsentEventDB.channel == channel,
        ConsentEventDB.purpose == purpose,
    )
    if source is not None:
        q = q.filter(ConsentEventDB.source == source)
    if status is not None:
        q = q.filter(ConsentEventDB.status == status)
    return q.order_by(
        ConsentEventDB.created_at.desc(), ConsentEventDB.id.desc()
    ).first()


def latest_consent_status(
    db: Session,
    recipient_id: int,
    brand_id: int,
    *,
    channel: str = DEFAULT_CHANNEL,
    purpose: str,
) -> str | None:
    event = latest_consent_event(
        db, recipient_id, brand_id, channel=channel, purpose=purpose
    )
    return event.status if event is not None else None


def latest_consent_statuses(
    db: Session,
    recipient_ids: list[int],
    brand_id: int,
    *,
    channel: str = DEFAULT_CHANNEL,
    purpose: str,
) -> dict[int, str]:
    """`latest_consent_status` for many recipients in one query.

    A list view projecting N recipients would otherwise issue N consent
    queries — the same N+1 ADR-163 point 10 rules out for the exclusion stages,
    and just as avoidable here.
    """
    if not recipient_ids:
        return {}
    rows = (
        db.query(ConsentEventDB)
        .filter(
            ConsentEventDB.recipient_id.in_(recipient_ids),
            ConsentEventDB.brand_id == brand_id,
            ConsentEventDB.channel == channel,
            ConsentEventDB.purpose == purpose,
        )
        .order_by(
            ConsentEventDB.created_at.desc(), ConsentEventDB.id.desc()
        )
        .all()
    )
    # Ordered newest-first, so the first row seen per recipient wins.
    latest: dict[int, str] = {}
    for row in rows:
        latest.setdefault(row.recipient_id, row.status)
    return latest


def consent_history(
    db: Session,
    recipient_id: int,
    brand_id: int | None = None,
    limit: int = 50,
) -> list[ConsentEventDB]:
    """Every consent event for this recipient, newest first.

    Consent is append-only (point 1), so the log *is* the record — a status is
    only ever the newest row of a cell. Showing it is not a nicety: it is the
    difference between "this person is opted out" and "this person opted in via
    the signup form, then the provider reported a complaint" — and only the
    second tells an operator what happened.

    `brand_id=None` spans brands, which is the honest default for a recipient
    page: consent is to a sender (addendum 2026-09-15), so a person may be
    opted in to one brand and out of another, and hiding the other brand's
    events would present a partial record as a whole one.
    """
    q = db.query(ConsentEventDB).filter(ConsentEventDB.recipient_id == recipient_id)
    if brand_id is not None:
        q = q.filter(ConsentEventDB.brand_id == brand_id)
    return q.order_by(
        ConsentEventDB.created_at.desc(), ConsentEventDB.id.desc()
    ).limit(limit).all()


def consent_grid(
    db: Session,
    recipient_id: int,
    brand_id: int,
    channels: list[str],
) -> list[dict]:
    """The (channel × purpose) state for one recipient and one brand.

    One entry per cell, each carrying the latest event or None. **Cells with no
    event are included deliberately**: the absence of a decision is not
    consent (point 1, and the status column's own comment says so), so a
    channel nobody has ever been asked about is *not consenting* and must read
    differently from one that was asked and refused. Omitting empty cells would
    make an unreachable recipient look fine.

    Purposes are derived from the events that exist, unioned with the default,
    so a second purpose shows up here without this function changing.

    **No global opt-in sits above this grid, and that is a decision.** A
    "consented to marketing everywhere" flag implying the per-channel cells was
    raised on 2026-09-18 and rejected by the user on the ground that settles
    it: *it only makes sense if the CRM actually has one.* Consent is owned by
    the CRM ([[ADR-120]]), so a global grant we synthesise is a consent record
    nobody gave — the same defect as the email-channel default this codebase
    just removed from `create_recipient`, arriving one layer up. If a source
    system does model a global opt-in, it syncs as cells like anything else.
    """
    events = (
        db.query(ConsentEventDB)
        .filter(
            ConsentEventDB.recipient_id == recipient_id,
            ConsentEventDB.brand_id == brand_id,
        )
        .order_by(ConsentEventDB.created_at.desc(), ConsentEventDB.id.desc())
        .all()
    )

    latest: dict[tuple[str, str], ConsentEventDB] = {}
    for event in events:
        latest.setdefault((event.channel, event.purpose), event)

    purposes = sorted({p for _, p in latest} | {MARKETING})
    # Channels the caller asked about, plus any that carry events — a
    # deployment that switched a channel off still holds the consent it
    # gathered, and dropping it from the view would present a partial record.
    known = list(dict.fromkeys(list(channels) + sorted({c for c, _ in latest})))

    grid = []
    for channel in known:
        for purpose in purposes:
            event = latest.get((channel, purpose))
            grid.append({
                "channel": channel,
                "purpose": purpose,
                "status": event.status if event else None,
                "consenting": bool(event and event.status == CONSENTING_STATUS),
                "source": event.source if event else None,
                "recorded_at": event.created_at if event else None,
                "reason": event.reason if event else None,
            })
    return grid


def consent_grid_many(
    db: Session,
    recipient_ids: list[int],
    brand_id: int,
    channels: list[str],
) -> dict[int, list[dict]]:
    """`consent_grid` for many recipients in one query.

    Same reason `latest_consent_statuses` exists: a list view projecting N
    recipients would otherwise issue N grid queries, which is the N+1 ADR-163
    point 10 rules out for the exclusion stages and is just as avoidable here.
    """
    if not recipient_ids:
        return {}

    rows = (
        db.query(ConsentEventDB)
        .filter(
            ConsentEventDB.recipient_id.in_(recipient_ids),
            ConsentEventDB.brand_id == brand_id,
        )
        .order_by(ConsentEventDB.created_at.desc(), ConsentEventDB.id.desc())
        .all()
    )

    # Newest first, so the first row seen per (recipient, cell) wins.
    latest: dict[int, dict[tuple[str, str], ConsentEventDB]] = {}
    for row in rows:
        latest.setdefault(row.recipient_id, {}).setdefault(
            (row.channel, row.purpose), row
        )

    purposes = sorted(
        {p for cells in latest.values() for _, p in cells} | {MARKETING}
    )
    seen_channels = sorted({c for cells in latest.values() for c, _ in cells})
    known = list(dict.fromkeys(list(channels) + seen_channels))

    out: dict[int, list[dict]] = {}
    for recipient_id in recipient_ids:
        cells = latest.get(recipient_id, {})
        out[recipient_id] = [
            {
                "channel": channel,
                "purpose": purpose,
                "status": cells[(channel, purpose)].status
                if (channel, purpose) in cells else None,
                "consenting": (channel, purpose) in cells
                and cells[(channel, purpose)].status == CONSENTING_STATUS,
            }
            for channel in known
            for purpose in purposes
        ]
    return out


def addresses_for_many(
    db: Session, recipient_ids: list[int]
) -> dict[int, list[AddressabilityDB]]:
    """Every contact point for each recipient, in one query.

    Not filtered to active: an expired push token is a fact worth showing on a
    recipient's page, and hiding it would make "this person has no device" and
    "their token died" look the same. The send gate filters; this projects.
    """
    if not recipient_ids:
        return {}
    rows = (
        db.query(AddressabilityDB)
        .filter(AddressabilityDB.recipient_id.in_(recipient_ids))
        .order_by(AddressabilityDB.channel.asc(), AddressabilityDB.id.asc())
        .all()
    )
    out: dict[int, list[AddressabilityDB]] = {rid: [] for rid in recipient_ids}
    for row in rows:
        out.setdefault(row.recipient_id, []).append(row)
    return out


def is_consenting(
    db: Session,
    recipient_id: int,
    brand_id: int,
    *,
    channel: str = DEFAULT_CHANNEL,
    purpose: str,
) -> bool:
    return (
        latest_consent_status(
            db, recipient_id, brand_id, channel=channel, purpose=purpose
        )
        == CONSENTING_STATUS
    )


def require_consent(
    db: Session,
    recipient_id: int,
    brand_id: int,
    *,
    channel: str = DEFAULT_CHANNEL,
    purpose: str,
) -> None:
    """Raise ConsentDenied unless this cell holds a grant for this brand."""
    status = latest_consent_status(
        db, recipient_id, brand_id, channel=channel, purpose=purpose
    )
    if status != CONSENTING_STATUS:
        raise ConsentDenied(recipient_id, brand_id, channel, purpose, status)


def consenting_status_expr(
    brand_id: int,
    channel: str = DEFAULT_CHANNEL,
    *,
    purpose: str,
):
    """A correlated scalar subquery giving the latest consent status per
    `RecipientDB` row, for use as a SQL filter in the audience gates.

    Kept as a subquery rather than resolved to a set of ids in Python so the
    gates stay a single query — the audience side is already flagged for N+1
    patterns, and materialising every consenting id would scale with the
    recipient table rather than with the segment.

    A recipient with no event yields NULL, and `NULL = 'opted_in'` is never
    true, so the filter is fail-closed by construction.
    """
    return (
        select(ConsentEventDB.status)
        .where(
            ConsentEventDB.recipient_id == RecipientDB.id,
            ConsentEventDB.brand_id == brand_id,
            ConsentEventDB.channel == channel,
            ConsentEventDB.purpose == purpose,
        )
        .order_by(ConsentEventDB.created_at.desc(), ConsentEventDB.id.desc())
        .limit(1)
        .correlate(RecipientDB)
        .scalar_subquery()
    )


def is_consenting_filter(
    brand_id: int,
    channel: str = DEFAULT_CHANNEL,
    *,
    purpose: str,
):
    """The gate predicate: `.filter(is_consenting_filter(brand_id, channel, purpose=MARKETING))`.

    **`brand_id` and `purpose` are required and have no default**, unlike channel
    (task-42 removed purpose's).
    A default would mean any caller that forgot it silently gated on one
    brand's consent while sending as another — which is the whole defect this
    closes, reintroduced by a convenience. Forgetting it is a TypeError.
    """
    return consenting_status_expr(brand_id, channel, purpose=purpose) == CONSENTING_STATUS


# ---------------------------------------------------------------------------
# Addressability
# ---------------------------------------------------------------------------


def addresses_for(
    db: Session,
    recipient_id: int,
    *,
    channel: str = DEFAULT_CHANNEL,
    active_only: bool = True,
) -> list[AddressabilityDB]:
    """Every address a recipient has on a channel.

    This is what a **fan-out** channel uses: push buzzes every live token the
    person has, so there is nothing to pick (ADR-163 point 11).
    """
    q = db.query(AddressabilityDB).filter(
        AddressabilityDB.recipient_id == recipient_id,
        AddressabilityDB.channel == channel,
    )
    if active_only:
        q = q.filter(AddressabilityDB.status == "active")
    return q.order_by(
        AddressabilityDB.is_primary.desc(),
        AddressabilityDB.verified_at.desc().nullslast(),
        AddressabilityDB.created_at.desc(),
    ).all()


def resolve_address(
    db: Session,
    recipient_id: int,
    *,
    channel: str = DEFAULT_CHANNEL,
) -> AddressabilityDB | None:
    """The one address a **pick-one** channel should use, or None.

    ADR-163 point 11: the row flagged `is_primary` wins; with none flagged, the
    most-recently-verified wins. Deliberately never blocks on an unmade choice —
    a manager may pin one when recency is the wrong answer, and otherwise never
    has to think about it.
    """
    candidates = addresses_for(db, recipient_id, channel=channel)
    return candidates[0] if candidates else None


#: Which key holds the deliverable value, per channel. ADR-163 point 2
#: enumerates the shapes an address takes — `{"email": …}`, `{"token": …,
#: "platform": …}`, `{"street": …, "postcode": …, …}` — because "a push token,
#: a postal address and an email are not the same shape".
#:
#: **This is the one place a new channel's address shape has to be taught**,
#: which is a real exception to ADR-160 point 6's "two files, no config step"
#: and is better named than discovered. It is not in the channel manifest
#: because address shape belongs to the addressability layer that ADR-163
#: defines, not to the composition layer the manifest describes — and a postal
#: address has no single scalar at all, so `letter` will need more than an
#: entry here rather than being served by one.
ADDRESS_KEYS: dict[str, str] = {
    "email": "email",
    "push": "token",
}

#: The channels that deliver to **every** live address a person has rather than
#: to one picked address (ADR-163 point 11): a push buzzes the phone and the
#: laptop. Taught here, beside the address keys, because it is the same layer's
#: knowledge — how a channel's addresses are used, not how its content is
#: composed. A channel absent from this set is pick-one, which is the safe
#: default: one message, never several.
FAN_OUT_CHANNELS: frozenset[str] = frozenset({"push"})


def address_key_for(channel: str) -> str:
    """The JSON key holding this channel's deliverable value.

    Unknown channels fall back to the channel's own name, which is a guess —
    but a guess that yields None from `address_value` rather than silently
    returning somebody's email address for a channel nobody mapped. Wrong in
    the direction of "unaddressable", which the exclusion stack reports.
    """
    return ADDRESS_KEYS.get(channel, channel)


def address_value(address: AddressabilityDB | None, key: str = "email") -> str | None:
    """Pull a scalar out of an address's JSON value.

    Addresses are JSON because a push token, a postal address and an email are
    not the same shape; `key` is what the channel's adapter asks for.
    """
    if address is None or not isinstance(address.value, dict):
        return None
    value = address.value.get(key)
    return value if isinstance(value, str) and value else None


def resolve_addresses(
    db: Session,
    recipient_ids: list[int],
    *,
    channel: str = DEFAULT_CHANNEL,
) -> dict[int, AddressabilityDB]:
    """`resolve_address` for many recipients in one query.

    ADR-163 point 10 requires the exclusion stages to be set operations rather
    than per-recipient loops — audience resolution runs over whole segments, so
    resolving addresses one at a time is the N+1 the record explicitly rules
    out. Precedence is identical to `resolve_address`: primary flag first, then
    most-recently-verified.
    """
    if not recipient_ids:
        return {}
    rows = (
        db.query(AddressabilityDB)
        .filter(
            AddressabilityDB.recipient_id.in_(recipient_ids),
            AddressabilityDB.channel == channel,
            AddressabilityDB.status == "active",
        )
        .order_by(
            AddressabilityDB.is_primary.desc(),
            AddressabilityDB.verified_at.desc().nullslast(),
            AddressabilityDB.created_at.desc(),
        )
        .all()
    )
    # Ordered best-first, so the first row seen per recipient is the winner.
    resolved: dict[int, AddressabilityDB] = {}
    for row in rows:
        resolved.setdefault(row.recipient_id, row)
    return resolved


def resolve_send_targets(
    db: Session,
    recipient_ids: list[int],
    channel: str = DEFAULT_CHANNEL,
    *,
    platforms: frozenset[str] | None = None,
) -> dict[int, list[AddressabilityDB]]:
    """Bulk: recipient id → the address rows a send delivers to, skipping any
    recipient with none (ADR-205 points 3 and 4).

    On a pick-one channel that is the one row `resolve_addresses` would pick;
    on a fan-out channel (`FAN_OUT_CHANNELS`) every active row, best first.
    A row whose deliverable value is empty is never a target.

    `platforms` narrows the rows to those the chosen provider can carry —
    a Web Push provider passes `{"webpush"}`, so a person whose only push
    address is an APNs token is unaddressable for that send rather than handed
    to a vendor that cannot deliver it. `None` takes every platform, which is
    what a question asked without a provider in mind (an audience count) wants.
    """
    if not recipient_ids:
        return {}
    key = address_key_for(channel)
    rows = (
        db.query(AddressabilityDB)
        .filter(
            AddressabilityDB.recipient_id.in_(recipient_ids),
            AddressabilityDB.channel == channel,
            AddressabilityDB.status == "active",
        )
        # The same precedence as `resolve_addresses`, so the first target of a
        # pick-one channel is the address it has always resolved to.
        .order_by(
            AddressabilityDB.is_primary.desc(),
            AddressabilityDB.verified_at.desc().nullslast(),
            AddressabilityDB.created_at.desc(),
        )
        .all()
    )
    fan_out = channel in FAN_OUT_CHANNELS
    targets: dict[int, list[AddressabilityDB]] = {}
    for row in rows:
        if not address_value(row, key):
            continue
        if platforms is not None and (row.value or {}).get("platform") not in platforms:
            continue
        chosen = targets.setdefault(row.recipient_id, [])
        if fan_out or not chosen:
            chosen.append(row)
    return targets


def resolve_send_addresses(
    db: Session, recipient_ids: list[int], channel: str = DEFAULT_CHANNEL
) -> dict[int, str]:
    """Bulk: recipient id → the value to deliver to on this channel, skipping
    any recipient with none.

    **The channel is a parameter, not an assumption.** `resolve_emails` below
    hardcodes email and is correct for the many screens that are about email
    addresses — but the send-time addressability gate is not one of them. It
    was calling the email version for every channel while reporting "no active
    address on the push channel", which would have resolved an email address
    and handed it to a push provider. Harmless while email was the only
    channel; a correctness bug the moment a second one existed.
    """
    resolved = resolve_addresses(db, recipient_ids, channel=channel)
    key = address_key_for(channel)
    out: dict[int, str] = {}
    for recipient_id, row in resolved.items():
        # The key matters as much as the channel filter: a push row holds
        # {"token": …}, so asking it for "email" returns nothing and the
        # recipient reads as unaddressable on a channel they are reachable on.
        value = address_value(row, key)
        if value:
            out[recipient_id] = value
    return out


def resolve_emails(
    db: Session, recipient_ids: list[int]
) -> dict[int, str]:
    """Bulk `resolve_email`: recipient id → email address, skipping any with none.

    Kept as the email-specific name because its twelve callers really are about
    email addresses — recipient lists, audience previews, CRM drift. Anything
    that is channel-dependent uses `resolve_send_addresses` instead.
    """
    return resolve_send_addresses(db, recipient_ids, channel="email")


def provider_suppressed_filter(brand_id: int, channel: str = DEFAULT_CHANNEL):
    """Recipients the provider suppressed for this brand and channel, on any
    purpose: a hard bounce or a spam complaint, recorded as a provider-sourced
    opt-out (ADR-195 point 2). A dead address is dead whatever the mail was.

    Read from the consent events as they are, with no store of its own: the
    interim reading until task-135 decides suppression, to be replaced then
    rather than extended. Nothing in the platform lifts it yet.
    """
    from sqlalchemy import exists

    return exists().where(
        ConsentEventDB.recipient_id == RecipientDB.id,
        ConsentEventDB.brand_id == brand_id,
        ConsentEventDB.channel == channel,
        ConsentEventDB.source == PROVIDER_SOURCE,
        ConsentEventDB.status == "opted_out",
    )


def send_floor_filter(brand_id: int, channel: str = DEFAULT_CHANNEL, *, purpose: str):
    """Who a send of this purpose may reach at all (ADR-195): never anyone the
    provider suppressed; for marketing also only those with an opt-in grant.
    A transactional send asks no grant. Any other purpose is refused: a
    purpose nobody defined must not decide who is mailed."""
    from sqlalchemy import and_

    if purpose == MARKETING:
        return and_(is_consenting_filter(brand_id, channel, purpose=MARKETING),
                    ~provider_suppressed_filter(brand_id, channel))
    if purpose == TRANSACTIONAL:
        return ~provider_suppressed_filter(brand_id, channel)
    raise ValueError(f"Unknown send purpose {purpose!r}")
