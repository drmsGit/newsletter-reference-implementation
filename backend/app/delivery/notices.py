"""Telling people that a send needs them (task-127.10, ADR-213, ADR-204).

Four events, because each needs a person to act: a send did not go out, waits
for approval, stands still, or ended with errors. A send that went well says
nothing, or the important mail goes unread.

**Noting and mailing are apart.** Whoever finds out — a worker, an approval, a
scheduler's sweep — writes a row (`note`) in the transaction it is in anyway.
The app mails the open rows a moment later (`run`, every minute). So a mail that
cannot be sent never stops or changes a send, and "no worker is running" is
found by something that is not a worker.

The mails only point to the app; nothing is decided from one (ADR-142). They
name sends, brands and numbers, never a recipient.
"""
import hashlib
import logging
import threading
from collections import defaultdict
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, text
from sqlalchemy.orm import Session

from app.delivery.db_models import DeliveryExecutionDB, SendInstanceDB, SendNoticeDB

logger = logging.getLogger(__name__)

NOT_SENT, WAITING, STANDING_STILL, ERRORS = "not_sent", "waiting", "standing_still", "errors"

#: The `X-Send-Alert` header, for programs that sort by headers. Like the start
#: of each subject (in the templates), people build rules on it: never change one.
HEADER = {NOT_SENT: "not-sent", WAITING: "waiting-for-approval", STANDING_STILL: "standing-still", ERRORS: "errors"}

#: No accepted send has moved for so long: nobody is working on any.
NO_WORKER_AFTER = timedelta(minutes=10)
#: A note waits this long, so that what one sweep holds becomes one mail.
SETTLE = timedelta(seconds=30)
#: After a mail that failed. Then it is given up.
TRY_AGAIN_AFTER = (timedelta(minutes=5), timedelta(minutes=15), timedelta(minutes=60))

EVERY_SECONDS = 60.0
THREAD_NAME = "send-notices"
#: One app process at a time mails, however many run.
RUN_LOCK = 2130127


# --- noting --------------------------------------------------------------------------------

def note(db: Session, event: str, send_instance_id: int, reason: str | None = None,
         pending_action_id: int | None = None) -> None:
    """Write down that a send needs somebody. The caller commits."""
    db.add(SendNoticeDB(event=event, send_instance_id=send_instance_id, pending_action_id=pending_action_id,
                        reason=(reason or "")[:500] or None))


def close_older(db: Session, send_instance_id: int) -> None:
    """The send is started again: what was not mailed yet about earlier runs is
    out of date. A request waiting for approval ends with its decision instead.
    The caller commits."""
    db.query(SendNoticeDB).filter(
        SendNoticeDB.send_instance_id == send_instance_id, SendNoticeDB.done_at.is_(None), SendNoticeDB.event != WAITING,
    ).update({"done_at": func.now()}, synchronize_session=False)


def note_refused(db: Session, send_instance_id: int, reason: str) -> None:
    """A start that was refused with nobody watching. A scheduler asks again
    and again: once per reason, until the send was accepted in between."""
    reason = reason[:500]
    queued_at = db.query(SendInstanceDB.queued_at).filter(SendInstanceDB.id == send_instance_id).scalar()
    known = db.query(SendNoticeDB.id).filter(SendNoticeDB.event == NOT_SENT, SendNoticeDB.reason == reason,
                                             SendNoticeDB.send_instance_id == send_instance_id)
    if queued_at is not None:
        known = known.filter(SendNoticeDB.created_at > queued_at)
    if known.first() is None:
        note(db, NOT_SENT, send_instance_id, reason)
        db.commit()


def _last_moved(db: Session, sends) -> dict[int, datetime]:
    newest = dict(db.query(DeliveryExecutionDB.send_instance_id, func.max(DeliveryExecutionDB.updated_at))
                  .filter(DeliveryExecutionDB.send_instance_id.in_([s.id for s in sends]))
                  .group_by(DeliveryExecutionDB.send_instance_id).all())
    return {s.id: max(t for t in (s.updated_at, s.queued_at, s.last_served_at, newest.get(s.id)) if t is not None)
            for s in sends}


def note_standing_still(db: Session) -> None:
    """Accepted sends nobody works on. When none of them moves, no worker does;
    one alone gets longer, because it may be waiting for its turn (ADR-192's
    thirty minutes)."""
    from app.delivery.service import QUEUED, STOPPING, STRANDED_AFTER

    sends = db.query(SendInstanceDB).filter(SendInstanceDB.queued_at.isnot(None),
                                            SendInstanceDB.status.in_((QUEUED, "sending", STOPPING))).all()
    if not sends:
        return
    moved = _last_moved(db, sends)
    now = db.query(func.now()).scalar()
    nobody = now - max(moved.values()) > NO_WORKER_AFTER
    reported = dict(db.query(SendNoticeDB.send_instance_id, func.max(SendNoticeDB.created_at))
                    .filter(SendNoticeDB.event == STANDING_STILL, SendNoticeDB.send_instance_id.in_(list(moved)))
                    .group_by(SendNoticeDB.send_instance_id).all())
    for send in sends:
        last = moved[send.id]
        if not (nobody or now - last > STRANDED_AFTER):
            continue
        if send.id in reported and reported[send.id] > last:
            continue        # this incident is known
        note(db, STANDING_STILL, send.id,
             (f"Nothing has happened since {_when(last)}. "
              + ("No send is moving, so probably no send worker is running."
                 if nobody else "Other sends are moving.")))
    db.commit()


# --- mailing -------------------------------------------------------------------------------

def _when(at: datetime) -> str:
    return f"{at.astimezone(timezone.utc):%-d %B %Y, %H:%M} UTC"


def _still_needs_somebody(db: Session, row, send, moved: dict) -> bool:
    from app.approvals import service as approvals
    from app.approvals.db_models import PENDING

    if row.event == WAITING:
        held = db.get(approvals.PendingActionDB, row.pending_action_id) if row.pending_action_id else None
        return held is not None and approvals.effective_status(held) == PENDING
    if row.event == STANDING_STILL:
        return moved[send.id] <= row.created_at        # ending is a move too
    return True         # closed by `close_older` if it was started again


def _line(db: Session, row, send) -> dict:
    """One send in a mail: its name, why, and where to look."""
    from app.approvals.db_models import PendingActionDB
    from app.subscriptions.service import public_base_url

    path, reason = f"deliveries/{send.id}", row.reason or ""
    if row.event == WAITING:
        path = f"approvals/{row.pending_action_id}"
        expires = db.get(PendingActionDB, row.pending_action_id).expires_at
        if expires is not None:
            reason = f"{reason} Without a decision the request lapses on {_when(expires)}.".strip()
    return {"name": send.name, "reason": reason, "url": f"{public_base_url()}/manager/{path}"}


def _mail_together(db: Session, event: str, brand, rows: list, at: datetime) -> None:
    """One mail per person for these rows, and what is left to try again."""
    from app.auth import service as auth
    from app.auth.permissions import SENDS_EXECUTE
    from app.system_mail import transport
    from app.system_mail.service import compose

    mail_name = f"send_alert_{event}"
    lines = {row.id: _line(db, row, send) for row, send in rows}
    people = [(user.id, user.email) for user in auth.users_with_permission(db, SENDS_EXECUTE, brand.id)]
    brand_name, brand_key = brand.name, brand.key
    told = {row.id: list(row.mailed_to or []) for row, _ in rows}
    rows = [row for row, _ in rows]
    db.commit()         # nothing is held open while the provider answers

    if not people:
        logger.error("send alert %s for brand %s: nobody may start sends there, so nobody was told", event, brand_key)
        transport.record_attempt(None, mail_name, sent=False)
    missed = False
    for user_id, email in people:
        due = [row_id for row_id in lines if user_id not in told[row_id]]
        if not due:
            continue
        try:
            mail = compose(mail_name, brand=brand_name, sends=[lines[row_id] for row_id in due])
            if transport.system_mail_provider() == "mock" or transport.undeliverable_address(email):
                logger.info("%s — not mailed to account %s: no real mail goes there", mail.envelope["subject"], user_id)
            else:
                mail.envelope["headers"] = {"X-Send-Alert": HEADER[event], "X-Send-Alert-Brand": brand_key}
                # The same key on every try, so a provider that knows it does not mail twice.
                mail.idempotency_key = "send-alert-" + hashlib.sha256(f"{due}/{user_id}".encode()).hexdigest()[:32]
                transport.hand_over(email, mail)
                transport.record_attempt(user_id, mail_name, sent=True)
            for row_id in due:
                told[row_id].append(user_id)
        except Exception as error:  # noqa: BLE001 — one person's failure is not the next one's
            missed = True
            logger.error("send alert %s was not sent to account %s: %s", event, user_id, type(error).__name__
                         if not isinstance(error, transport.NotAccepted) else error)
            transport.record_attempt(user_id, mail_name, sent=False)
    for row in rows:
        row.mailed_to = told[row.id]
        row.tries = (row.tries or 0) + 1
        if missed and row.tries <= len(TRY_AGAIN_AFTER):
            row.try_again_at = at + TRY_AGAIN_AFTER[row.tries - 1]
        else:
            row.done_at = func.now()
    db.commit()


def _mail_open(db: Session, at: datetime) -> None:
    from app.auth.db_models import BrandDB

    open_rows = (db.query(SendNoticeDB, SendInstanceDB)
                 .join(SendInstanceDB, SendInstanceDB.id == SendNoticeDB.send_instance_id)
                 .filter(SendNoticeDB.done_at.is_(None)).order_by(SendNoticeDB.id).all())
    still = [send for row, send in open_rows if row.event == STANDING_STILL]
    moved = _last_moved(db, still) if still else {}
    together = defaultdict(list)
    for row, send in open_rows:
        if (row.try_again_at or row.created_at + SETTLE) > at:
            continue
        if _still_needs_somebody(db, row, send, moved):
            # A new row does not join an old one's later try: the unique key
            # stands for the same sends every time.
            together[(send.brand_id, row.event, row.tries or 0)].append((row, send))
        else:
            row.done_at = func.now()
    db.commit()
    for (brand_id, event, _), rows in together.items():
        try:
            _mail_together(db, event, db.get(BrandDB, brand_id), rows, at)
        except Exception:
            db.rollback()
            logger.exception("send alert %s for brand %s failed", event, brand_id)


def run(at: datetime | None = None) -> None:
    """One round. `at` is the moment the mails' waiting times are held against."""
    from app.database import SessionLocal, engine

    with engine.connect() as holder:
        if not holder.execute(text("SELECT pg_try_advisory_lock(:key)"), {"key": RUN_LOCK}).scalar():
            return
        try:
            with SessionLocal() as db:
                note_standing_still(db)
                _mail_open(db, at or datetime.now(timezone.utc))
        finally:
            holder.execute(text("SELECT pg_advisory_unlock(:key)"), {"key": RUN_LOCK})


# --- the clock -----------------------------------------------------------------------------

class Clock:
    """Runs the check while the app does. Started by the app, not by an import:
    a script or a test that imports it starts nothing."""

    def __enter__(self):
        self._over = threading.Event()
        self._thread = threading.Thread(target=self._tick, name=THREAD_NAME, daemon=True)
        self._thread.start()
        return self

    def _tick(self):
        while not self._over.wait(EVERY_SECONDS):
            try:
                run()
            except Exception:
                logger.exception("the check for sends that need somebody failed; it runs again")

    def __exit__(self, *_):
        self._over.set()
        self._thread.join(timeout=5)
