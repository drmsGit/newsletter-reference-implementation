from sqlalchemy import JSON, Boolean, Column, DateTime, ForeignKey, Index, Integer, String, func, text

from app.database import Base


class SendInstanceDB(Base):
    __tablename__ = "send_instances"

    id = Column(Integer, primary_key=True, index=True)
    # ADR-150 points 2 and 9 — the sending brand, and singular by decision.
    #
    # This table already has two paths to a brand: snapshot -> variant ->
    # campaign (snapshot_id is NOT NULL) and audience_group_id. This column is
    # the ARBITER when those disagree, not a third opinion — the send went out
    # as this brand whatever the chain says. Same reasoning as the denormalised
    # channel/purpose below.
    brand_id = Column(Integer, ForeignKey("brands.id"), nullable=False, index=True)
    snapshot_id = Column(Integer, ForeignKey("snapshots.id"), nullable=False)
    name = Column(String(255), nullable=False)
    status = Column(String(50), nullable=False, default="draft")
    provider = Column(String(100), nullable=True)
    # The audience this send targets. Recorded so we know who a send went to
    # (its executions are materialized from the group at prepare time) and can
    # show it on the delivery page. Nullable for legacy/ad-hoc send instances.
    audience_group_id = Column(Integer, ForeignKey("audience_groups.id"), nullable=True)
    # Verified sender for a real (Resend) send, e.g. "News <news@domain.com>".
    # Null = the provider adapter falls back to its RESEND_FROM env default.
    from_address = Column(String(255), nullable=True)
    # **This column records how a send was planned. It no longer gates
    # anything** (ADR-176 point 4, 2026-09-29): every send re-resolves its
    # audience immediately before firing, whatever this says.
    #
    # It is kept rather than dropped because the five rows reading "freeze"
    # were frozen — rewriting them to "rerun" would falsify history to match a
    # decision taken afterwards. Only un-fired rows were backfilled. Dropping
    # it would also be a hand-written migration in a repository with no
    # Alembic, for no behavioural gain.
    #
    # `prepare_send_from_audience` refuses "freeze" by name, so nothing new can
    # be written with it; a reader who sees one is looking at a send planned
    # before that date.
    audience_resolution_mode = Column(String(20), nullable=False, default="rerun")
    # "Don't send if no slot resolved" (task-228; ADR-086 addendum 2026-10-08):
    # chosen when the send is planned, off by default. On, a recipient whose
    # personalised blocks all came up empty is skipped even though static
    # content rendered. Per send, not per variant: the same variant may go out
    # once where those blocks are the point and once where they are a bonus.
    skip_without_resolution = Column(Boolean, nullable=False, default=False, server_default="false")
    # Derived from the child executions once the send finishes, rather than set
    # unconditionally. Persisted rather than computed on read because
    # monitoring, retries and the audit trail all want the number without a
    # GROUP BY, and because a finished send's counts do not change.
    #
    # excluded_count is deliberately separate from failed_count: an excluded
    # recipient is the exclusion stack working (ADR-163 point 7), not a
    # delivery problem, and folding the two together would recreate the lie
    # this field exists to stop.
    # `server_default` as well as `default` (2026-09-29, task-12): the migration
    # that added this NOT NULL column backfilled it with a database default,
    # and the models did not declare one — so the two paths built different
    # schemas. The rule: the database never supplies a default the models
    # do not declare.
    sent_count = Column(Integer, nullable=False, default=0, server_default=text("0"))
    failed_count = Column(Integer, nullable=False, default=0, server_default=text("0"))
    excluded_count = Column(Integer, nullable=False, default=0, server_default=text("0"))
    # Set when a send is scheduled for later (normal calendar-time newsletter
    # scheduling, distinct from AI per-recipient send-time optimization). Status
    # is "scheduled" until it fires. Null = send on manual Trigger.
    scheduled_at = Column(DateTime(timezone=True), nullable=True)
    # The queue (ADR-213, migration 0054). `queued_at` is when the send was last
    # accepted; a send without it was never queued, so no worker touches it.
    # `queued_from` is the status it had, which it gets back when it turns out
    # to need a person's approval. `last_served_at` lets workers alternate.
    queued_at = Column(DateTime(timezone=True), nullable=True)
    queued_from = Column(String(50), nullable=True)
    last_served_at = Column(DateTime(timezone=True), nullable=True)
    # Who fired it, when that was an integration, and how many people it might
    # mail without a person at that moment (ADR-166 addendum 2026-10-09): the
    # worker asks again, because the audience may have grown since.
    fired_by_integration_id = Column(Integer, ForeignKey("integrations.id", ondelete="SET NULL"), nullable=True)
    fired_ceiling = Column(Integer, nullable=True)
    # Why the send ended without going out to everyone, in words for a manager.
    outcome_reason = Column(String(500), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


class DeliveryExecutionDB(Base):
    __tablename__ = "delivery_executions"
    __table_args__ = (
        # An audience rule about one send filters by the send (task-296); a send
        # comparing its audience slice by slice also asks by recipient (ADR-213).
        Index("ix_delivery_executions_send_recipient", "send_instance_id", "recipient_id"),
        # One address gets one mail per send, whichever worker gets there.
        Index("ux_delivery_executions_send_address", "send_instance_id", "address_key", unique=True,
              postgresql_where=text("address_key IS NOT NULL")),
    )

    id = Column(Integer, primary_key=True, index=True)
    send_instance_id = Column(Integer, ForeignKey("send_instances.id"), nullable=False)
    recipient_id = Column(Integer, ForeignKey("recipients.id"), nullable=False)
    # A hash of the address this person has in this send, claimed when their
    # portion begins (ADR-213). Two people sharing an inbox can be in different
    # portions; the unique index lets one of them have it.
    address_key = Column(String(64), nullable=True)
    # "created" | "sent" | "failed" | "excluded".
    # "excluded" is not a failure: the recipient was deliberately not sent to,
    # and exclusion_reason says which stage of the ADR-163 point 7 stack
    # dropped them and why. Anything aggregating statuses has to know the
    # difference — an excluded recipient is a correct outcome, a failed one is
    # a problem.
    status = Column(String(50), nullable=False, default="created")
    # Populated only when status == "excluded". The property ADR-163 point 8
    # requires: "why didn't Anna get this?" answerable from the data rather
    # than from whether someone happened to be reading the log.
    exclusion_reason = Column(String(255), nullable=True)
    provider = Column(String(100), nullable=True)
    provider_message_id = Column(String(255), nullable=True, unique=True, index=True)
    #: The unsubscribe link's credential (ADR-191 point 2, migration 0041): a
    #: random token minted when the message is sent. The message knows the
    #: person, brand, channel and purpose, so nothing else is needed — and
    #: nothing is signed, so no rotated secret can break a link already sent.
    unsubscribe_token = Column(String(64), nullable=True, unique=True, index=True)
    # Denormalized at plan time (ADR-163 addendum 2026-09-12, point 1). An
    # inbound bounce/complaint webhook resolves a provider message id to this
    # row and must write a consent event keyed (recipient, channel, purpose) —
    # deriving channel from here would mean execution → send instance →
    # snapshot → variant on every inbound event, the same four-join shape
    # ADR-164 point 9 rejected for SignalContributionDB, and it degrades to
    # unknowable once executions are pruned.
    # **No Python-side default either** (task-42). migrate_0024 dropped the
    # database defaults as fail-open; these two survived it, and that is how a
    # push send's late joiner was planned as an email. A creator that forgets
    # is now a NOT NULL error rather than a silent email.
    channel = Column(String(50), nullable=False)
    purpose = Column(String(50), nullable=False)
    # **What this recipient got** (ADR-183, migration 0027), written in the
    # send loop. With the snapshot's frame it answers "what content did this
    # person receive, as of the send date": `sent_at` (not `updated_at`, which
    # later updates overwrite), `delivery_record` (their decision-slot picks,
    # each with a copy of its values and the content version used, and the
    # frame's template fingerprint), and `artifact_hash` over what was rendered.
    sent_at = Column(DateTime(timezone=True), nullable=True)
    delivery_record = Column(JSON, nullable=True)
    artifact_hash = Column(String(64), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


class SendPortionDB(Base):
    """A part of a send that one worker works through (ADR-213): the send's
    executions with an id in this range.

    "open" | "working" | "done", or how it ended early: "failed" (an error) and
    "dropped" (not begun, because the send stopped). Which worker has it is not
    written here: it holds a database lock on the row's id, which ends with its
    connection, so a portion that reads "working" and is not locked was left by
    a worker that died."""

    __tablename__ = "send_portions"
    __table_args__ = (Index("ix_send_portions_send_status", "send_instance_id", "status"),)

    id = Column(Integer, primary_key=True)
    send_instance_id = Column(Integer, ForeignKey("send_instances.id", ondelete="CASCADE"), nullable=False)
    position = Column(Integer, nullable=False)
    first_execution_id = Column(Integer, nullable=False)
    last_execution_id = Column(Integer, nullable=False)
    status = Column(String(20), nullable=False)
    started_at = Column(DateTime(timezone=True), nullable=True)
    finished_at = Column(DateTime(timezone=True), nullable=True)


class SendPaceDB(Base):
    """One row: when mails were last handed over and how many, for the highest
    speed all workers share (`app/delivery/pace.py`)."""

    __tablename__ = "send_pace"

    id = Column(Integer, primary_key=True, autoincrement=False)
    handed_over_at = Column(DateTime(timezone=True), nullable=True)
    mails = Column(Integer, nullable=False)


class SendNoticeDB(Base):
    """A send that needs a person, until people were told (task-127.10).
    Written with what happened; the app mails it (`app/delivery/notices.py`)."""

    __tablename__ = "send_notices"
    __table_args__ = (
        Index("ix_send_notices_send", "send_instance_id", "event"),
        Index("ix_send_notices_open", "id", postgresql_where=text("done_at IS NULL")),
    )

    id = Column(Integer, primary_key=True)
    #: "not_sent" | "waiting" | "standing_still" | "errors"
    event = Column(String(20), nullable=False)
    send_instance_id = Column(Integer, ForeignKey("send_instances.id", ondelete="CASCADE"), nullable=False)
    #: The held request, for "waiting".
    pending_action_id = Column(Integer, ForeignKey("pending_actions.id", ondelete="CASCADE"), nullable=True)
    reason = Column(String(500), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    #: The accounts that have it, by internal id, so a later try skips them.
    mailed_to = Column(JSON, nullable=True)
    tries = Column(Integer, server_default="0", nullable=False)
    try_again_at = Column(DateTime(timezone=True), nullable=True)
    #: Mailed to everyone, given up, or settled before the mail left.
    done_at = Column(DateTime(timezone=True), nullable=True)
