from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import hashlib
import logging
import time
from copy import copy

from sqlalchemy import func, insert, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.delivery.db_models import DeliveryExecutionDB, SendInstanceDB, SendPortionDB
from app.delivery.models import DeliveryExecution, SendInstance, SendInstanceDetail, SendInstanceListed

from app.campaigns.db_models import VariantDB
from app.delivery.exclusion import (
    REASON_LEFT_AUDIENCE, REASON_NO_PICK, REASON_NOTHING_TO_SHOW, REASON_PERSONAL_MISSING, STAGE_AUDIENCE,
    STAGE_RENDER, run_exclusion_stack,
)
from app.delivery.providers.base import SendResult
from app.delivery.providers.factory import get_provider, providers_for_channel
from app import group_lookups
from app.modules.registry import begin_group
from app.recipients.db_models import AddressabilityDB, RecipientDB
from app.recipients.consent import (
    DEFAULT_CHANNEL,
    FAN_OUT_CHANNELS,
    MARKETING,
    ConsentDenied,
    address_key_for,
    address_value,
)
from app.snapshots.db_models import SnapshotDB

logger = logging.getLogger(__name__)

#: An execution whose provider call gave no answer: maybe sent, never resent
#: (task-318, decided by the user 2026-10-09).
UNCERTAIN = "uncertain"
NO_ANSWER = ("provider outcome unknown: the provider was called and gave no answer, "
             "so this person was not sent again")

#: A send that was accepted and waits for a worker (ADR-213).
QUEUED = "queued"

#: A person stopped it (ADR-213 point 8): first the workers finish the batch in
#: hand, then nothing more goes out until a person continues it.
STOPPING, STOPPED = "stopping", "stopped"

#: Statuses in which a send is under way, so starting it again is refused.
UNDER_WAY = (QUEUED, "sending", STOPPING, "sent")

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
        outcome_reason=record.outcome_reason,
    )


def _people(db: Session, ids) -> dict[int, dict[str, tuple[int, datetime]]]:
    """Per send and status: how many people, and the newest change to one of
    them. One grouped query for all of them."""
    people: dict[int, dict[str, tuple[int, datetime]]] = {}
    for send_id, status, count, newest in (
        db.query(DeliveryExecutionDB.send_instance_id, DeliveryExecutionDB.status, func.count(),
                 func.max(DeliveryExecutionDB.updated_at))
        .filter(DeliveryExecutionDB.send_instance_id.in_(ids))
        .group_by(DeliveryExecutionDB.send_instance_id, DeliveryExecutionDB.status)
    ):
        people.setdefault(send_id, {})[status] = (count, newest)
    return people


def _last_active(record, people: dict[int, dict[str, tuple[int, datetime]]]) -> datetime | None:
    """The newest change to a "sending" send or any of its people (ADR-192)."""
    if record.status != "sending":
        return None
    return max(at for at in (record.updated_at, *(newest for _, newest in people.get(record.id, {}).values()))
               if at is not None)


def _as_it_stands(model, record, people: dict[int, dict[str, tuple[int, datetime]]]):
    """`model` with what its people say: how far a send under way is, counted as
    `queue.finish` counts it at the end, and whether it seems abandoned (ADR-192)."""
    mine = people.get(record.id, {})

    def many(*statuses):
        return sum(mine[status][0] for status in statuses if status in mine)

    seen = {"execution_count": many(*mine)}
    if record.status in (QUEUED, "sending", STOPPING):
        seen |= {"sent_count": many("sent"), "failed_count": many("failed", UNCERTAIN),
                 "excluded_count": many("excluded"), "left_count": many("created", "sending")}
    last = _last_active(record, people)
    if last is not None:
        seen |= {"stranded": datetime.now(timezone.utc) - last > STRANDED_AFTER, "last_activity_at": last}
    return model.model_copy(update=seen)


def release_send_instance(db: Session, send_instance_id: int, *, brand_id: int) -> tuple[dict[str, int], list[int]]:
    """Release a send stranded in "sending" (ADR-192): it becomes "failed", so
    a retry may run and follows task-318 — sent stays sent, the in-flight
    recipient becomes uncertain, the never-attempted ones are sent.

    Refused unless the send is stranded at this moment, re-checked under the
    row lock: a send that came back to life must not be released mid-delivery,
    or two runs could deliver it at once. **And refused while a worker holds it**
    (ADR-213): a worker waiting on one slow answer is quiet and alive. Returns the executions by status, for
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
    last = _last_active(record, _people(db, [record.id]))
    if last is None or datetime.now(timezone.utc) - last <= STRANDED_AFTER:
        db.rollback()
        raise ValueError(
            f"SendInstance {send_instance_id} is not stranded: it is {record.status}"
            + (f", last active {last.isoformat()}" if last else "")
        )
    from app.delivery.queue import close_portions, held_by_a_worker

    if held_by_a_worker(db, record.id):
        db.rollback()
        raise ValueError(f"SendInstance {send_instance_id} is not stranded: a worker is still working on it")
    close_portions(db, record.id)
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


def stop_send(db: Session, send_instance_id: int, *, brand_id: int) -> str:
    """A person stops a send that waits or runs (ADR-213 point 8). `stopping`
    while workers finish what they are handing over; the last one ends it.
    `stopped` at once when no worker has it, so it needs none, and asking again
    ends a stop whose worker died. Continuing is `accept_send`."""
    from app.delivery.queue import end_stop, held_by_a_worker

    send = (
        db.query(SendInstanceDB)
        .filter(SendInstanceDB.id == send_instance_id, SendInstanceDB.brand_id == brand_id)
        .populate_existing().with_for_update().first()
    )
    if send is None:
        raise LookupError(f"SendInstance {send_instance_id} not found")
    if send.status not in (QUEUED, "sending", STOPPING):
        status = send.status
        db.rollback()
        raise ValueError(f"SendInstance {send_instance_id} is {status}: there is nothing to stop")
    send.status = STOPPING
    db.flush()
    if held_by_a_worker(db, send.id):
        db.commit()
        return STOPPING
    return end_stop(db, send.id)


def list_send_instances(
    db: Session, *, brand_id: int, limit: int = 50, offset: int = 0,
    status: str | None = None, variant_id: int | None = None, reached: bool = False,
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
    if reached:
        query = query.filter(db.query(DeliveryExecutionDB.id).filter(
            DeliveryExecutionDB.send_instance_id == SendInstanceDB.id, DeliveryExecutionDB.status == "sent").exists())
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
    people = _people(db, ids)
    events = dict(
        db.query(DeliveryExecutionDB.send_instance_id, func.count(EngagementEventDB.id))
        .join(EngagementEventDB, EngagementEventDB.delivery_execution_id == DeliveryExecutionDB.id)
        .filter(DeliveryExecutionDB.send_instance_id.in_(ids))
        .group_by(DeliveryExecutionDB.send_instance_id).all()
    )
    listed = []
    for record in records:
        cid, cname, vid, vname = sources.get(record.snapshot_id, (None, None, None, None))
        listed.append(_as_it_stands(SendInstanceListed(
            **to_send_instance(record).model_dump(),
            campaign_id=cid, campaign_name=cname, variant_id=vid, variant_name=vname,
            event_count=events.get(record.id, 0),
        ), record, people))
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
    from app.settings.service import get_send_speed

    # Counted by the database: a screen asks every three seconds while the send
    # runs, and it may have a million people.
    stage = func.trim(func.split_part(DeliveryExecutionDB.exclusion_reason, ":", 1))
    by_stage = dict(
        db.query(stage, func.count())
        .filter(DeliveryExecutionDB.send_instance_id == record.id, DeliveryExecutionDB.status == "excluded",
                func.coalesce(DeliveryExecutionDB.exclusion_reason, "") != "")
        .group_by(stage).all()
    )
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
    return _as_it_stands(SendInstanceDetail(
        **to_send_instance(record).model_dump(),
        execution_count=0,
        send_speed=get_send_speed(db),
        exclusions_by_stage=by_stage,
        audience_group_name=group_name,
        campaign_id=origin[0] if origin else None,
        variant_id=origin[1] if origin else None,
    ), record, _people(db, [record.id]))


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
    from app.audience.service import audience_slices
    from app.settings.service import get_max_send_recipients, starting_limit_note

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
    cap = get_max_send_recipients(db)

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
    # **The channel comes off the variant** (ADR-160 point 4), read at plan
    # time because the inbound feedback path depends on the execution row
    # carrying it (ADR-163 addendum point 1) — a bounce arriving weeks later
    # has only this row to say which channel it was about.
    #
    # In slices, so planning needs no more memory for a large audience
    # (ADR-213), and inside a savepoint, so a refusal leaves nothing behind.
    with db.begin_nested():
        db.add(send_instance)
        db.flush()  # assign send_instance.id before creating child executions
        total = 0
        for _, ids in audience_slices(db, audience_group_id, plan_channel, purpose=plan_purpose):
            total += len(ids)
            if total <= cap:
                _add_executions(db, send_instance, ids, plan_channel, plan_purpose)
        if not total:
            raise ValueError(
                "The selected audience resolves to 0 consenting recipients — nothing to send."
            )
        if total > cap:
            raise ValueError(
                f"The selected audience has {total} recipients, over the send cap of {cap}. "
                + (starting_limit_note(db) or "Raise the cap in Settings or narrow the audience.")
            )

    db.commit()
    db.refresh(send_instance)
    return send_instance


def _add_executions(db: Session, send_instance: SendInstanceDB, recipient_ids, channel: str, purpose: str) -> None:
    """One execution per person, channel and purpose said rather than defaulted:
    a late joiner on a push send was planned as an email until 2026-10-02 (task-42)."""
    if recipient_ids:
        db.execute(insert(DeliveryExecutionDB), [
            {"send_instance_id": send_instance.id, "recipient_id": recipient_id, "status": "created",
             "provider": send_instance.provider, "channel": channel, "purpose": purpose}
            for recipient_id in sorted(recipient_ids)
        ])


#: Why a person planned or attempted before is not in a send any more.
_LEFT_AUDIENCE = f"{STAGE_AUDIENCE}: {REASON_LEFT_AUDIENCE}"


def reconcile_executions_to_audience(db: Session, send_instance: SendInstanceDB) -> int | None:
    """Re-resolve this send's audience and adjust THIS send's executions.
    Returns how many people the audience has now, or None without an audience
    group.

    **Called for every send since ADR-176 point 4**, right before it goes out.
    It is the mechanism that makes an exclusion segment written after planning
    actually remove somebody. The gate at the start of each portion asks a
    different question, who may be contacted, and is the only one for a send
    without an audience group.

    Slice by slice (ADR-213), and scoped to one send: every query filters on
    `send_instance_id` and nothing here writes to the group, so two variants
    sharing a group cannot reach each other's executions.

    - Someone new in the audience gets an execution.
    - Someone who left it: an execution never attempted is deleted; one
      attempted before (`failed`, or excluded on an earlier run) is recorded as
      excluded, not deleted (task-328).
    - Someone recorded that way who is back is to be sent to again.
    - `sent`, `sending` and `uncertain` are history and stay as they are.
    """
    if not send_instance.audience_group_id:
        return None

    from app.audience.service import audience_slices

    # The channel and purpose the send was planned for, from its variant and its
    # snapshot (ADR-195) — not from the executions, which can all have been
    # dropped by now.
    channel = channel_of_send(db, send_instance)
    purpose = _purpose_of_snapshot(db, send_instance.snapshot_id)
    Execution = DeliveryExecutionDB
    total = 0
    for (after, last), members in audience_slices(db, send_instance.audience_group_id, channel, purpose=purpose):
        total += len(members)
        planned = db.query(Execution.id, Execution.recipient_id, Execution.status, Execution.exclusion_reason).filter(
            Execution.send_instance_id == send_instance.id, Execution.recipient_id > after)
        if last is not None:
            planned = planned.filter(Execution.recipient_id <= last)
        rows = planned.all()
        gone = [row for row in rows if row.recipient_id not in members]

        def these(wanted):
            return db.query(Execution).filter(Execution.id.in_([row.id for row in wanted]))

        these([r for r in gone if r.status == "created"]).delete(synchronize_session=False)
        these([r for r in gone if r.status in ("failed", "excluded")]).update(
            {"status": "excluded", "exclusion_reason": _LEFT_AUDIENCE}, synchronize_session=False)
        these([r for r in rows if r.recipient_id in members and r.status == "excluded"
               and r.exclusion_reason == _LEFT_AUDIENCE]).update(
            {"status": "created", "exclusion_reason": None}, synchronize_session=False)
        _add_executions(db, send_instance, members - {row.recipient_id for row in rows}, channel, purpose)
        db.commit()
    return total


def recipients_now(db: Session, send_instance: SendInstanceDB) -> int:
    """How many people this send would mail if it went out now (task-341):
    its audience resolved again, read-only, with its purpose (ADR-195), or
    the planned recipients of a send without an audience group. The number an
    integration's unattended ceiling is compared with."""
    if send_instance.audience_group_id:
        from app.audience.service import audience_size

        return audience_size(
            db, send_instance.audience_group_id, channel_of_send(db, send_instance),
            purpose=_purpose_of_snapshot(db, send_instance.snapshot_id),
        )
    return (db.query(DeliveryExecutionDB)
            .filter(DeliveryExecutionDB.send_instance_id == send_instance.id,
                    # The worker tries those who failed or were excluded again.
                    DeliveryExecutionDB.status.in_(("created", "failed", "excluded")))
            .count())


def process_due_scheduled_sends(
    db: Session, *, brand_id: int, ceiling: int | None = None, held: list | None = None,
    integration_id: int | None = None,
) -> list[int]:
    """Start every scheduled send of this brand whose time has arrived: each is
    queued for the workers (ADR-213). This is the operation a scheduler drives
    on an interval; the architecture just exposes the seam rather than baking
    in a specific scheduler. Returns the ids of the sends it queued.
    One that is refused stays scheduled, and people are told (task-127.10).

    **One brand per call** (task-315). It used to sweep every brand while its
    route checked `sends.execute` in the caller's working brand only, so a
    credential for brand A fired brand B's mail. The working brand is carried
    in like everywhere else (ADR-172); a deployment with several brands calls
    this once per brand, each call authorised where it lands.

    `ceiling` is an integration's unattended ceiling when one drives the sweep
    (task-341). Nobody is counted here, which took 13 seconds for a million
    people: the worker counts before the first mail and holds what is over it
    (`queue.Worker._hold`). A send that already waits for a person is left alone
    and its id appended to `held`. A person's sweep passes no ceiling."""
    from app.approvals.actions.send_fire import waiting_for_a_person
    from app.delivery.notices import note_refused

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
    ids = [send_instance.id for send_instance in due]
    waiting = waiting_for_a_person(db, ids) if ceiling is not None else set()
    triggered = []
    for send_id in ids:
        if send_id in waiting:
            if held is not None:
                held.append(send_id)
            continue
        try:
            accept_send(
                db, send_instance_id=send_id, brand_id=brand_id,
                integration_id=integration_id, ceiling=ceiling,
            )
            triggered.append(send_id)
        except Exception as error:
            db.rollback()
            logger.exception("scheduled send failed: send_instance_id=%s", send_id)
            # It stays scheduled and nobody is watching (task-127.10). An error
            # nobody foresaw is named by kind only: its text can hold anything.
            if isinstance(error, CannotGoOut) or not isinstance(error, ValueError):
                note_refused(db, send_id, str(error) if isinstance(error, CannotGoOut)
                             else f"It could not be started ({type(error).__name__}); the server log says more.")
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


class CannotGoOut(ValueError):
    """The send is not under way and cannot be started as it is."""


def accept_send(
    db: Session,
    send_instance_id: int,
    *,
    brand_id: int,
    integration_id: int | None = None,
    ceiling: int | None = None,
) -> str:
    """Start a send: check everything that can refuse it, then queue it for the
    workers (ADR-213). Returns the status it has now, `queued`. Who is mailed is
    worked out when a worker begins (`app/delivery/queue.py`).

    Every way of starting one comes through here: a person, an approval, a
    scheduler. `integration_id` and `ceiling` say that an integration fired it
    and how many people it may mail without a person, so the worker can ask
    again in case the audience grew."""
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
        # Read anew: a session that saw the row before the lock would keep the
        # status it read then.
        .populate_existing()
        .with_for_update()
        .first()
    )

    if send_instance is None:
        raise ValueError(
            f"SendInstance {send_instance_id} not found"
        )

    if send_instance.status in UNDER_WAY:
        raise ValueError(
            f"SendInstance {send_instance_id} is already {send_instance.status} — refusing to send again"
        )

    if send_instance.status == STOPPED and integration_id is not None:
        # It may have been stopped for a mistake, and a scheduler tries again by
        # itself.
        raise ValueError(f"SendInstance {send_instance_id} is stopped: a person stopped it, "
                         "and only a person continues it")

    try:
        sendable(db, send_instance)
    except ValueError as refusal:
        raise CannotGoOut(str(refusal)) from refusal

    # Everything above only reads, so a send it refuses keeps its status and can
    # be started again once the cause is fixed (task-14). This is the claim.
    # What an earlier run left is cleared with it: its portions, why it ended, and
    # alerts about it that were not mailed yet.
    from app.delivery import notices
    from app.delivery.queue import forget_portions

    forget_portions(db, send_instance.id)
    notices.close_older(db, send_instance.id)
    send_instance.queued_from = send_instance.status
    send_instance.status = QUEUED
    send_instance.queued_at = func.now()
    send_instance.last_served_at = None
    send_instance.outcome_reason = None
    send_instance.fired_by_integration_id = integration_id
    send_instance.fired_ceiling = ceiling
    db.commit()
    return QUEUED


def start_action(db: Session, send_instance_id: int) -> str:
    """What the audit calls the start just accepted: a stopped send is continued."""
    from app.audit import service as audit

    before = db.query(SendInstanceDB.queued_from).filter(SendInstanceDB.id == send_instance_id).scalar()
    return audit.SEND_CONTINUED if before == STOPPED else audit.SEND_FIRED


def send_send_instance(db: Session, send_instance_id: int, *, brand_id: int) -> str:
    """Start a send and work it off here, in this process, as a worker would
    (ADR-213). Returns its outcome — sent, partial_failed, failed or
    no_recipients. For the demo data and the tests; the app only accepts."""
    from app.delivery.queue import work_off

    accept_send(db, send_instance_id, brand_id=brand_id)
    try:
        work_off(send_instance_id)
    finally:
        db.expire_all()
    return db.query(SendInstanceDB.status).filter(SendInstanceDB.id == send_instance_id).scalar()


def sendable(db: Session, send_instance: SendInstanceDB):
    """What a send goes out with — `(snapshot, variant, subject, provider)` — or
    a ValueError saying why it cannot. Only reads. Asked when a send is accepted,
    so nothing unsendable is queued, and again by a worker before each portion."""
    # **ADR-174 point 3, and this is the enforcement rather than the courtesy.**
    # `send_fire.describe()` shows the same finding so the reviewer can fix it,
    # but a disabled button is not a control.
    #
    # Once, not per recipient: these modules do not depend on who receives the
    # mail. A slot that resolved, for one person, to content missing a field is
    # a skip rather than a block and is deliberately not here.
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

    return snapshot, variant, subject, provider


#: How many people a send works through before it looks everything up again that
#: is the same for all of them.
SEND_GROUP = 100


def _in_groups(db: Session, executions: list, shared: dict, mails):
    """The executions one by one, each read fresh, in groups (task-127.1).

    **At the start of a group everything is forgotten:** loaded records, slot
    rankings that do not depend on the person, and the look at the module
    files, and whatever `group_lookups` keeps; the mails built so far too, if
    those files changed. So a change made during a send counts from the next group on.

    **Each person's own execution is read again right before their turn.** It
    is what keeps a second run of the same send, after a release of one that
    was slow and not dead (ADR-192), from mailing them twice."""
    for position, execution in enumerate(executions):
        if position % SEND_GROUP == 0:
            db.expire_all()
            shared.clear()
            begin_group()
            mails.begin_group()
            group_lookups.begin_group(db)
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


class Stopping(Exception):
    """The worker was asked to stop; nobody is being handed over right now."""


def _deliver_claimed(db: Session, send_instance, snapshot, variant, subject, provider, executions: list,
                     mails=None, stopping=None) -> None:
    """Mail these people, one portion of a send (ADR-213). The caller holds the
    portion and deals with an error; everyone finished before it stays finished.

    `mails` are the emails built so far, kept by a worker from one portion of a
    send to the next. `stopping` is asked before each person.
    """
    send_instance_id = send_instance.id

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
    from app.rendering.frame import render_frame, slot_ids, hand_bound_ids, what_rendered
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

    # THE SEND-TIME GATE (ADR-163 point 7), for this portion, right before it is
    # worked through and for every send without exception. It is the P0 fix: a
    # person who opted out since the send was planned, or since it began, is
    # not mailed. Re-resolving the audience is not a substitute: that decides
    # who is targeted, this who may be contacted, and a send without an
    # audience group has only this.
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

    # The send instance records the sending brand and is the arbiter of
    # record, so the gate asks about the brand this mail actually goes out
    # as — not the brand whoever pressed the button happens to be viewing.
    brand_id = send_instance.brand_id

    def ask_gate(people: set[int]):
        return run_exclusion_stack(
            db, people, brand_id, channel=send_channel, purpose=send_purpose,
            # Only addresses this provider can carry count as reachable (ADR-205
            # point 3): an APNs token is not a Web Push subscription.
            platforms=provider.push_platforms or None,
        )

    check = _Check(at=time.monotonic(), key=address_key_for(send_channel), ask_gate=ask_gate)
    gate = ask_gate({execution.recipient_id for execution in executions})
    # As they were checked. A row can change before its person's turn, so it is
    # compared with this right before the mail goes (task-460).
    checked = {person: [(row.id, address_value(row, check.key)) for row in rows] for person, rows in gate.targets.items()}
    _claim_addresses(db, send_instance_id, executions, gate, send_channel)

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
    if mails is None:
        mails = SharedMails(send_channel)
    # Finished mails wait here until a batch is full (task-127.3). On a fan-out
    # channel a person has several addresses, so people go one at a time.
    from app.delivery import handover

    fan_out = send_channel in FAN_OUT_CHANNELS
    size = 1 if fan_out else handover.batch_size(provider)
    prepared: list[_Prepared] = []
    set_aside = 0
    for execution in _in_groups(db, executions, shared_rankings, mails):
        if stopping is not None and stopping():
            raise Stopping

        # Only people still to be mailed are worked through. Already sent, by an
        # earlier run or another worker: never again and never rewritten, its
        # record is the as-sent evidence (ADR-183), whatever the person decided
        # since. `uncertain` likewise, on this retry and any later one (task-318).
        if execution.status not in ("created", "sending"):
            continue

        # Left `sending` by an earlier run: the provider was called and gave no
        # answer — it may have sent (task-318, AC #3). Decided by the user: never
        # risk a duplicate. Recorded as `uncertain` and skipped; a large group
        # of these is checked and resent by hand (filter the executions by
        # status, paste the people into an audience group, plan a new send).
        if execution.status == "sending":
            execution.status = UNCERTAIN
            execution.exclusion_reason = NO_ANSWER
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
        # Held for this person's turn: the session forgets a record nobody
        # holds, and the slots and the mail's entries would each read it again.
        _person = db.get(RecipientDB, execution.recipient_id) if decision_slots else None  # noqa: F841
        for slot in decision_slots:
            try:
                if execute_decision_slot(db, slot.id, recipient_id=execution.recipient_id,
                                         exclude=frozenset(shown), shared=shared_rankings) is None:
                    empty_slots.add(slot.id)
                else:
                    resolved[slot.id] = latest_pick_set(
                        db, slot.id, execution.recipient_id, everyone=shared_rankings.get(slot.id))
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

        # The addresses stage 1 of the gate found. One on a pick-one channel,
        # every live one on a fan-out channel (ADR-205 point 4).
        prepared.append(_Prepared(
            execution=execution, execution_id=execution.id,
            send_instance_id=execution.send_instance_id, recipient_id=execution.recipient_id,
            unsubscribe_token=execution.unsubscribe_token,
            addresses=checked[execution.recipient_id],
            artifact=artifact, picks=picks, unsubscribe=unsubscribe,
            # Stable across retries and practically unique across deployments
            # sharing one provider account (task-327).
            key=f"delivery-execution-{execution.id}-{execution.created_at:%Y%m%dT%H%M%S%f}",
        ))
        if len(prepared) >= size:
            set_aside += _hand_over_batch(db, provider, prepared, snapshot, fan_out, stopping, check)
            prepared = []
    if prepared:
        set_aside += _hand_over_batch(db, provider, prepared, snapshot, fan_out, stopping, check)
    if set_aside:
        # Checked and reserved anew, as things are now.
        logger.info("send %s: %d person(s) left out of their call, checked again", send_instance_id, set_aside)
        raise TurnOver


@dataclass(frozen=True)
class _Check:
    """The check a portion began with, and how to ask again."""
    at: float               # when, by this process's own clock
    key: str                # what the channel's address is called in its row
    ask_gate: Callable      # the gate, for some of the people


@dataclass
class _Prepared:
    """One person's finished mail, waiting for its batch to be full. What the
    session knows about the execution can be forgotten meanwhile, so what is
    needed later is kept here."""
    execution: DeliveryExecutionDB
    execution_id: int
    send_instance_id: int
    recipient_id: int
    unsubscribe_token: str | None
    addresses: list[tuple[int, str]]    # row id, and what it held when it was checked
    artifact: object
    picks: list
    unsubscribe: dict | None
    key: str


class SendStopped(Exception):
    """A person stopped the send: this worker does no more of it."""


class TurnOver(Exception):
    """What is left of the portion is taken anew, with a new check: this worker
    had it for long enough, or somebody was left out of their call."""


def _stop_asked(db: Session, send_instance_id: int) -> bool:
    return db.query(SendInstanceDB.status).filter(SendInstanceDB.id == send_instance_id).scalar() == STOPPING


def _hand_over_batch(db: Session, provider, prepared: list[_Prepared], snapshot, fan_out: bool, stopping,
                     check: _Check) -> int:
    """Hand these people over: in one call, or in several when the company's
    highest speed is a low one (task-127.6). After a minute at a set speed the
    portion is given back, so that other sends get their turn.
    Returns how many were left out for a new check."""
    from app.delivery import pace
    from app.settings.service import get_send_speed

    send_id = prepared[0].send_instance_id

    def given_up() -> bool:
        asked = (stopping is not None and stopping()) or _stop_asked(db, send_id)
        db.commit()
        return asked

    set_aside = 0
    while prepared:
        speed = get_send_speed(db)
        size = min(len(prepared), pace.step(speed)) if speed else len(prepared)
        # Before anybody is marked as being handed over, so that nobody becomes
        # uncertain by waiting.
        ended = pace.wait_for_turn(db, sum(len(p.addresses) for p in prepared[:size]), speed, given_up)
        if ended == pace.GIVEN_UP:
            raise Stopping if stopping is not None and stopping() else SendStopped
        if ended == pace.OTHER_SPEED:
            continue
        now, prepared = prepared[:size], prepared[size:]
        set_aside += _hand_over_now(db, provider, now, snapshot, fan_out, stopping, check)
        # After a call, never before the first: every turn mails somebody.
        if speed and time.monotonic() - check.at > pace.LONGEST_TURN:
            raise TurnOver
    return set_aside


def _addresses_now(db: Session, prepared: list[_Prepared], key: str) -> dict[int, list[AddressabilityDB]]:
    """Each person's address rows as they are now, by execution; without the
    people for whom one is gone, turned off or another one than was checked. A
    renewed key for the same browser is no other address."""
    ids = [address_id for p in prepared for address_id, _ in p.addresses]
    rows = {row.id: row for row in db.query(AddressabilityDB).populate_existing().filter(AddressabilityDB.id.in_(ids))}
    return {
        p.execution_id: [rows[address_id] for address_id, _ in p.addresses] for p in prepared
        if all((row := rows.get(address_id)) is not None and row.status == "active" and address_value(row, key) == checked
               for address_id, checked in p.addresses)
    }


def _no_longer(db: Session, prepared: list[_Prepared], check: _Check) -> set[int]:
    """The executions of those who may no longer be mailed as they were checked."""
    unchanged = _addresses_now(db, prepared, check.key)
    eligible = check.ask_gate({p.recipient_id for p in prepared}).eligible
    return {p.execution_id for p in prepared if p.execution_id not in unchanged or p.recipient_id not in eligible}


def _hand_over_now(db: Session, provider, prepared: list[_Prepared], snapshot, fan_out: bool, stopping,
                   check: _Check) -> int:
    """One call to the provider for these people, and what came of it for each.
    Returns how many were left out: their address changed, or a wait made the
    check old and they may no longer be mailed."""
    from app.delivery import handover, pace
    from app.delivery.providers.base import BatchMail

    send_id = prepared[0].send_instance_id
    if _stop_asked(db, send_id):
        db.commit()
        raise SendStopped

    def halted() -> bool:
        # Asked while waiting; nothing is held open meanwhile.
        asked = _stop_asked(db, send_id)
        db.commit()
        return asked

    asked_at, left_out = check.at, set()

    def still(position: int) -> bool:
        # A check counts for a minute (task-461). Waiting for a turn, or because
        # the provider says "too fast", can take longer.
        nonlocal asked_at
        if time.monotonic() - asked_at > pace.LONGEST_TURN:
            asked_at = time.monotonic()
            left_out.update(_no_longer(db, prepared, check))
            db.commit()
        return prepared[position].execution_id not in left_out

    # Marked and committed before the call (task-318): if the call raises or
    # the process dies, a later run knows these people may have been sent to.
    # Only this batch, so nobody else can become uncertain. Asked once more who
    # is still to be mailed: another run may have reached somebody meanwhile
    # (ADR-192).
    open_ids = {row.id for row in db.query(DeliveryExecutionDB.id).filter(
        DeliveryExecutionDB.id.in_([p.execution_id for p in prepared]), DeliveryExecutionDB.status == "created",
    ).with_for_update()}
    prepared = [p for p in prepared if p.execution_id in open_ids]
    # The last look before they go: a changed address was neither checked nor
    # reserved, and may be somebody else's by now (task-460).
    rows = _addresses_now(db, prepared, check.key)
    set_aside = len(prepared)
    prepared = [p for p in prepared if p.execution_id in rows]
    if prepared and time.monotonic() - asked_at > pace.LONGEST_TURN:
        asked_at = time.monotonic()
        eligible = check.ask_gate({p.recipient_id for p in prepared}).eligible
        prepared = [p for p in prepared if p.recipient_id in eligible]
    set_aside -= len(prepared)
    for p in prepared:
        p.execution.status = "sending"
        # Saved before the mail carrying the link can leave. Written again: the
        # session may have forgotten it at the start of a group.
        p.execution.unsubscribe_token = p.unsubscribe_token
    db.commit()
    if not prepared:
        return set_aside

    saved: set[int] = set()

    def alone(position: int, result: SendResult | None = None) -> None:
        # The provider refused the batch, so certainly nobody of it was mailed
        # (task-462). From here on only the one being mailed is marked, and
        # what came of it is saved before the next one goes.
        p = prepared[position]
        if result is None:
            for other in prepared:
                if other.execution_id not in saved:
                    other.execution.status = "created"
            p.execution.status = "sending"
        else:
            _record_outcome(p, rows[p.execution_id], [result], snapshot, fan_out)
            saved.add(p.execution_id)
        db.commit()

    if fan_out:
        # Each address is its own delivery, so each gets its own key (ADR-205
        # point 4), and one person's are not split by a stop.
        [p] = prepared
        mails = []
        for row in rows[p.execution_id]:
            artifact = copy(p.artifact)
            artifact.idempotency_key = f"{p.key}-address-{row.id}"
            mails.append(BatchMail(address=row.value, artifact=artifact))
        # Somebody left out half way keeps what the devices before said.
        results = handover.one_by_one(provider, mails, None, lambda _: still(0))
        answers = [[result for result in results if result is not None] or [None]]
    else:
        mails = []
        for p in prepared:
            p.artifact.idempotency_key = p.key
            mails.append(BatchMail(address=rows[p.execution_id][0].value, artifact=p.artifact))
        answers = [[result] for result in handover.hand_over(provider, mails, stopping, halted, still, alone)]

    for p, results in zip(prepared, answers):
        if results[0] is None:
            p.execution.status = "created"      # not handed over: the next worker does it
            set_aside += p.execution_id in left_out
        elif p.execution_id not in saved:
            _record_outcome(p, rows[p.execution_id], results, snapshot, fan_out)
    # One commit for the batch: its outcomes are known together. Of a refused
    # one they are saved already.
    db.commit()
    if any(results[0] is None and p.execution_id not in left_out for p, results in zip(prepared, answers)):
        raise Stopping if stopping is not None and stopping() else SendStopped
    return set_aside


def _record_outcome(p: _Prepared, rows: list[AddressabilityDB], results: list[SendResult], snapshot, fan_out: bool) -> None:
    from app.rendering.frame import artifact_hash

    execution = p.execution
    for target, (address_id, _), sent in zip(rows, p.addresses, results):
        logger.info(
            "send result: execution_id=%s recipient_id=%s address_id=%s success=%s provider_message_id=%s message=%s",
            p.execution_id, p.recipient_id, address_id, sent.success, sent.provider_message_id, sent.message,
        )
        if sent.address_gone:
            # The vendor says this address no longer exists (ADR-205
            # point 5): marked, not deleted, and not a suppression of the
            # person — their other addresses stay live.
            target.status = "expired"
    result = _combined_result(results)
    # Which of the person's addresses took it (ADR-205 point 4), whatever
    # the execution's outcome: a sent execution carries it in its full
    # record below; one nobody received keeps only this list (task-431),
    # so it never reads as a record of what the person got (ADR-183).
    addresses = [
        {
            "address_id": address_id,
            "outcome": (
                "sent" if sent.success else "gone" if sent.address_gone
                else UNCERTAIN if sent.uncertain else "failed"
            ),
            "provider_message_id": sent.provider_message_id,
            "message": sent.message,
        }
        for (address_id, _), sent in zip(p.addresses, results)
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
        return
    execution.status = "sent" if result.success else "failed"
    if not result.success and addresses:
        # Replaced whole: a retry's record describes its own attempt.
        execution.delivery_record = {"addresses": addresses}
    execution.provider_message_id = result.provider_message_id
    if result.success:
        # The delivery record (ADR-183): with the frame, enough to say
        # exactly what this recipient got. The frame is the snapshot's,
        # so it is referenced; the picks are this recipient's, so they are
        # copied. The hash lets a reconstruction say whether it matches.
        execution.sent_at = datetime.now(timezone.utc)
        execution.delivery_record = {
            "snapshot_id": snapshot.id,
            "templates_fingerprint": snapshot.render_context["templates_fingerprint"],
            "picks": p.picks,
        }
        if p.unsubscribe:
            execution.delivery_record["unsubscribe"] = p.unsubscribe
        # The recipient's entries as they read (ADR-199, ADR-183 point 7):
        # a rebuild uses these and never this person's data as it is now.
        if p.artifact.personal:
            execution.delivery_record["personal"] = p.artifact.personal
        if addresses:
            execution.delivery_record["addresses"] = addresses
        execution.artifact_hash = artifact_hash(p.artifact)


def _claim_addresses(db: Session, send_instance_id: int, executions: list, gate, channel: str) -> None:
    """One address, one mail, also across portions (ADR-213).

    The stack above finds two people sharing an inbox when it sees both at once,
    and in a send with portions it does not. So each address is claimed in the
    send when its portion begins, by whoever's portion that is; the unique index
    decides between two workers. The other person is excluded with the same
    reason as inside one portion. Before consent counts, as in the stack: an
    address stays covered by a person who then turns out to be excluded."""
    first: dict[str, DeliveryExecutionDB] = {}
    for execution in sorted((e for e in executions if e.status == "created"), key=lambda e: e.recipient_id):
        address = gate.addresses.get(execution.recipient_id)
        if address is not None:
            first.setdefault(hashlib.sha256(address.encode()).hexdigest(), execution)
    if not first:
        return
    mine = [e.id for e in first.values()]
    Execution = DeliveryExecutionDB
    while True:
        taken = dict(
            db.query(Execution.address_key, Execution.recipient_id)
            .filter(Execution.send_instance_id == send_instance_id, Execution.address_key.in_(list(first)),
                    Execution.id.notin_(mine)).all()
        )
        try:
            db.query(Execution).filter(Execution.id.in_(mine)).update(
                {"address_key": None}, synchronize_session=False)
            db.execute(update(Execution), [
                {"id": e.id, "address_key": address} for address, e in first.items() if address not in taken])
            db.commit()
            break
        except IntegrityError:
            # Another worker claimed one of them in this moment: ask again.
            db.rollback()
    gate.shared_with({first[address].recipient_id: other for address, other in taken.items()}, channel)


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
