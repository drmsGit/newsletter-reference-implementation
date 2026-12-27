"""Working off the sends that were accepted (ADR-213).

`service.accept_send` queues a send. Everything after that happens here, in as
many worker processes as a company wants (`app/send_worker.py`):

1. **Resolve.** One worker works out the audience, slice by slice, and checks
   its size again: over a limit, nobody is mailed.
2. **Portions.** The people are split into portions of `SEND_PORTION`. Workers
   take turns between the sends that are running, a portion of each. At a low
   highest speed a worker hands its portion back after a minute (`pace.py`).
3. **Finish.** Whoever finds nothing left to do counts the outcome.

**Who has what is a PostgreSQL advisory lock, held by the worker's connection.**
It ends when the connection does, however that happens, so a portion left by a
dead worker is free at once and another takes it over: whoever was being handed
to the provider becomes `uncertain`, everyone else goes on as if nothing had
been. That only holds while a worker saves over the very connection that has
the lock, so its session refuses any other (`worker_session`).
"""
import logging
import time
from collections import OrderedDict
from contextlib import contextmanager

from sqlalchemy import event, func, text
from sqlalchemy.orm import Session

from app import group_lookups
from app.delivery import service
from app.delivery.db_models import DeliveryExecutionDB, SendInstanceDB, SendPortionDB
from app.delivery.service import QUEUED, STOPPED, STOPPING, UNCERTAIN, SendStopped, Stopping, TurnOver
from app.modules.registry import checked_once_per_group

logger = logging.getLogger(__name__)

#: How many people one portion has. An opt-out during a send counts for every
#: portion not begun yet.
SEND_PORTION = 500

OPEN, WORKING, DONE, FAILED, DROPPED = "open", "working", "done", "failed", "dropped"
UNFINISHED = (OPEN, WORKING)

#: Statuses in which a send still needs a worker.
WITH_WORKERS = (QUEUED, "sending", STOPPING)

#: The two kinds of lock, as the first of an advisory lock's two numbers. The
#: second is the row's id. Any pair works, as long as nothing else here uses it.
SEND_LOCK, PORTION_LOCK = 21301, 21302

#: How many portions of a send a worker tries before it looks at the next send:
#: more than there are workers, because every one tried may be somebody's.
_TRIED = 200

#: How many sends a worker keeps the built emails of (`SharedMails`).
_KEPT_MAILS = 3


class ConnectionLost(RuntimeError):
    """The connection that held this worker's locks is gone, and so are they."""


@contextmanager
def worker_session():
    """A session on one connection of its own that never moves to another.

    SQLAlchemy replaces a broken connection by itself: a session whose
    connection died fails once and then carries on over a new one, without the
    lock, beside the worker that took over. So every transaction checks first
    that it is still the same connection."""
    from app.database import engine

    connection = engine.connect()
    connection.detach()     # not returned to the pool: closing it frees the locks
    original = connection.connection.dbapi_connection
    db = Session(bind=connection, autoflush=False, expire_on_commit=False)

    @event.listens_for(db, "after_begin")
    def _still_the_same(_session, _transaction, begun_on):
        if begun_on.connection.dbapi_connection is not original:
            raise ConnectionLost("the connection holding this worker's locks is gone")

    try:
        yield db
    finally:
        try:
            db.close()
        finally:
            connection.close()


def _lock(db: Session, kind: int, row_id: int) -> bool:
    return db.execute(text("SELECT pg_try_advisory_lock(:k, :i)"), {"k": kind, "i": row_id}).scalar()


def _unlock(db: Session, kind: int, row_id: int) -> None:
    db.execute(text("SELECT pg_advisory_unlock(:k, :i)"), {"k": kind, "i": row_id})
    db.commit()


def _alive(db: Session) -> bool:
    """Whether the connection, and with it every lock, is still there."""
    try:
        db.rollback()
        db.execute(text("SELECT 1"))
        db.commit()
        return True
    except Exception:
        return False


# --- for accepting and releasing a send ---------------------------------------------

def forget_portions(db: Session, send_instance_id: int) -> None:
    db.query(SendPortionDB).filter(SendPortionDB.send_instance_id == send_instance_id).delete(
        synchronize_session=False)


def close_portions(db: Session, send_instance_id: int) -> None:
    """Nothing of this send is taken up again."""
    db.query(SendPortionDB).filter(
        SendPortionDB.send_instance_id == send_instance_id, SendPortionDB.status.in_(UNFINISHED),
    ).update({"status": DROPPED}, synchronize_session=False)


def held_by_a_worker(db: Session, send_instance_id: int) -> bool:
    """Whether a living worker has this send or a portion of it. Asked by taking
    the locks until the end of the transaction, so nobody gets one in between.
    An open portion needs none: beginning it waits for the send's row."""
    working = db.query(SendPortionDB.id).filter(
        SendPortionDB.send_instance_id == send_instance_id, SendPortionDB.status == WORKING).all()
    locks = [(SEND_LOCK, send_instance_id)] + [(PORTION_LOCK, row.id) for row in working]
    return not all(
        db.execute(text("SELECT pg_try_advisory_xact_lock(:k, :i)"), {"k": kind, "i": row_id}).scalar()
        for kind, row_id in locks
    )


# --- working -------------------------------------------------------------------------

class Worker:
    """One worker's look at the queue. `stopping` is asked between people."""

    def __init__(self, db: Session, stopping=None):
        self.db = db
        self.stopping = stopping
        self._mails: OrderedDict[int, object] = OrderedDict()

    def work_once(self, *, only: int | None = None) -> bool:
        """Do one piece of work: resolve a send, work through one portion, or
        finish a send. False when there is nothing to do right now. The send
        that has waited longest for a worker comes first, so sends alternate."""
        db = self.db
        waiting = db.query(SendInstanceDB.id).filter(
            SendInstanceDB.status.in_(WITH_WORKERS), SendInstanceDB.queued_at.isnot(None))
        if only is not None:
            waiting = waiting.filter(SendInstanceDB.id == only)
        ids = [row.id for row in waiting.order_by(
            func.coalesce(SendInstanceDB.last_served_at, SendInstanceDB.queued_at), SendInstanceDB.id)]
        db.commit()
        return any(self._advance(send_id) for send_id in ids)

    def _advance(self, send_id: int) -> bool:
        db = self.db
        portion = self._take_portion(send_id)
        if portion is not None:
            try:
                self._work_portion(send_id, *portion)
            finally:
                if _alive(db):
                    _unlock(db, PORTION_LOCK, portion[0])
            return True
        if not _lock(db, SEND_LOCK, send_id):
            db.commit()
            return False
        try:
            return self._resolve_or_finish(send_id)
        finally:
            if _alive(db):
                _unlock(db, SEND_LOCK, send_id)

    def _take_portion(self, send_id: int):
        """A portion nobody has, not begun or left by a worker that died: its id
        and the first and last execution in it."""
        db = self.db
        for (portion_id,) in db.query(SendPortionDB.id).filter(
                SendPortionDB.send_instance_id == send_id, SendPortionDB.status.in_(UNFINISHED),
        ).order_by(SendPortionDB.position).limit(_TRIED).all():
            if not _lock(db, PORTION_LOCK, portion_id):
                continue
            # The send's row too, and both read again: the portion may have been
            # finished, or the send stopped or released, since the list was read.
            send = self._send(send_id, lock=True)
            portion = db.query(SendPortionDB).populate_existing().filter(SendPortionDB.id == portion_id).first()
            if send is not None and send.status == "sending" and portion is not None and portion.status in UNFINISHED:
                if portion.status == WORKING:
                    logger.warning("send %s: taking over portion %s from a worker that is gone",
                                   send_id, portion.position)
                portion.status = WORKING
                portion.started_at = func.now()
                send.last_served_at = func.clock_timestamp()
                db.commit()
                return portion.id, portion.first_execution_id, portion.last_execution_id
            gone_on = send is not None and send.status == "sending"
            db.commit()
            _unlock(db, PORTION_LOCK, portion_id)
            if not gone_on:
                break       # stopped: none of the others is begun either
        db.commit()
        return None

    def _send(self, send_id: int, *, lock: bool = False):
        query = self.db.query(SendInstanceDB).populate_existing().filter(SendInstanceDB.id == send_id)
        return (query.with_for_update() if lock else query).first()

    def _work_portion(self, send_id: int, portion_id: int, first: int, last: int) -> None:
        db = self.db
        try:
            send = self._send(send_id)
            with checked_once_per_group(), group_lookups.group_lookups(db):
                snapshot, variant, subject, provider = service.sendable(db, send)
                executions = (
                    db.query(DeliveryExecutionDB).populate_existing()
                    .filter(DeliveryExecutionDB.send_instance_id == send_id,
                            DeliveryExecutionDB.id.between(first, last),
                            DeliveryExecutionDB.status.in_(("created", "sending")))
                    .order_by(DeliveryExecutionDB.id).all()
                )
                if executions:
                    service._deliver_claimed(db, send, snapshot, variant, subject, provider, executions,
                                             self._mails_of(send_id, executions[0].channel), self.stopping)
            self._end_portion(portion_id, DONE)
        except Stopping:
            self._end_portion(portion_id, OPEN)
            raise
        except TurnOver:
            self._end_portion(portion_id, OPEN)
        except SendStopped:
            pass        # `end_stop` closes the portion, once nobody has any
        except Exception as error:
            if not _alive(db):
                raise ConnectionLost(str(error)) from error
            # The send stops here: no portion begins any more, those that others
            # are in the middle of are finished, and then it ends as failed,
            # which can be started again. Everyone mailed so far stays mailed.
            db.query(SendPortionDB).filter(SendPortionDB.send_instance_id == send_id, SendPortionDB.status == OPEN
                                           ).update({"status": DROPPED}, synchronize_session=False)
            self._stopped_by(send_id, error)
            self._end_portion(portion_id, FAILED)
            raise
        finally:
            db.expunge_all()

    def _stopped_by(self, send_id: int, error: Exception) -> None:
        # The kind of error only: its text can hold somebody's address.
        logger.exception("send %s stopped by an error", send_id)
        self.db.query(SendInstanceDB).filter(SendInstanceDB.id == send_id).update(
            {"outcome_reason": f"Stopped by an error ({type(error).__name__}); the server log says more."},
            synchronize_session=False)

    def _end_portion(self, portion_id: int, status: str) -> None:
        self.db.query(SendPortionDB).filter(SendPortionDB.id == portion_id).update(
            {"status": status, "finished_at": None if status == OPEN else func.now()}, synchronize_session=False)
        self.db.commit()

    def _mails_of(self, send_id: int, channel: str):
        from app.rendering.shared_mail import SharedMails

        mails = self._mails.pop(send_id, None) or SharedMails(channel)
        self._mails[send_id] = mails
        while len(self._mails) > _KEPT_MAILS:
            self._mails.popitem(last=False)
        return mails

    # --- before the first portion and after the last ---

    def _resolve_or_finish(self, send_id: int) -> bool:
        """With the send's own lock, and no portion free to take."""
        db = self.db
        send = self._send(send_id, lock=True)
        if send is None or send.status not in WITH_WORKERS:
            db.commit()
            return False
        if send.status == STOPPING:
            if held_by_a_worker(db, send_id):
                db.commit()
                return False        # others finish what they are handing over
            end_stop(db, send_id)
            return True
        portions = dict(db.query(SendPortionDB.status, func.count())
                        .filter(SendPortionDB.send_instance_id == send_id).group_by(SendPortionDB.status).all())
        if not portions:
            # Under the lock, so that a stop in this moment is not overwritten.
            send.status = "sending"
        db.commit()
        if any(portions.get(status) for status in UNFINISHED):
            return False        # others are working on the last ones
        if portions:
            self._finish(send, "failed" if portions.get(FAILED) or portions.get(DROPPED) else None)
            return True
        try:
            self._resolve(send)
        except Exception as error:
            if not _alive(db):
                raise ConnectionLost(str(error)) from error
            self._stopped_by(send_id, error)
            self._finish(self._send(send_id), "failed")
            raise
        finally:
            db.expunge_all()
        return True

    def _resolve(self, send) -> None:
        """Who is mailed, counted before the first mail, and the portions. Safe
        to begin again: a worker that died here left no portion."""
        from app.settings.service import get_max_send_recipients, starting_limit_note

        db = self.db
        size = service.reconcile_executions_to_audience(db, send)
        # The audience may have grown since the send was accepted. Decided with
        # the user 2026-12-26: over a limit, nobody is mailed.
        if size is not None:
            cap = get_max_send_recipients(db)
            if size > cap:
                note = starting_limit_note(db)
                self._finish(send, "failed", nobody=f"Nobody was mailed: the audience has {size} people now, "
                                                    f"over the limit of {cap}." + (f" {note}" if note else ""))
                return
        # What an integration may send without a person. A scheduler's call does
        # not count (task-127.5), so this is where it is asked. 0 means never,
        # for nobody too (Codex doc-17).
        ceiling = send.fired_ceiling
        if ceiling is not None:
            if size is None:
                size = service.recipients_now(db, send)
            if ceiling == 0 or size > ceiling:
                self._hold(send, size)
                return
        # A person who failed, or was excluded, on an earlier run is looked at
        # anew; and an address only counts as taken by somebody who was mailed.
        Execution = DeliveryExecutionDB
        again = db.query(Execution).filter(Execution.send_instance_id == send.id)
        again.filter(Execution.status.in_(("created", "failed", "excluded")), Execution.address_key.isnot(None)
                     ).update({"address_key": None}, synchronize_session=False)
        again.filter(Execution.status.in_(("failed", "excluded")),
                     func.coalesce(Execution.exclusion_reason, "") != service._LEFT_AUDIENCE,
                     ).update({"status": "created", "exclusion_reason": None}, synchronize_session=False)
        made = db.execute(text(
            "INSERT INTO send_portions (send_instance_id, position, first_execution_id, last_execution_id, status) "
            "SELECT :send, part, min(id), max(id), 'open' FROM ("
            "  SELECT id, (row_number() OVER (ORDER BY id) - 1) / :size AS part FROM delivery_executions"
            "  WHERE send_instance_id = :send AND status IN ('created', 'sending')) people "
            "GROUP BY part ORDER BY part"), {"send": send.id, "size": SEND_PORTION}).rowcount
        db.commit()
        logger.info("send %s: %d portion(s)", send.id, made)
        if not made:
            self._finish(send)

    def _hold(self, send, size: int) -> None:
        """More people than the integration that fired it may mail alone: back to
        where it was, and waiting for a person (ADR-166 addendum 2026-10-09)."""
        from app.approvals.actions.send_fire import META, hold_for_size
        from app.approvals.service import retire_lapsed

        send_id, integration_id, ceiling, brand_id = (
            send.id, send.fired_by_integration_id, send.fired_ceiling, send.brand_id)
        # First, because it commits: below, the status and the request go together.
        retire_lapsed(self.db, META.key, "send_instance", send_id)
        send = self._send(send_id, lock=True)
        if send.status != "sending":
            self.db.commit()
            return          # a person stopped it meanwhile; the next look ends it
        # Saved together with the request (task-450): a worker that dies before
        # that leaves the send under way, and another one comes here again.
        self._back(send)
        hold_for_size(self.db, send_id, size, ceiling, integration_id, brand_id)
        # A request that was already open took the status back with it.
        send = self._send(send_id, lock=True)
        if send.status == "sending":
            self._back(send)
        self.db.commit()

    @staticmethod
    def _back(send) -> None:
        send.status = send.queued_from or "draft"
        send.queued_at = None

    def _finish(self, send, status: str | None = None, nobody: str | None = None) -> None:
        self._mails.pop(send.id, None)
        finish(self.db, send.id, status, nobody)


def end_stop(db: Session, send_instance_id: int) -> str:
    """End a send a person stopped, once no worker has it. Its row is locked."""
    close_portions(db, send_instance_id)
    # Left by a worker that died in the middle of handing them over.
    db.query(DeliveryExecutionDB).filter(
        DeliveryExecutionDB.send_instance_id == send_instance_id, DeliveryExecutionDB.status == "sending",
    ).update({"status": UNCERTAIN, "exclusion_reason": service.NO_ANSWER}, synchronize_session=False)
    return finish(db, send_instance_id)


def finish(db: Session, send_instance_id: int, status: str | None = None, nobody: str | None = None) -> str:
    """The send's outcome, from its people rather than declared: 100 failed
    deliveries of 100 are not a sent campaign. `nobody` says why a send
    was not begun at all. A stop that came in the meantime is kept."""
    from app.audit import service as audit
    from app.delivery import notices

    send = db.query(SendInstanceDB).populate_existing().filter(
        SendInstanceDB.id == send_instance_id).with_for_update().one()
    # "excluded" is counted apart from "failed": an excluded person is the
    # exclusion stack working, not a delivery problem.
    counts = dict(db.query(DeliveryExecutionDB.status, func.count())
                  .filter(DeliveryExecutionDB.send_instance_id == send.id)
                  .group_by(DeliveryExecutionDB.status).all())
    sent, excluded = counts.get("sent", 0), counts.get("excluded", 0)
    # An uncertain delivery is not a delivery (task-318): it counts with the
    # failures, so the send never reads "sent" over people who may not have
    # had it. Its own status keeps it findable in the executions list.
    failed = counts.get("failed", 0) + counts.get(UNCERTAIN, 0)
    left, everyone = counts.get("created", 0), sum(counts.values())
    begun = db.query(SendPortionDB.id).filter(SendPortionDB.send_instance_id == send.id).first() is not None
    send.sent_count, send.failed_count, send.excluded_count = sent, failed, excluded
    if nobody:
        send.outcome_reason = nobody
    if not begun:
        left += counts.get("failed", 0)     # from an earlier run, and tried again when it goes on
    if send.status == STOPPING and (left or not begun):
        # An error or a limit that came with it is still said.
        reached = f"Stopped by a person: {sent} of {everyone} people were mailed, {left} are left."
        send.outcome_reason = " ".join(part for part in (reached, send.outcome_reason) if part)[:500]
        send.status = STOPPED
    else:
        send.status = status or (
            "partial_failed" if sent and failed else "sent" if sent else "failed" if failed
            # Nobody to mail: neither a success to report green nor a failure to
            # retry, so it has its own name.
            else "no_recipients"
        )
    # What needs a person is noted in the same transaction (task-127.10). A stop
    # was a person's own doing.
    if send.status == "no_recipients":
        nobody = ("Nobody could be mailed: everybody in the audience is excluded." if excluded
                  else "Nobody matches the audience any more.")
    if send.status == STOPPED:
        pass
    elif nobody:
        notices.note(db, notices.NOT_SENT, send.id, nobody)
    elif send.status != "sent":
        stopped = f" {send.outcome_reason}" if send.outcome_reason else ""
        notices.note(db, notices.ERRORS, send.id,
                     f"{failed} of {everyone} mails failed or may not have arrived, "
                     f"{sent} went out.{stopped}")
    outcome = send.status
    audit.record(
        db, audit.SEND_FINISHED, actor_type=audit.ACTOR_SYSTEM, subject_type="send_instance",
        subject_id=send.id, brand_id=send.brand_id,
        detail={"send_instance_id": send.id, "outcome": outcome, "sent": sent, "failed": failed,
                "excluded": excluded} | ({"left": left} if outcome == STOPPED else {}),
    )
    logger.info("send %s finished: %s", send_instance_id, outcome)
    return outcome


def work_off(send_instance_id: int) -> None:
    """Work on one send until it is over, beside any worker doing the same. An
    error that stopped it is raised, once it has ended."""
    stopped_by = None
    with worker_session() as db:
        worker = Worker(db)
        while True:
            status = db.query(SendInstanceDB.status).filter(SendInstanceDB.id == send_instance_id).scalar()
            db.commit()
            if status not in WITH_WORKERS:
                break
            try:
                if not worker.work_once(only=send_instance_id):
                    time.sleep(0.05)
            except ConnectionLost:
                raise
            except Exception as error:
                stopped_by = stopped_by or error
    if stopped_by is not None:
        raise stopped_by
