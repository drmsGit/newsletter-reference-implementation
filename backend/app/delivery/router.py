from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.audit import service as audit
from app.auth.dependencies import require_person, working_brand
from app.pagination import Page, PageParams, page_params
from app.database import get_db
from app.delivery.models import (
    FireResult,
    VariantTestRequest,
    RecipientsNow,
    TestSendRequest,
    TestSendResponse,
    ProcessDueResult,
    DeliveryExecution,
    DeliveryExecutionCreate,
    SendInstance,
    SendInstanceCreate,
    SendInstanceDetail,
    SendPlanRequest,
    DeliveryAsSent,
    ExecutionTrace,
    SendInstanceListed,
)
from app.delivery.service import (
    send_test_email,
    create_delivery_execution,
    create_send_instance,
    list_send_instances,
    list_send_instances_for_snapshot,
    release_send_instance,
    start_action,
    stop_send,
    send_instance_detail,
    CannotGoOut,
    accept_send,
    NotInBrand,
    prepare_send_from_audience,
    reconstruct_delivery,
    process_due_scheduled_sends
)


router = APIRouter(prefix="/delivery", tags=["delivery"])


@router.post(
    "/executions",
    response_model=DeliveryExecution,
    summary="Create a delivery execution",
    description=(
        "Low-level: create one per-recipient delivery execution against an existing "
        "send instance. Most sends materialize executions in bulk via the audience "
        "plan flow (UI `POST /ui/campaigns/{id}/snapshots/{sid}/send-instances`); "
        "use this only for ad-hoc/manual rows."
    ),
)
def create_execution(
    payload: DeliveryExecutionCreate,
    db: Session = Depends(get_db),
    brand_id: int = Depends(working_brand),
):
    try:
        return create_delivery_execution(
            db=db,
            send_instance_id=payload.send_instance_id,
            recipient_id=payload.recipient_id,
            status=payload.status,
            provider=payload.provider,
            provider_message_id=payload.provider_message_id,
            brand_id=brand_id,
        )
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=400,
            detail=f"send_instance_id={payload.send_instance_id} or recipient_id={payload.recipient_id} does not exist",
        )


@router.post(
    "/send-instances",
    response_model=SendInstance,
    summary="Create a send instance",
    description=(
        "Create a send instance bound to a snapshot. This creates the record only; "
        "it does not resolve an audience or send. See the delivery module page for "
        "the full plan → fire flow."
    ),
)
def create_send_instance_record(
    payload: SendInstanceCreate,
    db: Session = Depends(get_db),
    brand_id: int = Depends(working_brand),
):
    return create_send_instance(
        db=db,
        snapshot_id=payload.snapshot_id,
        name=payload.name,
        status=payload.status,
        provider=payload.provider,
        scheduled_at=payload.scheduled_at,
        brand_id=brand_id,
    )


@router.post(
    "/snapshots/{snapshot_id}/send-instances",
    response_model=SendInstance,
    status_code=201,
    summary="Plan a send: resolve an audience into a send and its executions",
    description=(
        "The JSON twin of the UI plan form. Resolves the audience group to its "
        "consenting recipients now and creates the send (`draft`, or `scheduled` "
        "when `scheduled_at` is given) with one execution per recipient. "
        "Nothing is sent; fire it with `POST /delivery/send-instances/{id}/send`. "
        "Refused with 409 when the audience resolves to nobody or to more than "
        "the send cap, or the provider cannot carry the variant's channel; 404 "
        "when the snapshot or audience is not in the working brand. "
        "**Not idempotent:** a retried request plans a second send."
    ),
)
def plan_send(
    snapshot_id: int,
    payload: SendPlanRequest,
    db: Session = Depends(get_db),
    brand_id: int = Depends(working_brand),
):
    try:
        return prepare_send_from_audience(
            db,
            snapshot_id=snapshot_id,
            name=payload.name,
            audience_group_id=payload.audience_group_id,
            provider=payload.provider,
            from_address=(payload.from_address or "").strip() or None,
            scheduled_at=payload.scheduled_at,
            skip_without_resolution=payload.skip_without_resolution,
            brand_id=brand_id,
        )
    except NotInBrand as error:
        # Another brand's row and a missing one answer alike (ADR-172 point 6).
        raise HTTPException(status_code=404, detail=str(error))
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error))


@router.get(
    "/send-instances",
    response_model=Page[SendInstanceListed],
    summary="List sends in the working brand, newest first",
)
def get_send_instances(
    params: PageParams = Depends(page_params),
    status: str | None = None,
    reached: bool = Query(False, description=(
        "Only sends that mailed somebody, however they ended: also partly failed and stopped ones.")),
    variant_id: int | None = Query(None, description="Only this variant's sends (the send screen's continue)."),
    db: Session = Depends(get_db),
    brand_id: int = Depends(working_brand),
):
    """The deliveries list (task-28): what has been sent, across campaigns.

    Answers *what did this send do* — send-level. Where campaigns stand,
    including ones that have sent nothing, is the separate monitoring screen
    (task-216); one screen answering both would answer neither well.
    """
    return list_send_instances(
        db, brand_id=brand_id, limit=params.limit, offset=params.offset, status=status, reached=reached,
        variant_id=variant_id)


@router.get(
    "/send-instances/{send_instance_id}",
    response_model=SendInstanceDetail,
    summary="One send, with what explains its sent/failed/excluded gap",
)
def get_send_instance_detail(
    send_instance_id: int,
    db: Session = Depends(get_db),
    brand_id: int = Depends(working_brand),
):
    detail = send_instance_detail(db, send_instance_id, brand_id=brand_id)
    if detail is None:
        # Another brand's send and a missing one answer the same.
        raise HTTPException(status_code=404, detail=f"SendInstance {send_instance_id} not found")
    return detail


@router.get(
    "/snapshots/{snapshot_id}/send-instances",
    response_model=list[SendInstance],
    summary="List sends for a snapshot",
)
def get_send_instances_for_snapshot(
    snapshot_id: int,
    db: Session = Depends(get_db),
    brand_id: int = Depends(working_brand),
):
    return list_send_instances_for_snapshot(
        db=db,
        snapshot_id=snapshot_id,
        brand_id=brand_id,
    )


@router.get(
    "/send-instances/{send_instance_id}/executions",
    response_model=Page[DeliveryExecution],
    summary="List executions for a send",
)
def get_executions_for_send_instance(
    send_instance_id: int,
    q: str | None = Query(None, description="Find recipients by identifier or address (part, any case)."),
    status: str | None = Query(None, description=(
        "Only executions with this status, e.g. `uncertain`: people the provider may or may not "
        "have reached, never sent again — to check and resend by hand (task-318).")),
    params: PageParams = Depends(page_params),
    db: Session = Depends(get_db),
    brand_id: int = Depends(working_brand),
):
    from app.delivery.service import page_delivery_executions_for_send_instance

    return page_delivery_executions_for_send_instance(
        db, send_instance_id, params, brand_id=brand_id, q=q, status=status)


@router.post(
    "/send-instances/{send_instance_id}/send",
    response_model=FireResult,
    status_code=202,
    summary="Start a send",
    description=(
        "Checks everything that can refuse the send, then queues it for the worker processes and "
        "answers at once (ADR-213). The outcome is on the send: read "
        "`GET /delivery/send-instances/{id}` until its `status` is `sent`, `partial_failed`, `failed`, "
        "`no_recipients` or `stopped`; `outcome_reason` says why a send went to nobody or ended early. "
        "A send already queued, sending, stopping or sent is refused with 409.\n\n"
        "**A stopped send is continued the same way:** the audience and consent are checked again, and "
        "whoever was mailed, or may have been (`uncertain`), is left out. Only a person continues one; "
        "an integration is refused with 409."
    ),
    responses={
        202: {
            "description": (
                "Accepted, and nobody has been mailed yet: `status` is `queued`. An integration's send "
                "that needs a person answers 202 too, with `status` `pending_approval` and its own fields."
            ),
            "content": {"application/json": {"example": {"status": "queued"}}},
        },
        409: {
            "description": "Already queued, sending or sent, or it cannot go out as it is.",
            "content": {
                "application/json": {
                    "example": {"detail": "SendInstance 12 is already sent — refusing to send again"}
                }
            },
        },
    },
)
def send_instance(
    request: Request,
    send_instance_id: int,
    db: Session = Depends(get_db),
    brand_id: int = Depends(working_brand),
):
    fired_by = _fired_by(request)
    try:
        accepted = accept_send(db, send_instance_id, brand_id=brand_id, **fired_by)
    except ValueError as error:
        if fired_by and isinstance(error, CannotGoOut):
            # A person sees the refusal; an integration's nobody may (task-127.10).
            from app.delivery.notices import note_refused

            db.rollback()
            note_refused(db, send_instance_id, str(error))
        raise HTTPException(status_code=409, detail=str(error))

    # Who started it (task-340, launch gate 11); how it ended is `send.finished`.
    # A refusal above started nothing and says nothing. An approved send is audited by the
    # approval instead, with the approver as actor.
    audit.record_from_request(
        request, db, start_action(db, send_instance_id), subject_type="send_instance", subject_id=send_instance_id,
        brand_id=brand_id, detail={"send_instance_id": send_instance_id, "via": "direct"},
    )
    return {"status": accepted}


@router.post(
    "/send-instances/{send_instance_id}/stop",
    response_model=FireResult,
    status_code=202,
    dependencies=[Depends(require_person)],
    summary="Stop a send that waits or runs",
    description=(
        "ADR-213 point 8. Workers finish the mails they are handing over, then nothing more goes out. "
        "`status` is `stopping` until then, and `stopped` once it has ended, or at once when no worker "
        "has it. Asking again while it is `stopping` does no harm. `outcome_reason` says how many were "
        "mailed; a send whose last mails were already going out ends as usual. People only, and only "
        "those who may start sends."
    ),
    responses={
        404: {"description": "No such send in this brand."},
        409: {"description": "It neither waits nor runs, so there is nothing to stop."},
    },
)
def stop_send_instance(
    request: Request,
    send_instance_id: int,
    db: Session = Depends(get_db),
    brand_id: int = Depends(working_brand),
):
    try:
        status = stop_send(db, send_instance_id, brand_id=brand_id)
    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error))
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error))
    audit.record_from_request(
        request, db, audit.SEND_STOPPED, subject_type="send_instance", subject_id=send_instance_id,
        brand_id=brand_id, detail={"send_instance_id": send_instance_id},
    )
    return {"status": status}


def _fired_by(request: Request) -> dict:
    """The integration behind this request and what it may send without a person
    (task-341), for a send to remember. Nothing for a person."""
    from app.auth.dependencies import _machine_credential, request_principal
    from app.auth.integrations import unattended_ceiling

    if not _machine_credential(request):
        return {}
    integration = request_principal(request)
    return {"integration_id": integration.id, "ceiling": unattended_ceiling(integration)}


@router.post(
    "/send-test",
    response_model=TestSendResponse,
    summary="Send one real test email",
    description=(
        "Renders the chosen variant through the email path and mails it to one "
        "address. A render failure does not block the send — a plain body goes "
        "instead and `render_note` says so, because the point of this is to "
        "find out whether mail leaves the building at all."
    ),
)
def send_test(
    payload: TestSendRequest,
    db: Session = Depends(get_db),
    brand_id: int = Depends(working_brand),
):
    """Priced as `sends.execute`, by its own entry in `policy.py`.

    The broad `/delivery` prefix would call this `sends.plan`. It reaches a
    real inbox through a real provider — that it goes to one typed address
    rather than to an audience makes it smaller, not different in kind.
    """
    sent = send_test_email(
        db,
        to=payload.to,
        subject=payload.subject,
        provider=payload.provider,
        brand_id=brand_id,
        variant_id=payload.variant_id,
        recipient_id=payload.recipient_id,
    )
    return {
        "success": sent.success,
        "to": sent.to,
        "provider": sent.provider,
        "provider_message_id": sent.provider_message_id,
        "message": sent.message,
        "render_note": sent.render_note,
    }


@router.get(
    "/send-instances/{send_instance_id}/recipients-now",
    response_model=RecipientsNow,
    summary="Who a send would go to if fired now",
    description=(
        "For the confirmation before firing (task-67): the recipients still to be mailed, "
        "counted as the send will count them — the audience re-resolved, not the number "
        "planned — with the cap, the provider and the sender."
    ),
)
def get_recipients_now(
    send_instance_id: int,
    db: Session = Depends(get_db),
    brand_id: int = Depends(working_brand),
):
    from app.delivery.providers.factory import PROVIDER_LABELS, get_provider
    from app.delivery.service import get_send_instance, recipients_now
    from app.settings.service import get_max_send_recipients

    send = get_send_instance(db, send_instance_id, brand_id=brand_id)
    if send is None:
        raise HTTPException(status_code=404, detail="Send instance not found")
    name = send.provider or "mock"
    return RecipientsNow(
        send_instance_id=send.id, status=send.status, recipients=recipients_now(db, send),
        cap=get_max_send_recipients(db), provider=name, provider_label=PROVIDER_LABELS.get(name, name),
        reaches_real_inboxes=get_provider(name, from_address=send.from_address).reaches_real_inboxes,
        from_address=send.from_address, scheduled_at=send.scheduled_at,
    )


@router.post(
    "/variants/{variant_id}/test",
    response_model=TestSendResponse,
    summary="Mail one test of a variant, as it would be frozen now",
    description=(
        "The variant's email as planning would freeze it now — built in memory, never stored — as "
        "`recipient_id` would get it, with its subject marked [Test], through the chosen provider, to "
        "one typed address. A test, not a delivery: no unsubscribe link, no tracking, nothing counted "
        "(task-67; ADR-183 addenda 2026-10-12 and 2026-10-13). 409 for a push variant, unpublished "
        "content or a brand profile that may not send."
    ),
)
def test_variant_route(
    variant_id: int,
    payload: VariantTestRequest,
    db: Session = Depends(get_db),
    brand_id: int = Depends(working_brand),
):
    from app.delivery.service import test_variant
    from app.rendering.service import UnpublishedContentError

    try:
        sent = test_variant(db, variant_id, to=payload.to, provider=payload.provider,
                            from_address=(payload.from_address or "").strip() or None,
                            recipient_id=payload.recipient_id, brand_id=brand_id)
    except (ValueError, UnpublishedContentError) as error:
        raise HTTPException(status_code=409, detail=str(error))
    if sent is None:
        raise HTTPException(status_code=404, detail="Variant not found")
    return {
        "success": sent.success, "to": sent.to, "provider": sent.provider,
        "provider_message_id": sent.provider_message_id, "message": sent.message, "render_note": None,
    }


@router.post(
    "/variants/{variant_id}/send-instances",
    response_model=SendInstance,
    status_code=201,
    summary="Freeze a variant and plan its send, in one action",
    description=(
        "Freezes the variant (its snapshot) and plans the send from it together, so a snapshot exists "
        "only for a send that was planned (ADR-183 addendum 2026-10-13). Refused like planning from a "
        "snapshot: 409 for an empty audience, one over the cap, a provider that cannot carry the "
        "channel, or unpublished content; 404 when the variant or audience is not in the working "
        "brand. A refused plan leaves no snapshot. **Not idempotent.**"
    ),
)
def freeze_and_plan_route(
    variant_id: int,
    payload: SendPlanRequest,
    db: Session = Depends(get_db),
    brand_id: int = Depends(working_brand),
):
    from app.delivery.service import freeze_and_plan
    from app.rendering.service import UnpublishedContentError

    try:
        return freeze_and_plan(
            db, variant_id, brand_id=brand_id, name=payload.name,
            audience_group_id=payload.audience_group_id, provider=payload.provider,
            from_address=(payload.from_address or "").strip() or None,
            scheduled_at=payload.scheduled_at, skip_without_resolution=payload.skip_without_resolution,
        )
    except NotInBrand as error:
        raise HTTPException(status_code=404, detail=str(error))
    except UnpublishedContentError as error:
        raise HTTPException(status_code=409, detail=str(error))
    except ValueError as error:
        # The snapshot service names a variant outside the brand this way.
        status = 404 if "does not exist" in str(error) else 409
        raise HTTPException(status_code=status, detail=str(error))


@router.post(
    "/send-instances/{send_instance_id}/release",
    response_model=SendInstanceDetail,
    dependencies=[Depends(require_person)],
    summary="Release a send stranded in 'sending'",
    description=(
        "ADR-192. A send whose process died stays `sending`, and the double-send guard refuses "
        "every retry. When the send is flagged `stranded` (no activity for 30 minutes), a person "
        "may release it: it becomes `failed`, and a retry then skips what was sent, marks the "
        "in-flight recipient `uncertain` and sends the rest (task-318). People only; refused (409) "
        "unless stranded at this moment. Mails nobody, so `sends.plan`, not `sends.execute`."
    ),
)
def release_send(
    send_instance_id: int,
    request: Request,
    db: Session = Depends(get_db),
    brand_id: int = Depends(working_brand),
):
    try:
        counts, failed_requests = release_send_instance(db, send_instance_id, brand_id=brand_id)
    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error))
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error))
    audit.record_from_request(
        request, db, audit.SEND_RELEASED, subject_type="send_instance", subject_id=send_instance_id,
        detail={"executions": counts, "held_requests_failed": failed_requests},
    )
    # Each held request failed with it, by the person who released (task-326).
    for pending_id in failed_requests:
        audit.record_from_request(
            request, db, audit.APPROVAL_FAILED, subject_type="pending_action", subject_id=pending_id,
            detail={"action_key": "send.fire_send_instance", "reason": "released with its stranded send"},
        )
    return send_instance_detail(db, send_instance_id, brand_id=brand_id)


@router.post("/process-due", response_model=ProcessDueResult)
def process_due(request: Request, db: Session = Depends(get_db), brand_id: int = Depends(working_brand)):
    """Start every scheduled send whose time has arrived: each is queued for
    the worker processes (ADR-213), and the answer does not wait for them.

    **The seam ADR-142 assumes exists**: whatever scheduler a company uses
    calls this on an interval.

    `sends.execute` rather than `sends.plan`, because people receive mail
    because of this request. That is the line ADR-166 point 2 drew when it
    split the two, and a scheduler is exactly the caller the split was for: it
    prepares nothing and fires everything that is due.

    **The working brand's sends only** (task-315): a scheduler for several
    brands calls this once per brand, declaring each (`X-Brand`), so every
    call is authorised where its mail goes.

    Idempotent by the send path rather than by this route —
    `accept_send` takes a row lock and refuses an instance already `queued`,
    `sending` or `sent`, so two schedulers overlapping cannot double-send.
    """
    # An integration's sweep has its unattended ceiling (task-341): each due
    # send above it is held for a person, on its own, and the rest fire.
    from app.approvals.actions.send_fire import hold_for_size

    fired_by = _fired_by(request)
    over: list[tuple[int, int]] = []
    triggered = process_due_scheduled_sends(db, brand_id=brand_id, held=over, **fired_by)
    held_ids = [hold_for_size(db, send_id, size, fired_by["ceiling"], fired_by["integration_id"], brand_id)
                for send_id, size in over]
    # One entry per send it fired, naming whoever drove the scheduler (task-340).
    for fired_id in triggered:
        audit.record_from_request(
            request, db, audit.SEND_FIRED, subject_type="send_instance", subject_id=fired_id,
            brand_id=brand_id, detail={"send_instance_id": fired_id, "via": "scheduled"},
        )
    return {
        "triggered": len(triggered),
        "send_instance_ids": [getattr(s, "id", s) for s in triggered],
        "held_send_instance_ids": [send_id for send_id in held_ids if send_id is not None],
    }


@router.get(
    "/executions/{execution_id}/as-sent",
    response_model=DeliveryAsSent,
    summary="What this recipient got, as of the send date",
    description=(
        "Rebuilt from the snapshot's frame and the execution's delivery record "
        "(ADR-183): every value is the one that was sent — content versions, "
        "static fields, overrides, this recipient's slot picks, the subject. "
        "The layout is today's templates: `templates_match` says whether they "
        "are the ones used, `hash_matches` whether the output is byte-identical. "
        "404 when the execution is not in the working brand; 409 when it was not "
        "sent, or was sent before delivery records existed."
    ),
)
def get_delivery_as_sent(
    execution_id: int,
    db: Session = Depends(get_db),
    brand_id: int = Depends(working_brand),
):
    try:
        result = reconstruct_delivery(db, execution_id, brand_id=brand_id)
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error))
    if result is None:
        raise HTTPException(status_code=404, detail=f"Execution {execution_id} not found")
    # The display copy only, after the comparison with what was sent: its
    # library images inside it, for a frame that may not fetch them
    # (app/assets/inline.py). The rebuild itself keeps their addresses.
    from app.assets.inline import inline_media

    result["body"] = inline_media(db, result.get("body"), brand_id)
    return result


@router.get(
    "/executions/{execution_id}/trace",
    response_model=ExecutionTrace,
    summary="One execution's engagement events and what each taught the profile",
    description=(
        "Each event newest first, with the signal contributions it produced "
        "(category, weight, type). An event that named no content produced none "
        "(ADR-182). 404 when the execution is not in the working brand."
    ),
)
def get_execution_trace(
    execution_id: int, db: Session = Depends(get_db), brand_id: int = Depends(working_brand),
):
    from app.delivery.db_models import DeliveryExecutionDB, SendInstanceDB
    from app.insight.service import event_trace

    found = (
        db.query(DeliveryExecutionDB.id)
        .join(SendInstanceDB, SendInstanceDB.id == DeliveryExecutionDB.send_instance_id)
        .filter(DeliveryExecutionDB.id == execution_id, SendInstanceDB.brand_id == brand_id)
        .first()
    )
    if found is None:
        raise HTTPException(status_code=404, detail=f"Execution {execution_id} not found")
    return {"execution_id": execution_id,
            "events": event_trace(db, [execution_id], brand_id=brand_id).get(execution_id, [])}
