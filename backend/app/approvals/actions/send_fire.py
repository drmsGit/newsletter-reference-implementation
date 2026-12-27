"""Fire a planned send that a machine asked for — ADR-166 point 5.

The first real approvable action, and the one the whole mechanism was built
for: `ApprovalRequired` has been refusing machine sends since the machine plane
shipped, because there was nowhere to hold them.

**Shipped ahead of its caller, deliberately.** Nothing raises a request for this
yet — the guard rewiring that turns `ApprovalRequired` from a refusal into a
queue is a separate change, and it touches the order in which permissions are
checked, which is not something to fold into the same commit as a new file.
Until then this module is inert: it can be listed, described and executed, and
only a seeded row or a test reaches it.
"""

import logging

from sqlalchemy.orm import Session

from app.audit import service as audit
from app.approvals.actions.base import (
    ActionDescription, ActionResult, ApprovableAction,
)
from app.delivery.db_models import DeliveryExecutionDB, SendInstanceDB

logger = logging.getLogger(__name__)

META = ApprovableAction(
    key="send.fire_send_instance",
    label="Send a prepared campaign",
    # The same permission a person needs to fire a send themselves. Requesting
    # and approving happen to coincide here — a human who may send may approve
    # a machine's send — and they will not for every action, which is why the
    # contract asks each one rather than deriving it.
    approve_permission="sends.execute",
    request_permission="sends.execute",
    # ADR-142 §4: "A held 'send the morning campaign' is worthless three days
    # later." Twenty-four hours is long enough to cover an overnight request and
    # a morning review, and short enough that a forgotten one dies before it
    # becomes a surprise.
    default_ttl_seconds=24 * 60 * 60,
    # Separation of duties. Cannot arise today — a person firing a send is
    # the approval (ADR-174 point 4), so only a machine holds one — but if a
    # person ever requests a send, they must not be the one to release it.
    requester_may_decide=False,
    subject_type="send_instance",
    description=(
        "An orchestrator asked to fire a send it is not permitted to fire "
        "unattended. Approving sends it now."
    ),
)


def subject_in_brand(db: Session, send_instance_id: int, *, brand_id: int) -> bool:
    """Does the send named in the path belong to the brand asking? (task-9)

    Asked by the guard's handler BEFORE a held request is created. A caller in
    brand A naming brand B's send id used to get a held request anyway — its
    content already resolved as "no longer present", but its subject id still
    occupied brand B's slot in the one-open-request index, which has no brand
    in its key, so brand B's own request to fire its own send was answered with
    brand A's row. ADR-142 addendum of 2026-09-29 (second).
    """
    return db.query(SendInstanceDB.id).filter(
        SendInstanceDB.id == send_instance_id,
        SendInstanceDB.brand_id == brand_id,
    ).first() is not None


def summarise(db: Session, send_instance_id: int, *, brand_id: int) -> str:
    """The one line frozen onto the request at the moment it is made.

    Deliberately plain text and no identifiers a person cannot read: this is
    what an expired request will still show a year from now, long after the
    send instance it names may have been deleted.
    """
    send_instance = db.query(SendInstanceDB).filter(
        SendInstanceDB.id == send_instance_id,
        SendInstanceDB.brand_id == brand_id,
    ).first()
    if send_instance is None:
        return f"Send #{send_instance_id} (no longer present)"
    return f"Send “{send_instance.name}” (#{send_instance.id})"


def describe(db: Session, payload: dict, *, brand_id: int) -> ActionDescription:
    """What the approver sees, computed **now**.

    The recipient count is read live rather than carried in the payload,
    because the number at request time is not the number that will be mailed —
    and the gap between the frozen summary and this panel is often the reason
    to say no.
    """
    send_instance_id = payload.get("send_instance_id")
    # **Scoped to the brand the request was raised in** (ADR-172 point 6).
    # A held request can name a send in another brand — the approval gate fires
    # in the guard, before any service resolves the addressed row — and without
    # this the review panel would show an approver that other brand's send
    # name, provider, from-address and live recipient count. It answers exactly
    # as a deleted send does instead, which is also the truthful answer: there
    # is nothing here this approver can act on.
    send_instance = db.query(SendInstanceDB).filter(
        SendInstanceDB.id == send_instance_id,
        SendInstanceDB.brand_id == brand_id,
    ).first()

    if send_instance is None:
        return ActionDescription(
            summary=f"Send #{send_instance_id} no longer exists.",
            blocked_reason=(
                "The send this request refers to has been deleted, so there is "
                "nothing left to approve."
            ),
        )

    planned = db.query(DeliveryExecutionDB).filter(
        DeliveryExecutionDB.send_instance_id == send_instance.id
    ).count()

    rows = [
        ("Send", f"{send_instance.name} (#{send_instance.id})"),
        ("Status", send_instance.status),
        ("Provider", send_instance.provider or "mock"),
        ("From", send_instance.from_address or "— not set —"),
        ("Audience", f"{planned} planned recipient(s)"),
        # The "Audience resolution" row was dropped on 2026-09-29 (ADR-176
        # point 4). It would read "rerun" on every new send, and the fact it
        # carried — that the number re-resolves — is now in the warnings,
        # unconditionally. A constant row is decoration on a screen whose job
        # is to be read.
    ]

    warnings = []
    blocked_reason = None

    # ADR-174 point 3. Advisory here — `send_send_instance` refuses on its own,
    # because a disabled button is a courtesy and not a control — but the
    # reviewer is the person who can fix it, so they are the person to tell.
    from app.rendering.frame import is_frame, missing_required_in_frame
    from app.snapshots.db_models import SnapshotDB

    snapshot = db.query(SnapshotDB).filter(
        SnapshotDB.id == send_instance.snapshot_id
    ).first()
    if snapshot is not None:
        # The frame is what would be sent (ADR-183), so it is what is checked
        # — the same answer `send_send_instance` will give.
        if not is_frame(snapshot.render_context):
            blocked_reason = (
                "This send's snapshot was made before snapshots froze their "
                "content and cannot be sent. Take a new snapshot."
            )
        gaps = missing_required_in_frame(snapshot.render_context) if is_frame(snapshot.render_context) else []
        if gaps:
            named = ", ".join(f"{kind}.{field}" for _, kind, field in gaps[:4])
            more = f" and {len(gaps) - 4} more" if len(gaps) > 4 else ""
            blocked_reason = (
                f"Required content is missing: {named}{more}. Sending would put "
                "an empty field in front of a recipient, so this is refused "
                "rather than warned about."
            )
        # The legal-details check `send_send_instance` makes, in its words (ADR-194).
        from app.rendering.frame import profile_refusal

        if is_frame(snapshot.render_context) and (refusal := profile_refusal(snapshot.render_context)):
            blocked_reason = refusal
        # The send then uses its own, internal name as the subject (task-440).
        if snapshot.render_context.get("channel") == "email" and not str(
                (snapshot.render_context.get("envelope") or {}).get("subject") or "").strip():
            warnings.append(
                f"This email has no subject. It would go out as \u201c{send_instance.name}\u201d, the name of the send.")

    from app.delivery.service import STOPPED, UNDER_WAY

    if send_instance.status in UNDER_WAY:
        # Not a warning: `send_send_instance` refuses this outright, so
        # approving can only produce a failed request. Saying so and disabling
        # the button is more honest than letting somebody find out by clicking.
        blocked_reason = (
            f"This send is already {send_instance.status}, so it cannot be sent "
            "again. Rejecting it is the only outcome left."
        )
    if send_instance.status == STOPPED:
        warnings.append(
            "This send was stopped by a person. Approving continues it: whoever was mailed already is left out."
        )
    # Unconditional since ADR-176 point 4: every send re-resolves, so the count
    # a reviewer approves is always an "as of now" figure. That record's own
    # Negative says presenting a count the system cannot honour is how a review
    # screen becomes a thing managers stop reading — so it is said every time
    # rather than only when a mode said so.
    warnings.append(
        "The audience is re-resolved at send time, so the number above is "
        "what matches now — not necessarily what will be mailed."
    )
    if planned == 0:
        warnings.append(
            "No recipients are planned for this send. Re-resolution may still "
            "find some, so this is a warning rather than a refusal."
        )
    if (send_instance.provider or "mock") != "mock":
        warnings.append(
            f"This will send for real through {send_instance.provider}."
        )
    # Held for its size, not its kind (task-341; ADR-166 addendum 2026-10-11).
    size = payload.get("held_for_size")
    if size:
        warnings.append(
            f"Held for its size: it would mail {size['recipients']} recipients, above this "
            f"integration's unattended limit of {size['ceiling']}. Below that it would have gone "
            "out without a person."
        )
    # ADR-195: the approver is the person who can still say no to a send that
    # skips the opt-in check, so it is said here, naming the profile.
    from app.recipients.consent import TRANSACTIONAL
    from app.rendering.frame import send_purpose

    if snapshot is not None and send_purpose(snapshot.render_context) == TRANSACTIONAL:
        profile_name = (snapshot.render_context.get("brand_profile") or {}).get("name")
        warnings.append(
            f"Sent without the opt-in check: its brand profile \u201c{profile_name}\u201d is "
            "transactional, so everyone in the audience is mailed whether or not they agreed to "
            "marketing. Provider-suppressed and unaddressable people are still left out."
        )

    return ActionDescription(
        summary=f"Send “{send_instance.name}” to {planned} recipient(s).",
        rows=rows,
        warnings=warnings,
        blocked_reason=blocked_reason,
        link=f"/ui/deliveries/send-instances/{send_instance.id}",
    )


def said(status: str, send_instance: SendInstanceDB | None) -> str:
    """A send's outcome in words, the status first: "Partly failed: 940
    delivered, 60 failed, 0 excluded." One wording for what the approval
    reported when it ran and what the history shows now (task-338). A send still
    waiting for a worker has no numbers yet (ADR-213)."""
    # The client's words (`components/sendStatus.ts`).
    head = {"partial_failed": "Partly failed", "no_recipients": "Nobody to mail"}.get(
        status, status.replace("_", " ").capitalize())
    if send_instance is None:
        return head + "."
    if status == "queued":
        return "Accepted: the send is waiting for its turn."
    if status == "sending":
        return "Sending: it is going out now."
    if status == "stopping":
        return "Stopping: the mails in hand still go out."
    return (f"{head}: {send_instance.sent_count} delivered, {send_instance.failed_count} failed, "
            f"{send_instance.excluded_count} excluded.")


def outcome(db: Session, send_instance_id: int, *, brand_id: int) -> str | None:
    """What the approved send stands at **now** (task-338, decided 2026-10-10):
    read live, so a retry or a release after the approval shows. None for a send
    that is gone or not in this brand."""
    if not subject_in_brand(db, send_instance_id, brand_id=brand_id):
        return None
    send_instance = db.get(SendInstanceDB, send_instance_id)
    return said(send_instance.status, send_instance) if send_instance else None


def execute(
    db: Session, payload: dict, *, choice: dict | None = None, brand_id: int,
) -> ActionResult:
    """Approving is what starts it (ADR-142 §4): the send is accepted here and
    goes out through the workers (ADR-213), so the approval is complete once it
    is queued.

    `accept_send` takes its own row lock and refuses an instance that is
    already sending or sent, so a double approval cannot double-send. That guard
    existing is **not** a reason for the approvals service to skip its own lock:
    the next action to be written may well have no such protection, and a lock
    that only works because of what it happens to call is not a lock.
    """
    from app.delivery.service import accept_send, start_action

    send_instance_id = payload.get("send_instance_id")
    if not send_instance_id:
        return ActionResult(ok=False, message="this request names no send")

    try:
        accepted = accept_send(db, send_instance_id, brand_id=brand_id)
    except ValueError as refusal:
        # A clean refusal from the send path — already sent, snapshot missing,
        # audience unresolvable. Not an exception the approver caused, so it is
        # reported rather than raised.
        return ActionResult(ok=False, message=str(refusal))

    send_instance = db.query(SendInstanceDB).filter(
        SendInstanceDB.id == send_instance_id
    ).first()
    return ActionResult(
        ok=True,
        # Never an assumed "Sent" (task-323): nobody has been mailed yet.
        message=said(accepted, send_instance),
        audit_action=start_action(db, send_instance_id),
        audit_detail={"send_instance_id": send_instance_id},
    )


def waiting_for_a_person(db: Session, send_ids: list[int]) -> set[int]:
    """Which of these sends have a request to be sent that can still be answered.
    An expired one cannot, whatever its status says (`approvals.is_expired`)."""
    from sqlalchemy import func, or_

    from app.approvals.db_models import EXECUTING, PENDING, PendingActionDB

    return {send_id for (send_id,) in db.query(PendingActionDB.subject_id).filter(
        PendingActionDB.action_key == META.key, PendingActionDB.subject_id.in_(send_ids),
        or_(PendingActionDB.status == EXECUTING,
            (PendingActionDB.status == PENDING) & (
                PendingActionDB.expires_at.is_(None) | (PendingActionDB.expires_at > func.now()))))}


def hold_for_size(db: Session, send_id: int, size: int, ceiling: int, integration_id: int | None,
                  brand_id: int) -> int | None:
    """Hold one send for a person, as the fire route would (ADR-142 §4): the
    worker found it over the integration's limit (ADR-213). The same action,
    inbox and history. A send already held is left as it is."""
    from app.approvals import service as approvals
    from app.audit.service import ACTOR_INTEGRATION

    payload = {"send_instance_id": send_id, "held_for_size": {"recipients": size, "ceiling": ceiling}}
    try:
        approvals.request_approval(
            db, "send.fire_send_instance", payload=payload,
            summary=held_summary(summarise(db, send_id, brand_id=brand_id), payload),
            requested_by_type=ACTOR_INTEGRATION, requested_by_id=integration_id,
            brand_id=brand_id, subject_id=send_id,
        )
    except approvals.DuplicateRequest:
        db.rollback()
    return send_id


def held_summary(summary: str, payload: dict) -> str:
    """The inbox line, saying when a send was held for its size (task-341)."""
    size = (payload or {}).get("held_for_size")
    if not size:
        return summary
    return (f"{summary} — held for its size: {size['recipients']} recipients, above this "
            f"integration's unattended limit of {size['ceiling']}")
