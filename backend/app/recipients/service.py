import logging
from typing import Any

from sqlalchemy.orm import Session

from app.audit import service as audit

from app.recipients.consent import (
    CONSENTING_STATUS,
    DEFAULT_CHANNEL,
    MARKETING,
    address_key_for,
    address_value,
    addresses_for_many,
    consent_grid_many,
    latest_consent_status,
    latest_consent_statuses,
    record_consent,
    resolve_emails,
)
from app.recipients.db_models import (
    AddressabilityDB,
    ConsentEventDB,
    ConsentSyncLogDB,
    RecipientDB,
)
from app.recipients.models import (
    ConsentCell,
    ConsentDriftItem,
    ConsentStatus,
    ConsentSyncLog,
    Recipient,
    RecipientAddress,
    RecipientSaved,
    RecipientSignal,
)
from app.recipients.reasons import provider_reason, reason_from_outside, source_from_outside

# Re-exported for callers that imported it from here before consent moved into
# its own module. The gates now use app.recipients.consent directly.
__all__ = ["CONSENTING_STATUS"]


def suppress_recipient(
    db: Session,
    recipient_id: int,
    brand_id: int,
    event_type: str,
    *,
    channel: str = DEFAULT_CHANNEL,
    purpose: str,
    commit: bool = True,
    delivery_execution_id: int | None = None,
) -> bool:
    """Opt a recipient out because of a delivery-feedback signal (hard bounce /
    spam complaint) the provider reported. Idempotent — returns True only if the
    consent state actually changed.

    Writes a consent event with ``source="provider"``. The old implementation
    deliberately skipped the sync log so that drift would surface "provider
    suppressed someone the CRM still thinks is opted-in"; that trick is gone
    because it is no longer needed — a provider suppression is simply an event
    with a non-CRM source, and it shows as *platform-ahead* drift against the
    latest ``source="crm"`` event with no special-casing
    (ADR-163 addendum 2026-09-12, point 4).

    ``channel`` and ``purpose`` are parameters rather than assumptions: the
    caller reads them off the delivery execution, which carries both since the
    same addendum's point 1. A bounce on email says nothing about push."""
    recipient = db.query(RecipientDB).filter(RecipientDB.id == recipient_id).first()
    if recipient is None:
        return False
    # Recorded unless the PROVIDER already suppressed this cell (ADR-195 point
    # 2). An opt-out from elsewhere (a marketing unsubscribe, the CRM) is not
    # enough: provider suppression is read from provider-sourced events, so a
    # complaint after an unsubscribe would otherwise leave nothing to read,
    # and transactional mail would keep going to someone who complained.
    from app.recipients.consent import PROVIDER_SOURCE

    latest_from_provider = (
        db.query(ConsentEventDB.status)
        .filter(ConsentEventDB.recipient_id == recipient_id, ConsentEventDB.brand_id == brand_id,
                ConsentEventDB.channel == channel, ConsentEventDB.purpose == purpose,
                ConsentEventDB.source == PROVIDER_SOURCE)
        .order_by(ConsentEventDB.created_at.desc(), ConsentEventDB.id.desc())
        .limit(1)
        .scalar()
    )
    if latest_from_provider == ConsentStatus.opted_out.value:
        return False  # already suppressed by the provider for THIS brand
    record_consent(
        db,
        recipient_id,
        ConsentStatus.opted_out.value,
        brand_id,
        source="provider",
        channel=channel,
        purpose=purpose,
        reason=provider_reason(event_type),
        commit=commit,
        delivery_execution_id=delivery_execution_id,
    )
    return True

# RecipientDB.attributes is an open bag for engagement/personalization-relevant
# data (e.g. firstname, preferred_airport, loyalty_tier) — it is allowed to
# grow richer over time (including via AI/decisioning-driven enrichment), but
# must never become a CRM-owned data store (ADR-126: the Recipient Projection
# "must not become... a full customer profile repository... a system of
# record for customer data"). Rather than enumerate every allowed key (the
# allowed set is intentionally open-ended), reject the common CRM-only field
# shapes by name.
logger = logging.getLogger(__name__)

_FORBIDDEN_ATTRIBUTE_KEY_PATTERNS = (
    "address",
    "invoice",
    "ssn",
    "social_security",
    "payment",
    "billing",
    "phone",
    "service_case",
    "ticket",
    "passport",
    "credit_card",
    "iban",
    "bank_account",
    "tax_id",
)


def _audit_consent(
    db: Session, actor: tuple[str, int | None] | None, recipient_id: int, brand_id: int,
    *, status: str, channel: str, purpose: str, source: str,
) -> None:
    """Who changed this consent (task-340, launch gate 11), written beside the
    consent event itself, in the same transaction. The change is the event;
    this names who made it. No address in the detail (ADR-153). Nothing when
    the caller names no actor — the provider webhook and a recipient's own
    unsubscribe are not a person or an integration."""
    if actor is None:
        return
    actor_type, actor_id = actor
    audit.record(
        db, audit.CONSENT_RECORDED, actor_type=actor_type, actor_id=actor_id,
        subject_type="recipient", subject_id=recipient_id, brand_id=brand_id,
        detail={"status": status, "channel": channel, "purpose": purpose, "source": source},
        commit=False,
    )


def storable_attributes(attributes: dict | None) -> tuple[dict | None, list[str]]:
    """The attributes to store, and the names of those left out because they
    look like CRM-owned data: the Recipient Projection must not become a
    customer profile repository (ADR-126). Left out rather than refused, so
    the consent in the same call is saved (ADR-212 point 6, task-446)."""
    if not attributes:
        return attributes, []
    ignored = [key for key in attributes
               if any(forbidden in key.lower() for forbidden in _FORBIDDEN_ATTRIBUTE_KEY_PATTERNS)]
    return {key: value for key, value in attributes.items() if key not in ignored}, ignored


def to_recipient(db: Session, record: RecipientDB, brand_id: int) -> Recipient:
    """Project one recipient row for the API.

    Neither the address nor the consent state is a column any more: the address
    is an addressability row (ADR-163 point 2, resolved by the point 11 rules)
    and the consent state is the latest event per cell — so the same recipient
    projects differently depending on which brand is asking, which is the point
    (ADR-163 addendum 2026-09-15).

    **The projection is per channel.** `addresses` and `consent` are the whole
    picture; `email` and `email_consent_status` are the email-channel views of
    it, named for their scope. The old flat `consent_status` was the (email,
    marketing) cell called "the" consent status, which was accurate while email
    was the only channel and became a lie the moment push existed — a contact
    that accepted notifications and was never asked about email projected as
    `pending`, true of the email cell and false of the person.

    Use `to_recipients` for more than one — this issues a fixed number of
    queries for the whole set, not per record.
    """
    return to_recipients(db, [record], brand_id)[0]


def to_recipients(db: Session, records: list[RecipientDB], brand_id: int) -> list[Recipient]:
    """Project many recipients with a fixed number of queries.

    Two lookups for the whole set rather than two per record. The consent
    lookup was already per-record before phase B and the address lookup would
    have doubled it; a list endpoint over a few hundred recipients would then
    issue several hundred queries to render one page.
    """
    if not records:
        return []
    from app.settings.service import available_channels

    ids = [record.id for record in records]
    channels = [c.name for c in available_channels(db)]
    # Four set-wide lookups, not four per record. The docstring's fixed-query
    # promise is the reason `consent_grid_many` and `addresses_for_many` exist
    # at all rather than looping the single-recipient readers.
    emails = resolve_emails(db, ids)
    consents = latest_consent_statuses(db, ids, brand_id, purpose=MARKETING)
    grids = consent_grid_many(db, ids, brand_id, channels)
    address_rows = addresses_for_many(db, ids)

    return [
        Recipient(
            id=record.id,
            external_id=record.external_id,
            # "" rather than None when there is no email address: the field is
            # non-optional in the API contract, and since ADR-167 a contact
            # whose only contact point is a device token is an ordinary state
            # rather than a broken record.
            email=emails.get(record.id, ""),
            language=record.language,
            attributes=record.attributes,
            gender=record.gender,
            first_name=record.first_name,
            last_name=record.last_name,
            status=record.status,
            email_consent_status=consents.get(record.id, ConsentStatus.pending.value),
            addresses=[
                RecipientAddress(
                    channel=row.channel,
                    # Through the channel's declared key, so a push row
                    # projects its token rather than an empty string.
                    value=address_value(row, address_key_for(row.channel)) or "",
                    status=row.status,
                    is_primary=row.is_primary,
                    verified_at=row.verified_at,
                )
                for row in address_rows.get(record.id, [])
            ],
            consent=[ConsentCell(**cell) for cell in grids.get(record.id, [])],
            created_at=record.created_at,
            updated_at=record.updated_at,
        )
        for record in records
    ]


#: The recipient fields personalisation reads (task-365, ADR-199), the names
#: an expression case may test and use.
PERSONAL_FIELDS = ("gender", "first_name", "last_name")
GENDERS = ("female", "male", "diverse")
#: What the name columns hold.
MAX_NAME_LENGTH = 255


def clean_personal_fields(personal: dict | None) -> tuple[dict, list[str]]:
    """The personal fields to write, and the names of those whose value cannot
    be used: text trimmed and empty as None, gender one of GENDERS whatever its
    capitals. An unusable value is written as None, not refused (task-446,
    ADR-199 addendum 2026-12-26): the old one is no longer what the CRM says,
    and refusing would lose a consent sent in the same call. A field that does
    not exist is the caller's mistake and raises ValueError."""
    cleaned, ignored = {}, []
    for name, value in (personal or {}).items():
        if name not in PERSONAL_FIELDS:
            raise ValueError(f"{name!r} is not a personal field; they are {', '.join(PERSONAL_FIELDS)}.")
        usable = value is None or isinstance(value, str)
        value = (value.strip() or None) if isinstance(value, str) else None
        if value is not None:
            if name == "gender":
                value = value.lower()
                usable = value in GENDERS
            else:
                # PostgreSQL cannot store a NUL character in a text.
                usable = len(value) <= MAX_NAME_LENGTH and "\x00" not in value
        if not usable:
            ignored.append(name)
        cleaned[name] = value if usable else None
    return cleaned, ignored


def create_recipient(
    db: Session,
    brand_id: int,
    external_id: str,
    address: str = "",
    channel: str = DEFAULT_CHANNEL,
    language: str | None = None,
    attributes: dict | None = None,
    status: str = "active",
    consent_status: str | None = None,
    *,
    actor: tuple[str, int | None] | None = None,
    personal: dict | None = None,
) -> RecipientSaved:
    """Upserts keyed on external_id — a repeat CRM sync updates in place
    rather than hitting the unique constraint with a blind insert.

    **`address` and `channel`, not `email`.** [[ADR-167]] settles that a push
    audience arrives as ordinary contacts minted by the source system, so this
    path has to admit a recipient whose only contact point is a device token.
    It could not: `email` was a required positional, the address row was always
    written on the email channel, and — the sharper half — **the consent event
    was recorded with no channel at all**, so a synced contact was granted
    *email* consent whatever it had actually agreed to. That was invisible
    while email was the only channel, because the default was always right.

    **One address per call, deliberately.** A person with both an inbox and a
    device is two calls: the upsert is keyed on `external_id`, so the second
    updates the same recipient in place and asserts consent for its own
    channel. A list of addresses would be more general and would need rules
    for partial failure that nothing is asking for yet.

    **An unusable field never refuses the call** (task-446): it is left out and
    named in `ignored_fields`, because a consent change may be in the same call.

    **`consent_status=None` says nothing about consent** (task-449), so nothing
    is written. It defaulted to "pending" once, and an update that changed only
    a name took an opted-in person out of every audience.
    """
    personal, ignored = clean_personal_fields(personal)
    attributes, blocked = storable_attributes(attributes)
    ignored += [f"attributes.{key}" for key in blocked]

    recipient = (
        db.query(RecipientDB)
        .filter(RecipientDB.external_id == external_id)
        .first()
    )

    if recipient is None:
        recipient = RecipientDB(external_id=external_id)
        db.add(recipient)

    recipient.language = language
    recipient.attributes = attributes
    recipient.status = status
    # Only what was sent (task-365): a field left out keeps its value.
    for name, value in personal.items():
        setattr(recipient, name, value)

    db.flush()

    # Consent is an event, not a field: only write one when this call actually
    # asserts a state, and a different one, so a routine re-sync does not pad
    # the log with rows saying nothing changed.
    # Compared AND written on the same channel. Comparing against email while
    # writing email was self-consistent and wrong; comparing against one
    # channel and writing another would be worse, so both take `channel`.
    if consent_status is not None and consent_status != latest_consent_status(
            db, recipient.id, brand_id, channel=channel, purpose=MARKETING):
        record_consent(
            db,
            recipient.id,
            consent_status,
            brand_id,
            source="import",
            channel=channel,
            commit=False, purpose=MARKETING,
        )
        _audit_consent(db, actor, recipient.id, brand_id, status=consent_status,
                       channel=channel, purpose=MARKETING, source="import")

    # The address is a row on its channel (ADR-163 point 2), and since phase B
    # it is the only place a contact point lives — there is no column on the
    # recipient to keep in step with it.
    _upsert_address(db, recipient.id, channel, address)

    db.commit()
    db.refresh(recipient)
    if ignored:
        # Names only, never values: this is personal data the platform chose
        # not to keep.
        logger.warning("recipient %s: ignored unusable fields %s", recipient.id, ignored)

    return RecipientSaved(**to_recipient(db, recipient, brand_id).model_dump(), ignored_fields=ignored)


def _upsert_address(db: Session, recipient_id: int, channel: str, address: str) -> None:
    """Keep this channel's address row in step with the projection.

    Updates the existing primary row rather than appending a second one: a CRM
    re-sync that repeats the same address is not the person acquiring another
    inbox. Several addresses per channel are allowed (point 2) — they just do
    not arrive this way.

    The JSON key comes from `address_key_for`, so the shape of a push row
    ({"token": …}) is not re-derived here. That mapping is the one place a new
    channel's address shape is taught, and it says so.
    """
    if not address:
        return
    value = {address_key_for(channel): address}
    existing = (
        db.query(AddressabilityDB)
        .filter(
            AddressabilityDB.recipient_id == recipient_id,
            AddressabilityDB.channel == channel,
        )
        .order_by(
            AddressabilityDB.is_primary.desc(), AddressabilityDB.id.asc()
        )
        .first()
    )
    if existing is None:
        db.add(
            AddressabilityDB(
                recipient_id=recipient_id,
                channel=channel,
                value=value,
                status="active",
                # Harmless on a fan-out channel: ADR-163 point 11 says push
                # "ignores it entirely". It matters only for pick-one channels.
                is_primary=True,
            )
        )
    elif existing.value != value:
        existing.value = value
        existing.status = "active"


def sync_consent_from_crm(
    db: Session,
    external_id: str,
    crm_consent_status: str,
    brand_id: int,
    source: Any = "crm",
    *,
    reason: Any = None,
    channel: str = DEFAULT_CHANNEL,
    purpose: str,
    actor: tuple[str, int | None] | None = None,
) -> RecipientSaved:
    """Apply a CRM consent assertion to the local projection and record it in
    the append-only consent-sync log. The CRM is the source of truth; this
    keeps the platform's synced copy current and leaves an audit trail so a
    later divergence (a sync that silently failed to stick) is detectable via
    ``detect_consent_drift``."""
    recipient = (
        db.query(RecipientDB)
        .filter(RecipientDB.external_id == external_id)
        .first()
    )
    if recipient is None:
        raise ValueError(f"Recipient with external_id '{external_id}' not found")

    before = latest_consent_status(
        db, recipient.id, brand_id, channel=channel, purpose=purpose
    )
    changed = before != crm_consent_status
    code, reason_used = reason_from_outside(reason, opted_out=crm_consent_status == "opted_out")
    source, source_used = source_from_outside(source)
    ignored = [name for name, used in (("source", source_used), ("reason", reason_used)) if not used]

    # The assertion is ALWAYS recorded, even when it matches what is already in
    # force. Two reasons, and the first is not an optimisation question:
    #
    #   * drift compares the effective state against the CRM's last assertion,
    #     so skipping an unchanged assertion leaves drift with no baseline —
    #     a later provider suppression would then be invisible, which is the
    #     exact failure this design exists to prevent;
    #   * the assertion is the evidence. "The CRM asserted opt-in on this date,
    #     from this source" is what defends a UWG §7 complaint, and it is not
    #     less true for having been asserted before.
    #
    # The cost is a row per sync rather than per change. Accepted: consent syncs
    # are low-frequency, and an append-only evidence log that omits evidence to
    # save rows is the wrong trade.
    record_consent(
        db,
        recipient.id,
        crm_consent_status,
        brand_id,
        source=source,
        channel=channel,
        purpose=purpose,
        reason=code,
        commit=False,
    )
    _audit_consent(db, actor, recipient.id, brand_id, status=crm_consent_status,
                   channel=channel, purpose=purpose, source=source)

    # The log records the conversation, not the value: it ran, it succeeded, it
    # applied N changes. The asserted value itself is the consent event above,
    # with source="crm" — storing it here too would be one fact in two places,
    # free to disagree (ADR-163 addendum 2026-09-12, point 2).
    db.add(
        ConsentSyncLogDB(
            recipient_id=recipient.id,
            external_id=external_id,
            ok=True,
            changes_applied=1 if changed else 0,
            source=source,
        )
    )
    db.commit()
    db.refresh(recipient)

    return RecipientSaved(**to_recipient(db, recipient, brand_id).model_dump(),
                          ignored_fields=ignored)


def page_consent_sync_logs(db: Session, params, recipient_id: int | None = None):
    """One ADR-185 page of the consent sync log, newest first."""
    from app.pagination import page_of_query

    q = db.query(ConsentSyncLogDB)
    if recipient_id is not None:
        q = q.filter(ConsentSyncLogDB.recipient_id == recipient_id)
    return page_of_query(q, params, ConsentSyncLogDB.synced_at.desc(), ConsentSyncLogDB.id.desc(),
                         convert=lambda r: ConsentSyncLog(
                             id=r.id, recipient_id=r.recipient_id, external_id=r.external_id,
                             ok=r.ok, changes_applied=r.changes_applied, source=r.source,
                             synced_at=r.synced_at))


def detect_consent_drift(db: Session, *, brand_id: int) -> list[ConsentDriftItem]:
    """Surface cells where the platform's consent disagrees with the CRM's last
    assertion, and say **which way**.

    Both sides now come from one table: the effective state is the latest event
    for a cell, and the CRM's assertion is the latest event for that cell with
    `source="crm"`. Storing the CRM's value separately would be the same fact
    twice (ADR-163 addendum 2026-09-12, point 2).

    Direction is the point, because the two cases need opposite actions and a
    boolean comparison makes them look identical
    (addendum point 4):

    * **platform_ahead** — something here (usually a provider bounce or spam
      complaint) opted someone out and the CRM has not been told. The fix flows
      *outward*: relay it, or the CRM keeps asserting a consent the person has
      withdrawn. This is the case the old code contrived a missing log row to
      expose.
    * **crm_ahead** — the CRM asserted something that never took effect here.
      The fix flows *inward*: re-run the sync. This is the original
      "CRM says no, platform still says yes" case.

    Reads the event log once and groups in Python rather than issuing a query
    per recipient, which is what the previous implementation did.

    **Per brand** (task-307): consent is keyed by brand (ADR-163 addendum
    2026-09-15), so drift is one brand's platform consent against that brand's
    CRM assertion. Read across brands, another brand's opt-out was reported as
    drift here and another brand's newer CRM event hid real drift here. The
    brand is required and keyword-only, so forgetting it is a TypeError, not
    every brand (ADR-172 point 4).
    """
    rows = (
        db.query(ConsentEventDB)
        .filter(ConsentEventDB.brand_id == brand_id)
        .order_by(ConsentEventDB.created_at.asc(), ConsentEventDB.id.asc())
        .all()
    )

    # Walking oldest→newest leaves the newest per key in each map.
    latest: dict[tuple[int, str, str], ConsentEventDB] = {}
    latest_crm: dict[tuple[int, str, str], ConsentEventDB] = {}
    for row in rows:
        key = (row.recipient_id, row.channel, row.purpose)
        latest[key] = row
        if row.source == "crm":
            latest_crm[key] = row

    drifting_ids = {k[0] for k in latest_crm}
    recipients = {
        r.id: r
        for r in db.query(RecipientDB).filter(RecipientDB.id.in_(drifting_ids)).all()
    } if latest_crm else {}
    # Addresses in one query, not one per drift row — the drift report is a
    # list view like any other.
    addresses = resolve_emails(db, sorted(drifting_ids)) if latest_crm else {}

    drift: list[ConsentDriftItem] = []
    for key, crm_event in latest_crm.items():
        effective = latest[key]
        if effective.status == crm_event.status:
            continue
        recipient = recipients.get(key[0])
        if recipient is None:
            continue
        # If the newest event IS the CRM's, the CRM is the thing that is behind
        # only when something older-but-different is in force — which cannot
        # happen, since latest wins. So a disagreement means the effective
        # event is newer than the CRM's, i.e. the platform moved on its own.
        direction = (
            "platform_ahead"
            if effective.created_at >= crm_event.created_at
            else "crm_ahead"
        )
        drift.append(
            ConsentDriftItem(
                recipient_id=recipient.id,
                external_id=recipient.external_id,
                email=addresses.get(recipient.id, ""),
                channel=key[1],
                purpose=key[2],
                platform_consent_status=effective.status,
                last_crm_consent_status=crm_event.status,
                last_synced_at=crm_event.created_at,
                direction=direction,
                platform_source=effective.source,
            )
        )
    return drift


def page_recipients(db: Session, params, *, brand_id: int, q: str | None = None):
    """One ADR-185 page of recipients, newest first, projected for `brand_id`
    (consent is per brand) in a fixed number of queries for the page."""
    from app.pagination import page_of_query

    from app.recipients import search

    query = db.query(RecipientDB)
    condition = search.clause_any_channel(q, RecipientDB.id)
    if condition is not None:
        query = query.filter(condition)
    return page_of_query(query, params, RecipientDB.id.desc(),
                         convert_all=lambda rows: to_recipients(db, rows, brand_id))


def get_recipient_by_external_id(
    db: Session,
    external_id: str,
    *,
    brand_id: int,
) -> Recipient | None:
    """One recipient as `brand_id` sees them: consent is per brand (ADR-163
    addendum 2026-09-15), so the projection needs to know who is asking.

    The brand was missing here from 2026-09-16 (619194b, which made
    `to_recipient` take it) until 2026-10-03, so GET /recipients/{external_id}
    raised TypeError for every recipient, and nothing tested the route.
    """
    record = (
        db.query(RecipientDB)
        .filter(RecipientDB.external_id == external_id)
        .first()
    )

    if record is None:
        return None

    return to_recipient(db, record, brand_id)


def create_recipient_preference(
    db: Session,
    recipient_id: int,
    category_id: int,
    score: float,
    source: str = "manual",
):
    """A declared/manual preference is now a heavy, slowly-decaying *manual
    contribution* to the signal log (ADR-132) — there is no stored running
    total. `score` becomes the contribution's base weight, preserving the
    declared magnitude. Returns the recipient's current signal for the category."""
    from app.insight.signals import record_contribution, get_operational_signal

    record_contribution(
        db=db,
        recipient_id=recipient_id,
        category_id=category_id,
        contribution_type="manual",
        source=source,
        base_weight=score,
    )
    return RecipientSignal(
        recipient_id=recipient_id,
        category_id=category_id,
        score=get_operational_signal(db, recipient_id, category_id),
    )


def list_preferences_for_recipient(
    db: Session,
    recipient_id: int,
):
    """The recipient's current operational signal per category (decay-on-read),
    highest first — replaces the old stored preference rows."""
    from app.insight.signals import operational_signals_for_recipient

    signals = operational_signals_for_recipient(db, recipient_id)
    return [
        RecipientSignal(recipient_id=recipient_id, category_id=category_id, score=score)
        for category_id, score in sorted(signals.items(), key=lambda kv: kv[1], reverse=True)
    ]

# --- the recipient detail read model (task-50, B10) ----------------------------

def recipient_activity(db: Session, recipient_id: int, *, brand_id: int) -> dict | None:
    """One person as the recipient page shows them, seen from one brand.

    **What is scoped to the brand, and what is not.** Decisions and deliveries
    are this brand's only — the Jinja page listed every brand's, which is
    another brand's send names and content titles. The affinity profile is
    one per person by design (ADR-150 point 8) and is shown whole. Consent
    history spans brands on purpose, each event labelled with its brand, so a
    person's record of what they agreed to is never partial (ADR-163).
    None when the recipient does not exist.
    """
    from app.auth.service import list_brands
    from app.campaigns.db_models import CampaignDB, DecisionResolutionDB, DecisionSlotDB, VariantDB
    from app.content.db_models import CategoryDB, ContentRecordDB, ContentVersionDB
    from app.delivery.db_models import DeliveryExecutionDB, SendInstanceDB
    from app.insight.service import event_trace
    from app.insight.signals import operational_signals_for_recipient
    from app.recipients.consent import consent_grid, consent_history
    from app.settings.service import available_channels

    recipient = db.get(RecipientDB, recipient_id)
    if recipient is None:
        return None
    signals = operational_signals_for_recipient(db, recipient_id)
    names = dict(db.query(CategoryDB.id, CategoryDB.name)
                 .filter(CategoryDB.id.in_(signals.keys())).all()) if signals else {}
    decisions = (
        db.query(DecisionResolutionDB, ContentRecordDB.title, ContentVersionDB.version_number)
        .join(ContentRecordDB, DecisionResolutionDB.content_record_id == ContentRecordDB.id)
        .outerjoin(ContentVersionDB, DecisionResolutionDB.content_version_id == ContentVersionDB.id)
        .join(DecisionSlotDB, DecisionSlotDB.id == DecisionResolutionDB.decision_slot_id)
        .join(VariantDB, VariantDB.id == DecisionSlotDB.variant_id)
        .join(CampaignDB, CampaignDB.id == VariantDB.campaign_id)
        .filter(DecisionResolutionDB.recipient_id == recipient_id, CampaignDB.brand_id == brand_id)
        .order_by(DecisionResolutionDB.created_at.desc()).limit(20).all()
    )
    deliveries = (
        db.query(DeliveryExecutionDB, SendInstanceDB.name)
        .join(SendInstanceDB, DeliveryExecutionDB.send_instance_id == SendInstanceDB.id)
        .filter(DeliveryExecutionDB.recipient_id == recipient_id, SendInstanceDB.brand_id == brand_id)
        .order_by(DeliveryExecutionDB.created_at.desc()).limit(20).all()
    )
    trace = event_trace(db, [e.id for e, _ in deliveries], brand_id=brand_id)
    brand_names = {b.id: b.name for b in list_brands(db)}
    return {
        "recipient_id": recipient.id,
        "external_id": recipient.external_id,
        "preferences": [
            {"category_id": cid, "category_name": names.get(cid, f"#{cid}"), "score": round(score, 1)}
            for cid, score in sorted(signals.items(), key=lambda kv: kv[1], reverse=True)
        ],
        "decisions": [
            {"id": d.id, "decision_slot_id": d.decision_slot_id, "content_record_id": d.content_record_id,
             "content_title": title, "content_version": version, "score": d.score,
             "reason": d.reason, "created_at": d.created_at}
            for d, title, version in decisions
        ],
        "deliveries": [
            {"id": e.id, "send_instance_id": e.send_instance_id, "send_instance_name": name,
             "status": e.status, "channel": e.channel, "purpose": e.purpose,
             "exclusion_reason": e.exclusion_reason, "provider": e.provider,
             "provider_message_id": e.provider_message_id, "sent_at": e.sent_at,
             "created_at": e.created_at, "events": trace.get(e.id, [])}
            for e, name in deliveries
        ],
        "consent_grid": consent_grid(db, recipient.id, brand_id, [c.name for c in available_channels(db)]),
        "consent_history": [
            {"brand_id": ev.brand_id, "brand_name": brand_names.get(ev.brand_id), "channel": ev.channel,
             "purpose": ev.purpose, "status": ev.status, "source": ev.source, "created_at": ev.created_at}
            for ev in consent_history(db, recipient.id)
        ],
    }
