"""One highest speed for all sends and workers (ADR-213, task-127.6).

The company sets it in Settings, in mails per hour. One row in the database says
when mails were last handed over and how many. A worker locks it before every
call: if those mails' share of the time has passed, it is its turn, otherwise it
waits. The speed is read anew at every look, so a change counts at once.

Without a speed none of this happens; the provider's own limit is followed as
its answers say (`handover.py`).
"""
import time

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.settings.service import get_send_speed

#: Calls a minute at a low speed. 100 mails a minute go out as ten every six
#: seconds, so that little more leaves after a person stops the send.
STEPS_A_MINUTE = 10
#: Seconds after which a worker hands a portion back, when there is a speed.
#: Sends take turns by portion, so none may wait until 500 people went out
#: slowly. Also how long a check of consent counts, with or without a speed:
#: after a longer wait it is made again before the call (task-461).
LONGEST_TURN = 60


def step(speed: int) -> int:
    """How many mails one call takes at most at this speed."""
    return max(1, speed // 60 // STEPS_A_MINUTE)


#: What waiting for a turn ended with.
TURN, GIVEN_UP, OTHER_SPEED = "turn", "given up", "other speed"


def wait_for_turn(db: Session, mails: int, speed: int | None, given_up) -> str:
    """Wait until `mails` may be handed over: TURN. Or GIVEN_UP once `given_up`
    says so, or OTHER_SPEED when it is no longer `speed`, for which the caller
    chose how many. Nothing is held open while it waits, so what the caller
    changed is saved."""
    while True:
        if get_send_speed(db) != speed:
            db.commit()
            return OTHER_SPEED
        seconds = _seconds_left(db, mails, speed) if speed else 0
        db.commit()
        if seconds <= 0:
            return TURN
        time.sleep(min(seconds, 1))
        if given_up():
            return GIVEN_UP


def _seconds_left(db: Session, mails: int, speed: int) -> float:
    """0 when it is this call's turn, which is then taken."""
    db.execute(text("INSERT INTO send_pace (id, mails) VALUES (1, 0) ON CONFLICT (id) DO NOTHING"))
    # The database's clock, the same for every worker.
    since, before = db.execute(text(
        "SELECT extract(epoch FROM clock_timestamp() - handed_over_at), mails FROM send_pace "
        "WHERE id = 1 FOR UPDATE")).one()
    if since is not None and since >= 0:        # below 0: the clock was set back
        left = before * 3600 / speed - float(since)
        if left > 0:
            return left
    db.execute(text("UPDATE send_pace SET handed_over_at = clock_timestamp(), mails = :mails WHERE id = 1"),
               {"mails": mails})
    return 0
