from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import logging

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.delivery.db_models import DeliveryExecutionDB, SendInstanceDB
from app.delivery.models import DeliveryExecution, SendInstance, SendInstanceDetail, SendInstanceListed

from app.campaigns.db_models import VariantDB
from app.delivery.exclusion import (
    REASON_LEFT_AUDIENCE, REASON_NO_PICK, REASON_NOTHING_TO_SHOW, REASON_PERSONAL_MISSING, STAGE_AUDIENCE,
    STAGE_RENDER, run_exclusion_stack,
)
from app.delivery.providers.base import SendResult
from app.delivery.providers.factory import get_provider, providers_for_channel
from app import group_lookups
from app.modules.registry import begin_group, checked_once_per_group
from app.recipients.db_models import AddressabilityDB
from app.recipients.consent import DEFAULT_CHANNEL, FAN_OUT_CHANNELS, MARKETING, ConsentDenied
from app.snapshots.db_models import SnapshotDB

logger = logging.getLogger(__name__)

#: An execution whose provider call gave no answer: maybe sent, never resent
#: (task-318, decided by the user 2026-10-09).
UNCERTAIN = "uncertain"

#: ADR-192: a "sending" send quiet for this long is flagged as stranded. Since
#: task-318 every execution is written just before its provider call, so a
#: living send shows activity per recipient and a dead one goes quiet. A guess,
#: and only a flag: a person decides.
STRANDED_AFTER = timedelta(minutes=30)


def to_delivery_execution(record: DeliveryExecutionDB) -> DeliveryExecution:
    return DeliveryExecution(
        id=record.id,
        send_instance_id=record.send_instance_id,
        recipient_id=record.recipient_id,
        status=record.status,
        provider=record.provider,
        provider_message_id=record.provider_message_id,
        created_at=record.created_at,
        updated_at=record.updated_at,
        channel=record.channel,
        purpose=record.purpose,
    )


def channel_of_send(db: Session, send_instance: SendInstanceDB) -> str:
    """The channel a send goes out on: its snapshot's variant's (ADR-160 point 4).

    The one derivation for every place that creates an execution, so planning,
    re-resolution and the low-level create cannot disagree about it.
    """
    return (
        db.query(VariantDB.channel)
        .join(SnapshotDB, SnapshotDB.variant_id == VariantDB.id)
        .filter(SnapshotDB.id == send_instance.snapshot_id)
        .scalar()
    ) or DEFAULT_CHANNEL


def create_delivery_execution(
    db: Session,
    send_instance_id: int,
    recipient_id: int,
    status: str = "created",
    provider: str | None = None,
    provider_message_id: str | None = None,
    *,
    brand_id: int,
) -> DeliveryExecution:
    send_instance = get_send_instance(db, send_instance_id, brand_id=brand_id)
    if send_instance is None:
        raise ValueError(f"SendInstance {send_instance_id} not found")

    execution = DeliveryExecutionDB(
        send_instance_id=send_instance_id,
        recipient_id=recipient_id,
        status=status,
        provider=provider,
        provider_message_id=provider_message_id,
        channel=channel_of_send(db, send_instance),
        purpose=_purpose_of_snapshot(db, send_instance.snapshot_id),
    )

    db.add(execution)
    db.commit()
    db.refresh(execution)

    return to_delivery_execution(execution)


def page_delivery_executions_for_send_instance(
    db: Session, send_instance_id: int, params, *, brand_id: int, q: str | None = None,
    status: str | None = None,
):
    """One ADR-185 page of a send's executions, newest first."""
    from app.pagination import page_of_query
    from app.recipients.db_models import RecipientDB

    query = (
        db.query(DeliveryExecutionDB)
        .join(SendInstanceDB, SendInstanceDB.id == DeliveryExecutionDB.send_instance_id)
        .filter(DeliveryExecutionDB.send_instance_id == send_instance_id,
                SendInstanceDB.brand_id == brand_id)
    )
    if status:
        # e.g. `uncertain`: the people to check and resend by hand (task-318).
        query = query.filter(DeliveryExecutionDB.status == status)
    if q:
        # Find a recipient by identifier or address on this send's channel —
        # the same rule an audience's search uses (`recipients.search`).
        from app.recipients import search

        send = db.get(SendInstanceDB, send_instance_id)
        if send is not None:
            query = query.filter(search.clause(q, DeliveryExecutionDB.recipient_id,
                                               channel_of_send(db, send)))

    def convert_all(records):
        external = dict(
            db.query(RecipientDB.id, RecipientDB.external_id)
            .filter(RecipientDB.id.in_({r.recipient_id for r in records})).all()
        ) if records else {}
        return [
            to_delivery_execution(record).model_copy(update={
                "recipient_external_id": external.get(record.recipient_id),
                "exclusion_reason": record.exclusion_reason,
                "sent_at": record.sent_at,
            })
            for record in records
        ]

    return page_of_query(query, params, DeliveryExecutionDB.created_at.desc(),
                         DeliveryExecutionDB.id.desc(), convert_all=convert_all)


def get_send_instance(
    db: Session, send_instance_id: int, *, brand_id: int
) -> SendInstanceDB | None:
    """One send instance, selected within a brand (ADR-172 points 4-6).

    `send_instances.brand_id` has been NOT NULL since migration 0007, so this
    is a column comparison rather than a join — the one place on the derived
    plane where the chain is a single hop.
    """
    return (
        db.query(SendInstanceDB)
        .filter(
            SendInstanceDB.id == send_instance_id,
            SendInstanceDB.brand_id == brand_id,
        )
        .first()
    )


def to_send_instance(record: SendInstanceDB) -> SendInstance:
    return SendInstance(
        id=record.id,
        snapshot_id=record.snapshot_id,
        name=record.name,
        status=record.status,
        provider=record.provider,
        scheduled_at=record.scheduled_at,
        created_at=record.created_at,
        updated_at=record.updated_at,
        from_address=record.from_address,
        audience_group_id=record.audience_group_id,
        sent_count=record.sent_count or 0,
        failed_count=record.failed_count or 0,
        excluded_count=record.excluded_count or 0,
    )


def _last_activity(db: Session, records) -> dict[int, datetime]:
    """The newest change to each "sending" send or any of its executions — one
    grouped query for all of them (ADR-192)."""
    sending = [r for r in records if r.status == "sending"]
    if not sending:
        return {}
    from sqlalchemy import func

    newest = dict(
        db.query(DeliveryExecutionDB.send_instance_id, func.max(DeliveryExecutionDB.updated_at))
        .filter(DeliveryExecutionDB.send_instance_id.in_([r.id for r in sending]))
        .group_by(DeliveryExecutionDB.send_instance_id).all()
    )
    return {r.id: max(t for t in (r.updated_at, newest.get(r.id)) if t is not None) for r in sending}


def _with_stranded(model, record, activity: dict[int, datetime]):
    last = activity.get(record.id)
    if last is None:
        return model
    stranded = datetime.now(timezone.utc) - last > STRANDED_AFTER
    return model.model_copy(update={"stranded": stranded, "last_activity_at": last})


def release_send_instance(db: Session, send_instance_id: int, *, brand_id: int) -> tuple[dict[str, int], list[int]]:
    """Release a send stranded in "sending" (ADR-192): it becomes "failed", so
    a retry may run and follows task-318 — sent stays sent, the in-flight
    recipient becomes uncertain, the never-attempted ones are sent.

    Refused unless the send is stranded at this moment, re-checked under the
    row lock: a send that came back to life must not be released mid-delivery,
    or two runs could deliver it at once. Returns the executions by status, for
    the audit entry, and the held requests failed with it (task-326)."""
    from sqlalchemy import func

    from app.approvals.actions.send_fire import META as SEND_FIRE
    from app.approvals.service import fail_stuck_requests

    record = (
        db.query(SendInstanceDB)
        .filter(SendInstanceDB.id == send_instance_id, SendInstanceDB.brand_id == brand_id)
        .with_for_update()
        .first()
    )
    if record is None:
        raise LookupError(f"SendInstance {send_instance_id} not found")
    activity = _last_activity(db, [record])
    last = activity.get(record.id)
    if last is None or datetime.now(timezone.utc) - last <= STRANDED_AFTER:
        db.rollback()
        raise ValueError(
            f"SendInstance {send_instance_id} is not stranded: it is {record.status}"
            + (f", last active {last.isoformat()}" if last else "")
        )
    counts = dict(
        db.query(DeliveryExecutionDB.status, func.count(DeliveryExecutionDB.id))
        .filter(DeliveryExecutionDB.send_instance_id == record.id)
        .group_by(DeliveryExecutionDB.status).all()
    )
    record.status = "failed"
    # The held request whose approval was running this send stays `executing`
    # otherwise, blocking any new request for it (ADR-142 addendum 2026-10-09,
    # task-326). Same transaction: the send and its request change together.
    failed_requests = fail_stuck_requests(
        db, action_key=SEND_FIRE.key, subject_type=SEND_FIRE.subject_type, subject_id=record.id,
        reason="released with its stranded send (ADR-192): the run that was executing it died",
    )
    db.commit()
    return counts, failed_requests


def list_send_instances(
    db: Session, *, brand_id: int, limit: int = 50, offset: int = 0,
    status: str | None = None, variant_id: int | None = None,
):
    """Every send in one brand, newest first — the deliveries list (task-28).
    One ADR-185 page: the count uses the same filtered query as the rows.

    The only way to list sends used to be per snapshot, so a screen had to walk
    campaigns → variants → snapshots → sends itself, which the screen inventory
    names as a thing the SPA must not reimplement. Paged from the start: the
    Manager Workflow interview ruled that a list returning everything does not
    survive real volume. The shared response envelope is task-88's to define;
    this takes the same `limit`/`offset` it will wrap.
    """
    query = db.query(SendInstanceDB).filter(SendInstanceDB.brand_id == brand_id)
    if status:
        query = query.filter(SendInstanceDB.status == status)
    if variant_id is not None:
        # One variant's sends, for the send screen's "continue" (task-67).
        query = query.filter(SendInstanceDB.snapshot_id.in_(
            db.query(SnapshotDB.id).filter(SnapshotDB.variant_id == variant_id)))
    from app.pagination import Page

    total = query.count()
    records = (
        query.order_by(SendInstanceDB.created_at.desc(), SendInstanceDB.id.desc())
        .offset(offset).limit(limit).all()
    )
    if not records:
        return Page(items=[], total=total, limit=limit, offset=offset)
    # Three grouped queries for the page, not three per send (task-50, B23).
    from sqlalchemy import func

    from app.campaigns.db_models import CampaignDB
    from app.insight.db_models import EngagementEventDB

    ids = [r.id for r in records]
    sources = {
        snapshot_id: (cid, cname, vid, vname)
        for snapshot_id, cid, cname, vid, vname in (
            db.query(SnapshotDB.id, CampaignDB.id, CampaignDB.name, VariantDB.id, VariantDB.name)
            .join(VariantDB, VariantDB.id == SnapshotDB.variant_id)
            .join(CampaignDB, CampaignDB.id == VariantDB.campaign_id)
            .filter(SnapshotDB.id.in_({r.snapshot_id for r in records}))
            .all()
        )
    }
    executions = dict(
        db.query(DeliveryExecutionDB.send_instance_id, func.count(DeliveryExecutionDB.id))
        .filter(DeliveryExecutionDB.send_instance_id.in_(ids))
        .group_by(DeliveryExecutionDB.send_instance_id).all()
    )
    events = dict(
        db.query(DeliveryExecutionDB.send_instance_id, func.count(EngagementEventDB.id))
        .join(EngagementEventDB, EngagementEventDB.delivery_execution_id == DeliveryExecutionDB.id)
        .filter(DeliveryExecutionDB.send_instance_id.in_(ids))
        .group_by(DeliveryExecutionDB.send_instance_id).all()
    )
    activity = _last_activity(db, records)
    listed = []
    for record in records:
        cid, cname, vid, vname = sources.get(record.snapshot_id, (None, None, None, None))
        listed.append(_with_stranded(SendInstanceListed(
            **to_send_instance(record).model_dump(),
            campaign_id=cid, campaign_name=cname, variant_id=vid, variant_name=vname,
            execution_count=executions.get(record.id, 0), event_count=events.get(record.id, 0),
        ), record, activity))
    return Page(items=listed, total=total, limit=limit, offset=offset)


def send_instance_detail(
    db: Session, send_instance_id: int, *, brand_id: int
) -> SendInstanceDetail | None:
    """One send within a brand, with what explains its gap (task-28).

    The stage is the part of `exclusion_reason` before the first colon — the
    stack writes "<stage>: <reason>", so grouping on it counts by stage without
    parsing the free-text reason.
    """
    record = get_send_instance(db, send_instance_id, brand_id=brand_id)
    if record is None:
        return None
    reasons = [
        reason for (reason,) in db.query(DeliveryExecutionDB.exclusion_reason)
        .filter(DeliveryExecutionDB.send_instance_id == record.id)
        .all()
    ]
    by_stage: dict[str, int] = {}
    for reason in reasons:
        if reason:
            stage = reason.split(":", 1)[0].strip()
            by_stage[stage] = by_stage.get(stage, 0) + 1
    group_name = None
    if record.audience_group_id is not None:
        from app.audience.db_models import AudienceGroupDB

        group = db.get(AudienceGroupDB, record.audience_group_id)
        group_name = group.name if group is not None else None
    origin = (
        db.query(VariantDB.campaign_id, VariantDB.id)
        .join(SnapshotDB, SnapshotDB.variant_id == VariantDB.id)
        .filter(SnapshotDB.id == record.snapshot_id)
        .first()
    )
    return _with_stranded(SendInstanceDetail(
        **to_send_instance(record).model_dump(),
        execution_count=len(reasons),
        exclusions_by_stage=by_stage,
        audience_group_name=group_name,
        campaign_id=origin[0] if origin else None,
        variant_id=origin[1] if origin else None,
    ), record, _last_activity(db, [record]))


def brand_for_snapshot(db: Session, snapshot_id: int) -> int:
    """The sending brand, derived from the campaign being sent (ADR-150 point 9).

    Deliberately NOT taken from the caller's working context. A manager who
    switches brand between building a send and firing it would otherwise send
    brand 1's campaign as brand 2 — the content would be brand 1's, the record
    would say brand 2, and every consequence downstream (point 8's candidate
    scoping, per-brand reporting, and the per-brand consent of Phase 2) would
    follow the wrong one.

    `send_instances.brand_id` is the arbiter of record once written; this is
    where its value comes from.
    """
    from app.campaigns.db_models import CampaignDB, VariantDB
    from app.snapshots.db_models import SnapshotDB

    brand_id = (
        db.query(CampaignDB.brand_id)
        .join(VariantDB, VariantDB.campaign_id == CampaignDB.id)
        .join(SnapshotDB, SnapshotDB.variant_id == VariantDB.id)
        .filter(SnapshotDB.id == snapshot_id)
        .scalar()
    )
    if brand_id is None:
        raise ValueError(
            f"Snapshot {snapshot_id} does not resolve to a campaign, so the sending "
            "brand cannot be determined. Refusing rather than guessing one."
        )
    return brand_id


def create_send_instance(
    db: Session,
    snapshot_id: int,
    name: str,
    status: str = "draft",
    provider: str | None = None,
    scheduled_at=None,
    audience_group_id: int | None = None,
    from_address: str | None = None,
    *,
    brand_id: int,
) -> SendInstance:
    # **The snapshot decides the brand; the caller only proves it may act
    # there.** `brand_for_snapshot` has always been the arbiter of which brand
    # a send belongs to, and that does not change — what is new is refusing a
    # caller who is working in a different one. Reading the brand off the
    # caller instead would let a request in brand A mint a send that renders
    # brand B's snapshot.
    snapshot_brand = brand_for_snapshot(db, snapshot_id)
    if snapshot_brand != brand_id:
        raise ValueError(f"Snapshot {snapshot_id} not found")

    send_instance = SendInstanceDB(
        snapshot_id=snapshot_id,
        brand_id=snapshot_brand,
        name=name,
        status=status,
        provider=provider,
        scheduled_at=scheduled_at,
        audience_group_id=audience_group_id,
        from_address=from_address,
    )

    db.add(send_instance)
    db.commit()
    db.refresh(send_instance)

    return to_send_instance(send_instance)


def _audience_group_in_brand(db: Session, group_id: int, brand_id: int):
    """The audience service's scoped getter, imported where it is used.

    Named locally because `get_group` reads ambiguously in a delivery module —
    there are several kinds of group a send could mean.
    """
    from app.audience.service import get_group

    return get_group(db, group_id, brand_id=brand_id)


class NotInBrand(ValueError):
    """A snapshot or audience the caller's brand does not own — which answers
    exactly as a missing one does (ADR-172 point 6). Its own type so a JSON
    route maps it to 404 without reading the message; a `ValueError` so the
    Jinja route, which catches that, is unchanged."""


def prepare_send_from_audience(
    db: Session,
    snapshot_id: int,
    name: str,
    audience_group_id: int,
    provider: str,
    from_address: str | None = None,
    audience_resolution_mode: str = "rerun",
    scheduled_at=None,
    *,
    brand_id: int,
    skip_without_resolution: bool = False,
) -> SendInstanceDB:
    """Materialize a planned send: resolve the audience group to its live
    recipient set (consent-gated) and create one DeliveryExecution per
    recipient, all in status "created". Nothing is sent here. Raises ValueError
    on an empty audience or one exceeding the recipient cap.

    **Every send re-resolves its audience (ADR-176 point 4, implemented
    2026-09-29), and `"freeze"` is refused.** The executions created here are a
    *preview*: the group is re-resolved and reconciled immediately before the
    send fires (`reconcile_executions_to_audience`). A send therefore goes to
    whoever qualifies at the moment it goes out, by construction rather than by
    configuration — which is what makes an exclusion segment written after
    planning actually remove somebody. Under `"freeze"` point 1's precedence
    change would have been true of the resolver and false of the send: a rule
    that reads as a safety and is not one.

    **`audience_resolution_mode` survives as a parameter deliberately**, rather
    than being deleted. Refusing the old value by name says what changed and
    where it is written down; dropping the parameter would greet the same
    caller with `unexpected keyword argument`, which is a fact about Python and
    not about this system. The column it writes is kept for the same reason —
    see `SendInstanceDB.audience_resolution_mode`.

    `scheduled_at` set → status "scheduled" (fires later via
    process_due_scheduled_sends); otherwise "draft" (fires on manual Trigger)."""
    # Imported here rather than at module load to keep the delivery→audience
    # dependency local (audience never imports delivery).
    from app.audience.service import resolve_audience
    from app.settings.service import get_max_send_recipients

    if audience_resolution_mode == "freeze":
        raise ValueError(
            "audience_resolution_mode 'freeze' was removed by ADR-176 point 4: "
            "a send goes to whoever qualifies when it goes out, so consent and "
            "exclusions are current at the only moment that matters. Existing "
            "rows keep the value because they record how those sends were "
            "planned; new ones cannot be created with it."
        )
    if audience_resolution_mode != "rerun":
        raise ValueError("audience_resolution_mode must be 'rerun'")

    # A naive scheduled_at (e.g. from a datetime-local input, local wall-clock)
    # must be made timezone-aware before it hits the timestamptz column —
    # otherwise Postgres reinterprets it in the session TZ and the "<= now()"
    # due-check drifts by the UTC offset. astimezone() attaches the local tz.
    if scheduled_at is not None and scheduled_at.tzinfo is None:
        scheduled_at = scheduled_at.astimezone()

    # Resolved against the channel this send will actually go out on. The
    # variant is read once here and used for both the audience gate and the
    # executions' channel, so the two cannot disagree about what is being sent.
    plan_variant = (
        db.query(VariantDB)
        .join(SnapshotDB, SnapshotDB.variant_id == VariantDB.id)
        .filter(SnapshotDB.id == snapshot_id)
        .first()
    )
    plan_channel = plan_variant.channel if plan_variant else DEFAULT_CHANNEL

    # **Both halves are checked against the caller's brand before anything is
    # materialised.** A send binds a snapshot to an audience group, and either
    # one reaching across the boundary produces a send that renders one brand's
    # content to another brand's list. Refused here rather than filtered later,
    # because this function writes one execution per recipient.
    snapshot_brand = brand_for_snapshot(db, snapshot_id)
    if snapshot_brand != brand_id:
        raise NotInBrand(f"Snapshot {snapshot_id} not found")
    if _audience_group_in_brand(db, audience_group_id, brand_id) is None:
        raise NotInBrand(f"Audience group {audience_group_id} not found")

    # Refused now rather than when somebody fires it. `get_provider` would
    # refuse a provider that cannot carry this channel at send time — a push
    # planned through resend, or a name that is no provider at all — and by
    # then the send has been reviewed and scheduled. The Jinja form only offers
    # what `providers_for_channel` lists; a JSON client is told the same list.
    offered = [p["name"] for p in providers_for_channel(plan_channel)]
    if provider not in offered:
        raise ValueError(
            f"Provider {provider!r} cannot deliver on the {plan_channel!r} channel. "
            f"Choose one of: {', '.join(offered)}."
        )

    # The purpose comes from the snapshot's frozen brand profile (ADR-195):
    # it decides the audience floor and is written on every execution.
    plan_purpose = _purpose_of_snapshot(db, snapshot_id)
    recipients = resolve_audience(db, audience_group_id, channel=plan_channel, purpose=plan_purpose)
    if not recipients:
        raise ValueError(
            "The selected audience resolves to 0 consenting recipients — nothing to send."
        )

    cap = get_max_send_recipients(db)
    if len(recipients) > cap:
        raise ValueError(
            f"The selected audience has {len(recipients)} recipients, over the send cap of {cap}. "
            "Raise the cap in Settings or narrow the audience."
        )

    send_instance = SendInstanceDB(
        snapshot_id=snapshot_id,
        brand_id=snapshot_brand,
        name=name,
        status="scheduled" if scheduled_at else "draft",
        provider=provider,
        audience_group_id=audience_group_id,
        from_address=from_address or None,
        audience_resolution_mode=audience_resolution_mode,
        skip_without_resolution=skip_without_resolution,
        scheduled_at=scheduled_at,
    )
    db.add(send_instance)
    db.flush()  # assign send_instance.id before creating child executions

    # **The channel comes off the variant** (ADR-160 point 4), read at plan
    # time because the inbound feedback path depends on the execution row
    # carrying it (ADR-163 addendum point 1) — a bounce arriving weeks later
    # has only this row to say which channel it was about.
    #
    # Written rather than defaulted, which is the point of this change: the
    # column has defaulted to 'email' since it was added, so every execution
    # ever created claimed email whatever it was. Purpose still defaults,
    # because nothing carries one yet.
    for recipient in recipients:
        db.add(
            DeliveryExecutionDB(
                send_instance_id=send_instance.id,
                channel=plan_channel,
                # Said rather than defaulted (task-42): marketing, or
                # transactional when the snapshot's profile is (ADR-195).
                purpose=plan_purpose,
                recipient_id=recipient.id,
                status="created",
                provider=provider,
            )
        )

    db.commit()
    db.refresh(send_instance)
    return send_instance


def reconcile_executions_to_audience(db: Session, send_instance: SendInstanceDB) -> set[int] | None:
    """Re-resolve this send's audience and adjust THIS send's executions.

    **Called for every send since ADR-176 point 4** (2026-09-29), rather than
    only for the sends that asked. It is the mechanism that makes an exclusion
    segment written after planning actually remove somebody.

    **Scoped to one send instance, which answers a question asked on
    2026-09-18**: if two variants of a campaign share an audience group, can
    one send's re-resolution reach the other's executions? It cannot. Every
    query below filters on `send_instance_id`, and nothing here writes to the
    group. The question was originally asked about a "freeze" send and a
    "rerun" one; the modes are gone and the isolation is what mattered.

    The sharper version of that worry is real and answered elsewhere: a push
    that goes out first can *change the world* — someone complains, the provider
    reports it, they are opted out — and a later email send must honour that. It
    does, and by two mechanisms now rather than one. This function drops them,
    and the send-time gate in `send_send_instance` drops them again (ADR-163
    point 7, the P0). **That the gate is now the second line rather than the
    only one is a hazard for its tests, not a reason to remove it**: a send with
    no audience group never reaches this function, so the gate is still the only
    thing standing between an opted-out recipient and a mail.

    Which is also why a separate "audience snapshot" entity is not needed: the
    executions already materialise the audience, and a second mechanism for the
    same thing would be one more place for the two to disagree.

    **What it does:** re-resolve the audience group right before firing and
    reconcile executions — add one for each newly-matching recipient, and drop
    executions for recipients who no longer match *and* haven't sent yet (an
    already-sent execution is history and is left as-is). Enforces the recipient
    cap on the freshly-resolved set. No-op if the send has no audience group.

    **Returns the current members** (None without an audience group), so the
    send loop can refuse anyone outside them whose execution is not final.
    Only a `created` row is deleted here; a `failed` one stayed, and the retry
    mailed a person the audience no longer includes (task-328).
    """
    if not send_instance.audience_group_id:
        return None

    from app.audience.service import resolve_audience
    from app.settings.service import get_max_send_recipients

    # The channel the send goes out on is its variant's, exactly as
    # `prepare_send_from_audience` derives it — not "whatever the first
    # execution says", which fell back to email once every planned execution
    # had been dropped. A "rerun" send re-resolves WHO is targeted, and must
    # ask about the channel it was planned for.
    rerun_channel = channel_of_send(db, send_instance)
    # From the snapshot, as at planning (ADR-195) — not from the executions,
    # which can all have been dropped by now.
    rerun_purpose = _purpose_of_snapshot(db, send_instance.snapshot_id)
    resolved_ids = {
        r.id for r in resolve_audience(
            db, send_instance.audience_group_id, channel=rerun_channel, purpose=rerun_purpose
        )
    }

    cap = get_max_send_recipients(db)
    if len(resolved_ids) > cap:
        raise ValueError(
            f"Re-resolved audience has {len(resolved_ids)} recipients, over the send cap of {cap}."
        )

    existing = (
        db.query(DeliveryExecutionDB)
        .filter(DeliveryExecutionDB.send_instance_id == send_instance.id)
        .all()
    )
    existing_by_recipient = {e.recipient_id: e for e in existing}

    # Drop no-longer-matching that haven't sent.
    for execution in existing:
        if execution.recipient_id not in resolved_ids and execution.status == "created":
            db.delete(execution)

    # Add newly-matching.
    for recipient_id in resolved_ids:
        if recipient_id not in existing_by_recipient:
            db.add(
                DeliveryExecutionDB(
                    send_instance_id=send_instance.id,
                    recipient_id=recipient_id,
                    status="created",
                    provider=send_instance.provider,
                    # Said, not defaulted: a late joiner on a push send was
                    # planned as an email until 2026-10-02 (task-42).
                    channel=rerun_channel,
                    purpose=rerun_purpose,
                )
            )

    db.commit()
    return resolved_ids


def recipients_now(db: Session, send_instance: SendInstanceDB) -> int:
    """How many people this send would mail if it went out now (task-341):
    its audience resolved again, read-only, with its purpose (ADR-195), or
    the planned recipients of a send without an audience group. The number an
    integration's unattended ceiling is compared with."""
    if send_instance.audience_group_id:
        from app.audience.service import resolve_audience

        return len(resolve_audience(
            db, send_instance.audience_group_id, channel=channel_of_send(db, send_instance),
            purpose=_purpose_of_snapshot(db, send_instance.snapshot_id),
        ))
    return (db.query(DeliveryExecutionDB)
            .filter(DeliveryExecutionDB.send_instance_id == send_instance.id,
                    DeliveryExecutionDB.status == "created")
            .count())


def process_due_scheduled_sends(
    db: Session, *, brand_id: int, ceiling: int | None = None, held: list | None = None,
) -> list[int]:
    """Fire every scheduled send of this brand whose time has arrived. This is
    the operation a scheduler drives — a cron job, worker, or automation
    platform (n8n) calls it on an interval; the architecture just exposes the
    seam rather than baking in a specific scheduler. Returns the ids of the send
    instances it triggered.

    **One brand per call** (task-315). It used to sweep every brand while its
    route checked `sends.execute` in the caller's working brand only, so a
    credential for brand A fired brand B's mail. The working brand is carried
    in like everywhere else (ADR-172); a deployment with several brands calls
    this once per brand, each call authorised where it lands.

    `ceiling` is an integration's unattended ceiling when one drives the sweep
    (task-341): a due send that would mail more is not fired but appended to
    `held` as `(send_instance_id, recipients)`, for the route to hold for a
    person, and stays scheduled. A person's sweep passes none."""
    due = (
        db.query(SendInstanceDB)
        .filter(
            SendInstanceDB.brand_id == brand_id,
            SendInstanceDB.status == "scheduled",
            SendInstanceDB.scheduled_at.isnot(None),
            SendInstanceDB.scheduled_at <= func.now(),  # DB-side comparison avoids tz drift
        )
        .all()
    )
    triggered = []
    for send_instance in due:
        if ceiling is not None:
            size = recipients_now(db, send_instance)
            # 0 means never, whatever the count (Codex doc-17): an empty
            # send is held too, as on the fire route.
            if ceiling == 0 or size > ceiling:
                if held is not None:
                    held.append((send_instance.id, size))
                continue
        try:
            send_send_instance(
                db, send_instance_id=send_instance.id,
                brand_id=send_instance.brand_id,
            )
            triggered.append(send_instance.id)
        except Exception:
            logger.exception("scheduled send failed: send_instance_id=%s", send_instance.id)
    return triggered


def list_send_instances_for_snapshot(
    db: Session,
    snapshot_id: int,
    *,
    brand_id: int,
) -> list[SendInstance]:
    records = (
        db.query(SendInstanceDB)
        .filter(
            SendInstanceDB.snapshot_id == snapshot_id,
            SendInstanceDB.brand_id == brand_id,
        )
        .order_by(SendInstanceDB.created_at.desc())
        .all()
    )

    return [to_send_instance(record) for record in records]


@dataclass
class TestSendResult:
    """What a test send did, for a caller to render."""

    success: bool
    to: str
    provider: str
    provider_message_id: str | None = None
    message: str | None = None
    #: Set when the chosen variant could not be rendered and a plain body went
    #: instead. **Not an error** — the send still happened, and the operator
    #: needs to know they are looking at the fallback rather than their
    #: newsletter. Losing this note would make a failed render look like a
    #: successful preview.
    render_note: str | None = None


def _purpose_of_snapshot(db: Session, snapshot_id: int | None) -> str:
    """A send's purpose, from its snapshot's frame (ADR-195)."""
    from app.rendering.frame import send_purpose

    snapshot = db.query(SnapshotDB).filter(SnapshotDB.id == snapshot_id).first() if snapshot_id else None
    return send_purpose(snapshot.render_context if snapshot else None)


def send_test_email(
    db: Session,
    *,
    to: str,
    subject: str,
    provider: str,
    brand_id: int,
    variant_id: int | None = None,
    recipient_id: int | None = None,
) -> TestSendResult:
    """Send one real email, optionally rendering a variant into it.

    Composed in `app/frontend/router.py` until 2026-09-20 (inventory B9) with
    no service function at all — the only remaining item where a client would
    have had to reimplement orchestration rather than call something. Four
    decisions live here:

    **It renders through the EMAIL path on purpose.** This sends an email, so a
    variant of another channel is refused by that path rather than returning an
    empty document. Before the email renderer learned to refuse, a push variant
    rendered as a 252-character empty shell, was mailed to a real address, and
    was reported as a success — because nothing raised, the handler below never
    fired.

    **It renders in SEND mode, not preview mode.** A test send is the one
    action whose entire purpose is "show me what recipients will get", and
    preview mode reads the live, mutable `ContentRecordDB.content` — so an
    unpublished headline edit appeared in the test and the real send shipped
    the last frozen version instead, silently, because a version existed. The
    variant-editor design interview (2026-09-26, question 4.3) settled this:
    a test send shows what would actually be sent at that moment, drift
    included, so a manager notices the drift.

    **A render failure never blocks the send.** The point of this screen is to
    prove the provider path works; a broken variant should not stop an operator
    finding out whether mail leaves the building at all. The fallback body goes
    instead and `render_note` says so.

    **An unknown provider is a failed result, not an exception.** The operator
    typed a name; being told it is wrong is the answer, not a stack trace.

    `brand_id` is required and the variant is resolved through the rendering
    path's own scoped check: the router passed a bare id, so this was a small
    brand gap as well — the same shape B15 had, and for the same reason.
    """
    from app.rendering.renderers.base import RenderedArtifact
    # Imported here, at call time, and not at the top of the file: the module
    # attribute is read when the test send runs, so replacing the renderer
    # (a test making it fail) reaches this call. Ruff's F811 once removed the
    # local copy as redundant beside a top-level one; the top-level one went.
    from app.rendering.service import UnpublishedContentError, render_variant_html

    to = to.strip()

    # **Every email carries the sender's legal details (ADR-194), a test one
    # too**: the variant's brand profile, or the brand's default without a
    # variant. Unlike a render failure, an incomplete profile stops the test:
    # a test of an email that may not be sent proves nothing about it. The
    # unsubscribe wording is shown unlinked: a test has no token, and so no
    # one-click header either (ADR-191, Negative).
    from app.brand_profiles.service import missing, profile_of_variant
    from app.brand_profiles.structure import profile_structure
    from app.campaigns.service import get_variant
    from app.rendering.service import legal_footer_html

    variant_row = get_variant(db, variant_id, brand_id=brand_id) if variant_id is not None else None
    profile = profile_of_variant(db, variant_row, brand_id) if variant_row is not None else None
    if profile is None:
        from app.brand_profiles.service import default_profile

        profile = default_profile(db, brand_id)
    if lacking := missing(profile):
        labels = {f.name: f.label for f in profile_structure()}
        return TestSendResult(
            success=False, to=to, provider=provider,
            message=(
                f'Nothing was sent: the brand profile "{profile.name}" is missing '
                f"{', '.join(labels.get(name, name) for name in lacking)}. Every email "
                "carries the sender's legal details; fill them in under Settings, Brand profiles."
            ),
        )
    from app.recipients.consent import MARKETING as _MARKETING

    footer = legal_footer_html(
        {"language": profile.language, "values": dict(profile.field_values or {})},
        # Only a marketing email has an unsubscribe line at all (ADR-195 point 3).
        unsubscribe_unlinked=profile.kind == _MARKETING,
    )

    fallback = (
        f"<h1>{subject}</h1>"
        "<p>Test email from the newsletter reference build.</p>"
        f"{footer}"
    )
    render_note = None
    html = fallback

    if variant_id is not None:
        if variant_row is None:
            render_note = (
                f"Variant {variant_id} is not available here; sent a plain test "
                "body instead."
            )
        else:
            try:
                html = render_variant_html(
                    db, variant_id, recipient_id=recipient_id, mode="send", footer=footer,
                )
            except UnpublishedContentError as error:
                # **Caught ahead of the generic handler, for its message.**
                # Send mode refuses content that has never been frozen, and
                # that refusal is a fact about the variant rather than a
                # renderer hiccup — folding it into "Could not render variant
                # (...)" would hand the operator a vague failure in place of
                # the one thing they can act on. Still sends, still falls back
                # to the plain body: the rule above is unchanged.
                render_note = (
                    f"Content record {error.content_record_id} has never been "
                    "published, so this variant cannot be sent yet — freeze a "
                    "version first. Sent a plain test body instead."
                )
                html = fallback
            except Exception as error:  # never block the send on a render hiccup
                render_note = (
                    f"Could not render variant ({error}); sent a plain test body "
                    "instead."
                )
                html = fallback

    try:
        sent = get_provider(provider).send(
            {"email": to}, RenderedArtifact.email(html=html, subject=subject),
        )
    except ValueError as error:  # unknown provider
        return TestSendResult(
            success=False, to=to, provider=provider,
            message=str(error), render_note=render_note,
        )

    return TestSendResult(
        success=sent.success,
        to=to,
        provider=provider,
        provider_message_id=sent.provider_message_id,
        message=sent.message,
        render_note=render_note,
    )


#: What a test's subject starts with, so nobody mistakes it for the real send.
TEST_SUBJECT_PREFIX = "[Test] "


def frame_now(db: Session, variant_id: int, *, brand_id: int) -> dict | None:
    """The variant's frame as freezing it would make it now — built in memory,
    never stored (ADR-183 addendum 2026-10-13). None when the variant is not
    this brand's. Raises UnpublishedContentError like a freeze does."""
    from app.campaigns.service import get_variant
    from app.rendering.frame import build_frame

    if get_variant(db, variant_id, brand_id=brand_id) is None:
        return None
    return build_frame(db, variant_id)


def render_now(db: Session, frame: dict, recipient_id: int | None = None):
    """Lay an unstored frame out as a test or preview shows it: no unsubscribe
    token, so the legal wording shows unlinked on a marketing email (ADR-194)."""
    from app.recipients.consent import MARKETING as _MARKETING
    from app.rendering.frame import render_frame, send_purpose

    artifact, _ = render_frame(
        db, frame, recipient_id=recipient_id, unsubscribe_unlinked=send_purpose(frame) == _MARKETING,
    )
    return artifact


def test_variant(
    db: Session, variant_id: int, *, to: str, provider: str = "mock", from_address: str | None = None,
    recipient_id: int | None = None, brand_id: int,
) -> TestSendResult | None:
    """Mail one test of a variant to one typed address (task-67; ADR-183
    addenda 2026-10-12 and 2026-10-13). None when the variant is not this
    brand's.

    **The email as freezing it would make it now**, built in memory and never
    stored, so a test can come before planning without leaving a snapshot
    behind; as `recipient_id` would get it, with its subject marked as a test,
    through the chosen provider. **A test, not a delivery:** no execution, no
    unsubscribe token or link, no tracking (ADR-191). Raises ValueError for a
    push variant or a brand profile that may not send.
    """
    from app.rendering.frame import expression_refusal, profile_refusal

    frame = frame_now(db, variant_id, brand_id=brand_id)
    if frame is None:
        return None
    if frame.get("channel") != "email":
        raise ValueError("a push cannot be tested by email; the preview shows what it carries")
    if refusal := profile_refusal(frame) or expression_refusal(frame):
        raise ValueError(refusal)
    to = to.strip()
    artifact = render_now(db, frame, recipient_id)
    artifact.envelope["subject"] = TEST_SUBJECT_PREFIX + (artifact.envelope.get("subject") or "")
    sent = get_provider(provider, from_address=from_address, channel="email").send({"email": to}, artifact)
    return TestSendResult(
        success=sent.success, to=to, provider=provider,
        provider_message_id=sent.provider_message_id, message=sent.message,
    )


def freeze_and_plan(db: Session, variant_id: int, *, brand_id: int, **plan) -> SendInstanceDB:
    """Freeze the variant and plan its send, as one action (ADR-183 addendum
    2026-10-13): the snapshot exists only for a send that was planned. A plan
    the audience, the cap or the provider refuses takes its snapshot with it.
    Raises what freezing and planning raise."""
    from app.snapshots.service import create_snapshot_for_variant

    snapshot = create_snapshot_for_variant(db, variant_id, brand_id=brand_id)
    try:
        return prepare_send_from_audience(db, snapshot_id=snapshot.id, brand_id=brand_id, **plan)
    except Exception:
        db.rollback()
        db.query(SnapshotDB).filter(SnapshotDB.id == snapshot.id).delete(synchronize_session=False)
        db.commit()
        raise


def send_send_instance(
    db: Session,
    send_instance_id: int,
    *,
    brand_id: int,
) -> str:
    """Fire a planned send. Returns its persisted outcome — sent,
    partial_failed, failed or no_recipients — so a caller reports what
    happened rather than assuming success (task-323)."""
    # Row lock + status guard: two concurrent calls both reading "draft"
    # before either commits would otherwise both proceed to send. FOR UPDATE
    # serializes the read-check-write of the status transition itself — the
    # second caller blocks here, then re-reads the row (now "sending"/"sent")
    # once the first commits, and gets rejected below instead of also sending.
    send_instance = (
        db.query(SendInstanceDB)
        .filter(
            SendInstanceDB.id == send_instance_id,
            # **Inside the locked query, not before or after it.** ADR-172
            # point 5 wants the brand in the SELECTING query everywhere; here
            # it matters more than anywhere else, because checking the brand
            # separately would reintroduce exactly the check-then-act window
            # this `FOR UPDATE` exists to close. An instance in another brand
            # is not found, so it is never locked and never sent.
            SendInstanceDB.brand_id == brand_id,
        )
        .with_for_update()
        .first()
    )

    if send_instance is None:
        raise ValueError(
            f"SendInstance {send_instance_id} not found"
        )

    if send_instance.status in ("sending", "sent"):
        raise ValueError(
            f"SendInstance {send_instance_id} is already {send_instance.status} — refusing to send again"
        )

    # **ADR-174 point 3, and this is the enforcement rather than the courtesy.**
    # `send_fire.describe()` shows the same finding so the reviewer can fix it,
    # but a disabled button is not a control: an orchestrator calls this
    # directly and `process_due_scheduled_sends` calls it on a timer.
    #
    # **Before the status transition, deliberately.** The first version of this
    # sat after the snapshot lookup, which is after the line below — and a
    # refused send was left stranded in "sending", unsendable and unretryable,
    # which is the defect `docs/queue` already records about this transition
    # being committed ahead of fallible preflight steps. A new check must not
    # add to it.
    #
    # Before the loop, not inside it: these modules do not depend on who
    # receives the mail, so the answer is the same for every recipient. The
    # per-recipient half — a slot that resolved, for one person, to content
    # missing a field — is a skip rather than a block and is deliberately not
    # here.
    from app.snapshots.db_models import SnapshotDB as _Snapshot

    snapshot = db.query(_Snapshot).filter(
        _Snapshot.id == send_instance.snapshot_id
    ).first()
    if snapshot is None:
        raise ValueError(
            f"Snapshot {send_instance.snapshot_id} not found"
        )
    # **The frame is what is sent** (ADR-183): a snapshot made before it has
    # none, and is refused rather than sent from live state — which is exactly
    # what made an edit after approval go out unreviewed.
    from app.rendering.frame import is_frame, missing_required_in_frame

    if not is_frame(snapshot.render_context):
        raise ValueError(
            f"Snapshot {snapshot.id} was made before snapshots froze their content "
            "(ADR-183) and cannot be sent. Take a new snapshot and plan the send from it."
        )
    gaps = missing_required_in_frame(snapshot.render_context)
    if gaps:
        named = ", ".join(f"{kind}.{field}" for _, kind, field in gaps)
        raise ValueError(
            f"Variant {snapshot.variant_id} is missing required content "
            f"({named}), so this send is refused. An empty required field "
            "reaches the recipient with nothing in it, and the first party "
            "to notice is them."
        )
    # Every email carries its brand profile's legal details (ADR-194): a frame
    # without them, or with a required one empty, is refused here, before the
    # claim, like missing content.
    from app.rendering.frame import expression_refusal, profile_refusal

    if (refusal := profile_refusal(snapshot.render_context)) is not None:
        raise ValueError(refusal)
    # Its texts use an entry with no text in the message's language (ADR-199).
    if (refusal := expression_refusal(snapshot.render_context)) is not None:
        raise ValueError(refusal)

    # Subject line comes from the variant (recipient-facing copy), not the
    # send_instance.name (an internal label). Fall back to the send_instance
    # name only if the variant has no subject set, so older data still sends.
    variant = (
        db.query(VariantDB)
        .filter(VariantDB.id == snapshot.variant_id)
        .first()
    )
    # Only the fallback. The subject itself rides on the artifact's envelope,
    # filled by the renderer from the envelope module (ADR-162 point 1) — this
    # is what a variant with no envelope copy at all falls back to, and reading
    # `variant.subject` here would read a column nothing writes any more.
    subject = send_instance.name

    # Refused up front if the adapter cannot carry this channel, rather than
    # failing at the vendor with a message about a malformed request.
    provider = get_provider(
        send_instance.provider or "mock",
        from_address=send_instance.from_address,
        channel=variant.channel if variant else DEFAULT_CHANNEL,
    )

    # A real marketing email carries an unsubscribe link built from
    # PUBLIC_BASE_URL and fixed into it for good (ADR-191). Unset, it fell back
    # to localhost silently, so every mail of the run had a dead link (task-330).
    # Refused here, before the claim, so the send keeps its status and can be
    # retried once the setting is fixed. The mock reaches no inbox.
    if provider.reaches_real_inboxes and (variant.channel if variant else DEFAULT_CHANNEL) == "email":
        carries_link = db.query(DeliveryExecutionDB.id).filter(
            DeliveryExecutionDB.send_instance_id == send_instance.id,
            DeliveryExecutionDB.purpose == MARKETING,
        ).first() is not None
        from app.subscriptions.service import public_base_url_problem

        problem = public_base_url_problem() if carries_link else None
        if problem:
            raise ValueError(f"This send is refused: {problem}. Set it to the company's public https address.")

    # **Everything above this line only reads, and everything below it is
    # inside the handler** (task-14). The status transition is the claim: once
    # it is committed, every later attempt is refused by the guard above, so an
    # exception that escaped between here and the send loop used to leave the
    # instance in "sending" forever with nothing sent and no route back — and
    # through approvals the request was recorded failed while the send stayed
    # wedged. The snapshot lookup, provider construction and channel
    # validation used to sit after this line; they only read, so they moved
    # above it, and a send they refuse keeps its status and can be retried
    # once the configuration is fixed.
    send_instance.status = "sending"
    db.commit()

    # Without this every commit, two per person, makes the session forget all it
    # has loaded and fetch it again (task-127.1). `_in_groups` says what is
    # read fresh instead, and when.
    expires = db.expire_on_commit
    db.expire_on_commit = False
    try:
        with checked_once_per_group(), group_lookups.group_lookups(db):
            _deliver_claimed(db, send_instance, snapshot, variant, subject, provider)
    except Exception:
        # Any exception, not just ValueError: a database error in the slot
        # query strands a send exactly as surely as a refused provider.
        # "failed" is retryable — the guard refuses only sending and sent.
        # Rolled back first, because a failed statement leaves the session
        # unable to commit anything; executions already sent were committed
        # one by one inside the loop and are not undone by this.
        db.rollback()
        db.query(SendInstanceDB).filter(
            SendInstanceDB.id == send_instance.id
        ).update({"status": "failed"}, synchronize_session=False)
        db.commit()
        raise
    finally:
        db.expire_on_commit = expires
        db.expire_all()
    return send_instance.status


#: How many people a send works through before it looks everything up again that
#: is the same for all of them.
SEND_GROUP = 100


def _in_groups(db: Session, executions: list, shared: dict, mails, targets: dict):
    """The executions one by one, each read fresh, in groups (task-127.1).

    **At the start of a group everything is forgotten:** loaded records, slot
    rankings that do not depend on the person, and the look at the module
    files, and whatever `group_lookups` keeps; the mails built so far too, if
    those files changed. So a change made during a send counts from the next group on.

    **Each person's own execution is read again right before their turn.** It
    is what keeps a second run of the same send, after a release of one that
    was slow and not dead (ADR-192), from mailing them twice."""
    # Noted before anything is forgotten: asking a forgotten record for its id
    # reads it again, one by one.
    address_ids = [[t.id for t in targets.get(e.recipient_id, ())] for e in executions]
    for position, execution in enumerate(executions):
        if position % SEND_GROUP == 0:
            db.expire_all()
            shared.clear()
            begin_group()
            mails.begin_group()
            group_lookups.begin_group(db)
            # The group's addresses in one query, not one by one (task-127.9).
            group = [i for ids in address_ids[position:position + SEND_GROUP] for i in ids]
            db.query(AddressabilityDB).filter(AddressabilityDB.id.in_(group)).all()
        db.refresh(execution)
        yield execution


def _combined_result(results: list[SendResult]) -> SendResult:
    """One execution's outcome from its addresses' outcomes (ADR-205 point 4).

    Sent if any address accepted it: the person got it. Otherwise uncertain if
    any address may have — never resent, like every uncertain delivery
    (task-318). Otherwise failed, with each distinct reason. A pick-one channel
    has one address, so its result passes through unchanged.
    """
    if len(results) == 1:
        return results[0]
    accepted = [r for r in results if r.success]
    if accepted:
        return SendResult(success=True, provider_message_id=accepted[0].provider_message_id,
                          message=f"accepted by {len(accepted)} of {len(results)} addresses")
    uncertain = [r for r in results if r.uncertain]
    if uncertain:
        return SendResult(success=False, uncertain=True, message=uncertain[0].message)
    reasons = list(dict.fromkeys(r.message or "no reason given" for r in results))
    return SendResult(success=False, message="; ".join(reasons))


def _deliver_claimed(db: Session, send_instance, snapshot, variant, subject, provider) -> None:
    """Everything `send_send_instance` does after claiming the instance.

    Separate so the caller can wrap ALL of it in one failure handler — the
    property task-14 is about. Nothing here may assume it can leave the parent
    in "sending": the caller moves it to "failed" on any exception.
    """
    send_instance_id = send_instance.id

    # The audience is re-resolved against the group right now, just before
    # sending, so a send reflects who matches at send time — not who matched
    # when it was planned. **Unconditional since ADR-176 point 4**: this was
    # `if audience_resolution_mode == "rerun"`, which meant an exclusion
    # segment written after planning reached the resolver and not the send.
    # A send planned before that date still re-resolves, which is the point —
    # the column records how it was planned, not what it may do.
    #
    # No-op for a send with no audience group: `reconcile_executions_to_audience`
    # returns early, and those executions were never group-derived.
    members = reconcile_executions_to_audience(db, send_instance)


    # Decision slots on this variant. Rendering only *looks up* an existing
    # resolution per recipient (rendering/service.resolve_content_for_module),
    # so without resolving here a recipient with no prior resolution would get
    # the personalized module hidden — and engagement on it couldn't be
    # attributed. Resolve per recipient at send so they receive their content
    # and we record what they got (DecisionResolutionDB = the audit of it).
    # Per-recipient scope reuses the strategies' existing behavior; the broader
    # segment-vs-person resolution-scope question is the open Needs-ADR item.
    from app.campaigns.db_models import DecisionSlotDB
    from app.decision.service import execute_decision_slot

    from app.decision.sets import latest_pick_set
    from app.rendering.frame import render_frame, slot_ids, artifact_hash, hand_bound_ids, what_rendered
    from app.rendering.shared_mail import SharedMails

    # The frame's slots, not the variant's: a slot added after the snapshot is
    # not in what was approved (ADR-183).
    # In the frame's module order: a slot further down passes over what an
    # earlier slot already shows (ADR-084 addendum 2026-10-11, point 3).
    frame_slot_ids = list(slot_ids(snapshot.render_context))
    hand_bound = hand_bound_ids(snapshot.render_context)
    decision_slots = sorted(
        db.query(DecisionSlotDB).filter(DecisionSlotDB.id.in_(frame_slot_ids)).all(),
        key=lambda slot: frame_slot_ids.index(slot.id),
    )

    executions = (
        db.query(DeliveryExecutionDB)
        .filter(
            DeliveryExecutionDB.send_instance_id
            == send_instance_id
        )
        .all()
    )

    # THE SEND-TIME GATE (ADR-163 point 7). Run here, immediately before the
    # send loop, for every send without exception.
    #
    # This is the P0 fix. A send materialised its executions at plan time and,
    # before this, never looked at permission again, so a recipient who opted
    # out in between was still mailed.
    #
    # **Re-resolving the audience is not a substitute for this, and since
    # ADR-176 point 4 made re-resolution unconditional it can look like one.**
    # It is not, for two reasons. Re-resolution changes *who is targeted* and
    # this changes *who may be contacted* — different questions that currently
    # agree on consent and do not agree on suppression or addressability. And
    # `reconcile_executions_to_audience` returns early for a send with no
    # audience group, so for those sends this gate is the only thing there is.
    #
    # Set operations, one query per stage, so per-stage attribution costs no
    # N+1 (point 10).
    # Channel and purpose come off the execution rows, which carry both since
    # ADR-163's addendum point 1. Every execution of one send instance shares
    # them, so the first is representative; the defaults cover a send with no
    # executions at all.
    send_channel = executions[0].channel if executions else DEFAULT_CHANNEL
    # The purpose from the frame being sent (ADR-195), the same answer the
    # plan wrote on the executions.
    from app.rendering.frame import send_purpose as _frame_purpose

    send_purpose = _frame_purpose(snapshot.render_context)

    gate = run_exclusion_stack(
        db,
        {execution.recipient_id for execution in executions},
        # The send instance records the sending brand and is the arbiter of
        # record, so the gate asks about the brand this mail actually goes out
        # as — not the brand whoever pressed the button happens to be viewing.
        send_instance.brand_id,
        channel=send_channel,
        purpose=send_purpose,
        # Only addresses this provider can carry count as reachable (ADR-205
        # point 3): an APNs token is not a Web Push subscription.
        platforms=provider.push_platforms or None,
    )

    if gate.exclusions:
        logger.warning(
            "send %s: %d of %d recipients excluded at send time — %s",
            send_instance_id,
            len(gate.exclusions),
            len(executions),
            ", ".join(
                f"{exclusion.stage}={sum(1 for e in gate.exclusions if e.stage == exclusion.stage)}"
                for exclusion in {e.stage: e for e in gate.exclusions}.values()
            ),
        )

    shared_rankings: dict = {}
    # Each distinct email built once and filled in per person (task-127.8).
    mails = SharedMails(send_channel)
    for execution in _in_groups(db, executions, shared_rankings, mails, gate.targets):

        # Already sent, by an earlier run of this send that then failed and is
        # being retried (task-318). A known success is never sent again and
        # never rewritten: its provider message id and delivery record are the
        # as-sent evidence (ADR-183). First, before the exclusion check, so a
        # person who opted out since is not relabelled "excluded" either; the
        # opt-out stops future mail, it does not rewrite what was sent.
        if execution.status == "sent":
            continue
        # Already found uncertain by an earlier retry: still never resent, on
        # this retry or any later one (task-318). Found by Codex's regression
        # test 2026-10-09 — the first version skipped only on the retry that
        # made it uncertain, and the one after mailed the person.
        if execution.status == UNCERTAIN:
            continue

        # Left `sending` by an earlier run: the provider was called and gave no
        # answer — it may have sent (task-318, AC #3). Decided by the user: never
        # risk a duplicate. Recorded as `uncertain` and skipped; a large group
        # of these is checked and resent by hand (filter the executions by
        # status, paste the people into an audience group, plan a new send).
        if execution.status == "sending":
            execution.status = UNCERTAIN
            execution.exclusion_reason = (
                "provider outcome unknown: the provider was called and gave no answer, "
                "so this person was not sent again"
            )
            db.commit()
            continue

        # No longer in the send's re-resolved audience (task-328): a row the
        # reconciliation above does not delete because it was attempted
        # before — `failed`, or excluded on an earlier run. Recorded, not
        # deleted, and checked on every run, so someone who rejoins is sent to.
        if members is not None and execution.recipient_id not in members:
            execution.status = "excluded"
            execution.exclusion_reason = f"{STAGE_AUDIENCE}: {REASON_LEFT_AUDIENCE}"
            db.commit()
            continue

        # Excluded by the stack above: record why and move on, before any
        # work is done for this recipient. Ordering matters — a recipient
        # who may not be contacted must not have decision slots resolved
        # (that is AI spend on someone who will not be sent to, the cost
        # reason ADR-163 gives alongside the legal one) and must not be
        # rendered.
        if execution.recipient_id not in gate.eligible:
            execution.status = "excluded"
            execution.exclusion_reason = gate.reason_for(execution.recipient_id)
            logger.info(
                "execution %s excluded: recipient %s — %s",
                execution.id,
                execution.recipient_id,
                execution.exclusion_reason,
            )
            db.commit()
            continue

        # Resolve + persist each decision slot for this recipient before
        # rendering, so their personalized content is chosen and recorded.
        # A slot that finds nothing NOW is remembered, so the render does not
        # fall back to an older stored pick the decision has just refused
        # (task-320) — the stored resolutions stay as history.
        empty_slots: set[int] = set()
        resolved: dict[int, list] = {}
        # What this person already sees, which a slot passes over for its next
        # picks: first every record placed by hand, wherever it sits — a
        # person's pick outranks the engine's (ADR-176 addenda 2026-10-09 and
        # 2026-10-11, task-220) — then each earlier slot's picks (task-109).
        shown: set[int] = set(hand_bound)
        for slot in decision_slots:
            try:
                if execute_decision_slot(db, slot.id, recipient_id=execution.recipient_id,
                                         exclude=frozenset(shown), shared=shared_rankings) is None:
                    empty_slots.add(slot.id)
                else:
                    resolved[slot.id] = latest_pick_set(db, slot.id, execution.recipient_id)
                    shown.update(r.content_record_id for r in resolved[slot.id])
            except ConsentDenied:
                # Unreachable in practice — the stack above already excluded
                # every non-consenting recipient, so this is belt and braces
                # behind it. Deliberately NOT swallowed with the rest: a
                # consent refusal arriving here means the gate and the
                # decision layer disagree about who may be contacted, which
                # is a defect to surface rather than a slot to hide.
                raise
            except ValueError:
                # Strategy resolved nothing — the slot renders hidden
                # (ADR-086) and the send continues. This is the ONLY case
                # this handler is for. Before ADR-163 point 8 it also
                # swallowed the consent guard, which is how a compliance
                # defect came to read as a rendering behaviour.
                empty_slots.add(slot.id)

        # Resolve HTML per recipient rather than reusing one shared
        # variant-level snapshot — decision-slot personalization can
        # resolve different content per recipient within the same
        # variant (ADR-083), so every recipient must get their own
        # rendered HTML, not identical copies of whatever the snapshot
        # happened to freeze for a single (or no) recipient.
        # Through the channel's renderer (ADR-162 point 4), not the email
        # one. An email comes back as HTML with a subject in its envelope;
        # a push comes back as fields. Per recipient rather than reusing
        # the snapshot, because decision-slot personalisation can resolve
        # different content per recipient within one variant (ADR-083).
        # From the snapshot's frame, not the live variant (ADR-183): what was
        # approved is what is sent. Each slot's pick is made now, per
        # recipient, and returned so it can be recorded.
        # The unsubscribe link this message carries (ADR-191): a marketing
        # email gets a token minted now, a footer line and the one-click
        # headers. Recorded below so a reconstruction renders the same footer.
        from app.subscriptions.service import footer_for

        unsubscribe = footer_for(db, execution, send_instance)
        artifact, picks = render_frame(
            db, snapshot.render_context, recipient_id=execution.recipient_id,
            empty_slots=frozenset(empty_slots), unsubscribe=unsubscribe, mails=mails,
            resolved=resolved,
        )

        # Nothing meaningful for this person (task-228; ADR-086 addendum
        # 2026-10-08): skipped, not failed, and the send goes on for everyone
        # else. The floor always applies; the send's "Don't send if no slot
        # resolved" only where the variant had a slot to resolve.
        # The switch is for a fully dynamic variant: with it on, a person is
        # skipped only when no content record shows at all — no slot pick and
        # none placed by hand. Typed-in modules are not content for it, or it
        # would add nothing to the floor (ADR-086 addendum 2026-10-11).
        meaningful, slots = what_rendered(snapshot.render_context, picks)
        skipped = (
            REASON_NOTHING_TO_SHOW if not meaningful
            else REASON_NO_PICK
            if send_instance.skip_without_resolution and slots and not picks and not hand_bound
            # A pick's content used an entry the frame has no text for
            # (ADR-199): never sent with {{name}} in it.
            else f"{REASON_PERSONAL_MISSING}: " + ", ".join("{{" + n + "}}" for n in artifact.personal_missing)
            if artifact.personal_missing
            else None
        )
        if skipped:
            execution.status = "excluded"
            execution.exclusion_reason = f"{STAGE_RENDER}: {skipped}"
            logger.info("execution %s excluded: recipient %s — %s",
                        execution.id, execution.recipient_id, execution.exclusion_reason)
            db.commit()
            continue
        # The envelope comes from the snapshot's frame: the envelope module's
        # subject as it was approved (ADR-162 point 1, ADR-183). A variant
        # with no envelope module has no subject, so the send instance's name
        # stays the fallback it always was.
        if artifact.body is not None and not artifact.envelope.get("subject"):
            artifact.envelope["subject"] = subject

        # Already resolved by stage 1 of the gate, which had to look it up
        # to decide addressability at all. Resolving it again here would
        # reintroduce the per-recipient query the stack exists to avoid,
        # and would let the address that was *checked* differ from the
        # address that is *used*. One row on a pick-one channel, every live
        # one on a fan-out channel (ADR-205 point 4).
        targets = gate.targets[execution.recipient_id]
        fan_out = send_channel in FAN_OUT_CHANNELS

        # Marked and committed before the call (task-318): if the call raises or
        # the process dies, a later run knows this person may have been sent
        # to. Committing here also stores the unsubscribe token before the
        # mail carrying it can leave. An exclusion from an earlier run no longer
        # describes this row — say, someone who left the audience and rejoined
        # (task-328) — so its reason goes with it.
        execution.status = "sending"
        execution.exclusion_reason = None
        db.commit()
        # Stable across retries and practically unique across deployments
        # sharing one provider account (task-327). On a fan-out channel each
        # address is its own delivery, so each gets its own key.
        execution_key = f"delivery-execution-{execution.id}-{execution.created_at:%Y%m%dT%H%M%S%f}"
        outcomes = []
        for target in targets:
            artifact.idempotency_key = f"{execution_key}-address-{target.id}" if fan_out else execution_key
            sent = provider.send(target.value, artifact)
            logger.info(
                "send result: execution_id=%s recipient_id=%s address_id=%s success=%s "
                "provider_message_id=%s message=%s",
                execution.id, execution.recipient_id, target.id, sent.success,
                sent.provider_message_id, sent.message,
            )
            if sent.address_gone:
                # The vendor says this address no longer exists (ADR-205
                # point 5): marked, not deleted, and not a suppression of the
                # person — their other addresses stay live.
                target.status = "expired"
            outcomes.append((target, sent))
        result = _combined_result([sent for _, sent in outcomes])
        # Which of the person's addresses took it (ADR-205 point 4), whatever
        # the execution's outcome: a sent execution carries it in its full
        # record below; one nobody received keeps only this list (task-431),
        # so it never reads as a record of what the person got (ADR-183).
        addresses = [
            {
                "address_id": target.id,
                "outcome": (
                    "sent" if sent.success else "gone" if sent.address_gone
                    else UNCERTAIN if sent.uncertain else "failed"
                ),
                "provider_message_id": sent.provider_message_id,
                "message": sent.message,
            }
            for target, sent in outcomes
        ] if fan_out else None

        if result.uncertain:
            # The provider may have accepted it (task-327): recorded as maybe
            # sent, and like every uncertain execution never sent again.
            execution.status = UNCERTAIN
            execution.exclusion_reason = (
                f"provider outcome unknown ({result.message or 'no answer'}), "
                "so this person was not sent again"
            )
            if addresses:
                execution.delivery_record = {"addresses": addresses}
            db.commit()
            continue
        execution.status = "sent" if result.success else "failed"
        if not result.success and addresses:
            # Replaced whole: a retry's record describes its own attempt.
            execution.delivery_record = {"addresses": addresses}
        execution.provider_message_id = (
            result.provider_message_id
        )
        if result.success:
            # The delivery record (ADR-183): with the frame, enough to say
            # exactly what this recipient got. The frame is the snapshot's,
            # so it is referenced; the picks are this recipient's, so they are
            # copied. The hash lets a reconstruction say whether it matches.
            execution.sent_at = datetime.now(timezone.utc)
            execution.delivery_record = {
                "snapshot_id": snapshot.id,
                "templates_fingerprint": snapshot.render_context["templates_fingerprint"],
                "picks": picks,
            }
            if unsubscribe:
                execution.delivery_record["unsubscribe"] = unsubscribe
            # The recipient's entries as they read (ADR-199, ADR-183 point 7):
            # a rebuild uses these and never this person's data as it is now.
            if artifact.personal:
                execution.delivery_record["personal"] = artifact.personal
            if addresses:
                execution.delivery_record["addresses"] = addresses
            execution.artifact_hash = artifact_hash(artifact)

        # Commit after each execution — if provider.send() raises mid-batch,
        # executions already sent must not lose their persisted status just
        # because a later one in the loop failed.
        db.commit()

    # Derive the parent status from its children rather than declaring success.
    # This line used to be an unconditional `status = "sent"`, so 100 failed
    # deliveries out of 100 still reported a sent campaign — only an exception
    # escaping the loop marked it failed, and a provider failure returns
    # SendResult(success=False) rather than raising.
    #
    # "excluded" is counted apart from "failed" on purpose: an excluded
    # recipient is the ADR-163 point 7 stack working, not a delivery problem.
    # Folding them together would recreate the same lie one level down.
    counts = {"sent": 0, "failed": 0, "excluded": 0, UNCERTAIN: 0}
    # Asked of the database in one go, not of the records in memory: another
    # run may have changed some since their turn.
    for status, number in (
        db.query(DeliveryExecutionDB.status, func.count())
        .filter(DeliveryExecutionDB.send_instance_id == send_instance_id)
        .group_by(DeliveryExecutionDB.status)
    ):
        if status in counts:
            counts[status] = number
    # An uncertain delivery is not a delivery (task-318): it counts with the
    # failures, so the send never reads "sent" over people who may not have
    # had it. Its own status keeps it findable in the executions list.
    counts["failed"] += counts.pop(UNCERTAIN)

    send_instance.sent_count = counts["sent"]
    send_instance.failed_count = counts["failed"]
    send_instance.excluded_count = counts["excluded"]

    if counts["sent"] and counts["failed"]:
        send_instance.status = "partial_failed"
    elif counts["sent"]:
        send_instance.status = "sent"
    elif counts["failed"]:
        send_instance.status = "failed"
    else:
        # Nothing sent and nothing failed: every recipient was excluded, or
        # there were none to begin with. The send did exactly what it should
        # and delivered to nobody — which is neither a success to report green
        # nor a failure to retry, so it gets its own value rather than being
        # rounded to whichever lies less.
        send_instance.status = "no_recipients"

    db.commit()

def reconstruct_delivery(db: Session, execution_id: int, *, brand_id: int) -> dict | None:
    """What one recipient got in one send, as of the send date (ADR-183).

    Rebuilt from the snapshot's frame and the execution's delivery record — the
    content is exact, because both hold copies of the values that were sent.
    The layout is today's templates; `templates_match` says whether they are
    the ones the message was laid out with, and `hash_matches` whether the
    rebuilt output is byte-for-byte what was sent. Neither is hidden when false.

    None when the execution is not in this brand (it answers as absent, ADR-172
    point 6). ValueError when it was never sent, or was sent before delivery
    records existed — there is nothing to rebuild from, and saying so beats
    rendering today's variant and calling it history.
    """
    from app.rendering.frame import artifact_hash, render_frame, templates_fingerprint
    from app.snapshots.db_models import SnapshotDB

    row = (
        db.query(DeliveryExecutionDB, SendInstanceDB)
        .join(SendInstanceDB, SendInstanceDB.id == DeliveryExecutionDB.send_instance_id)
        .filter(DeliveryExecutionDB.id == execution_id, SendInstanceDB.brand_id == brand_id)
        .first()
    )
    if row is None:
        return None
    execution, send_instance = row
    record = execution.delivery_record
    if execution.status != "sent" or not record:
        raise ValueError(
            f"Execution {execution_id} has no delivery record — it was not sent, "
            "or it was sent before delivery records existed (ADR-183)."
        )
    snapshot = db.get(SnapshotDB, record["snapshot_id"])
    if snapshot is None:
        raise ValueError(f"Snapshot {record['snapshot_id']} no longer exists.")
    frame = snapshot.render_context

    artifact, _ = render_frame(db, frame, recipient_id=execution.recipient_id,
                               picks=record.get("picks") or [],
                               unsubscribe=record.get("unsubscribe"),
                               # What their entries read when sent (ADR-199),
                               # never what the recipient reads like today.
                               personal=record.get("personal") or {})
    # The same fallback the send applied, so the two hashes are comparable.
    if artifact.body is not None and not artifact.envelope.get("subject"):
        artifact.envelope["subject"] = send_instance.name

    # One row per copy: a slot that showed three picks lists three, in rank
    # order (task-109). A pick recorded before ranks existed is rank 1.
    picks: dict[int, list[dict]] = {}
    for pick in record.get("picks") or []:
        picks.setdefault(pick["module_id"], []).append(pick)
    modules = []
    for entry in frame["modules"]:
        for rank, pick in enumerate(picks.get(entry["module_id"]) or [None], start=1):
            source = pick or entry
            modules.append({
                "module_id": entry["module_id"],
                "module_type": entry["module_type"],
                "kind": entry["kind"],
                "rank": (pick.get("rank") or rank) if pick else None,
                "content_record_id": source.get("content_record_id"),
                "content_version_id": source.get("content_version_id"),
                "override_id": entry.get("override_id"),
                "decision_resolution_id": (pick or {}).get("decision_resolution_id"),
            })
    return {
        "execution_id": execution.id,
        "send_instance_id": send_instance.id,
        "recipient_id": execution.recipient_id,
        "channel": execution.channel,
        "sent_at": execution.sent_at,
        "envelope": artifact.envelope,
        "body": artifact.body,
        "fields": artifact.fields,
        "modules": modules,
        "templates_match": templates_fingerprint(frame["channel"]) == record.get("templates_fingerprint"),
        "hash_matches": artifact_hash(artifact) == execution.artifact_hash,
    }


def sent_content_ids(db: Session, execution: DeliveryExecutionDB) -> set[int] | None:
    """The content records this recipient's message carried (ADR-183), or None
    when there is no delivery record to ask — a send from before records
    existed, or one that never went out.

    The frame's content-bound modules plus this recipient's slot picks: exactly
    what `render_frame` laid out for them, so a click naming anything else names
    content they were never sent.
    """
    from app.snapshots.db_models import SnapshotDB

    record = execution.delivery_record
    # Only a sent execution's record says what it carried: one nobody
    # received keeps just its addresses' outcomes (task-431).
    if execution.status != "sent" or not record:
        return None
    snapshot = db.get(SnapshotDB, record.get("snapshot_id"))
    if snapshot is None or not snapshot.render_context:
        return None
    placed, picked = carried_content(snapshot.render_context, record)
    return placed | picked


def carried_content(frame: dict, record: dict) -> tuple[set[int], set[int]]:
    """(placed, picked): the content records a delivery carried, as the
    frame's content-bound modules and as this recipient's slot picks. The one
    definition click attribution and a record's figures share (task-359)."""
    from app.rendering.frame import KIND_CONTENT

    placed = {
        m["content_record_id"] for m in (frame or {}).get("modules", [])
        if m.get("kind") == KIND_CONTENT and m.get("content_record_id") is not None
    }
    picked = {p["content_record_id"] for p in (record or {}).get("picks") or [] if p.get("content_record_id")}
    return placed, picked
