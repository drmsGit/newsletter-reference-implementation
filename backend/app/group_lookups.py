"""What is the same for everyone, asked once per group of people (task-127.9).

A send works through people in groups (`SEND_GROUP`, app/delivery/service.py).
Inside one, `remembered` keeps an answer until the next group begins: the
sending brand, a slot's candidates, a setting, the content of a pick. Anywhere
else it asks every time, so a page or an API call never sees an old answer.

**Never for anything that belongs to one person**: their consent, status,
interests or address are read for them. And only for answers a group may be
late with: a change made during a send counts from the next group.

Kept on the database session (`Session.info`), so nothing but the send that
opened it can read it, and a strategy a company adds gets the benefit without
taking a new argument.
"""
from collections.abc import Callable, Hashable
from contextlib import contextmanager
from typing import Any

from sqlalchemy.orm import Session

_NAME = "group_lookups"


def _kept(db: Session) -> dict | None:
    return db.info.get(_NAME) if db is not None else None


@contextmanager
def group_lookups(db: Session):
    """Switched on for a send, and off again however it ends."""
    db.info[_NAME] = {}
    try:
        yield
    finally:
        db.info.pop(_NAME, None)


def begin_group(db: Session) -> None:
    """Forget everything: a new group, or an answer that proved outdated."""
    kept = _kept(db)
    if kept is not None:
        kept.clear()


def remembered(db: Session, key: Hashable, load: Callable[[], Any]) -> Any:
    """`load()`, or what it answered before in this group. Whoever gets the
    answer must not change it."""
    kept = _kept(db)
    if kept is None:
        return load()
    if key not in kept:
        kept[key] = load()
    return kept[key]
