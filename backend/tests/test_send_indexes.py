"""The tables a send fills have no index that a wider one covers (task-127.7).

Their statistics are out of date while they grow. PostgreSQL then expects one row
from either index and may take the narrow one, which reads everything the send has
written so far, for every person: a send to 100,000 took three times as long.
"""
import pytest
from sqlalchemy import event, text

from app.campaigns.db_models import DecisionResolutionDB
from app.database import engine
from app.decision.sets import set_of
from tests.test_send_queue import db  # noqa: F401


@pytest.mark.parametrize("table", ["decision_resolutions", "delivery_executions", "send_portions", "send_notices"])
def test_no_index_is_covered_by_a_wider_one(db, table):  # noqa: F811
    covered = db.execute(text(
        "SELECT a.indexrelid::regclass::text, b.indexrelid::regclass::text FROM pg_index a "
        "JOIN pg_index b ON b.indrelid = a.indrelid AND b.indkey::text LIKE a.indkey::text || ' %' "
        "WHERE a.indrelid = CAST(:t AS regclass) AND NOT a.indisunique AND a.indpred IS NULL AND b.indpred IS NULL"),
        {"t": table}).all()
    assert covered == []


@pytest.mark.parametrize("recipient_id, said", [(7, "recipient_id = "), (None, "recipient_id IS NULL")])
def test_a_set_of_picks_is_looked_up_by_its_person_too(db, recipient_id, said):  # noqa: F811
    """By slot and set alone, PostgreSQL could again read the whole slot."""
    asked = []

    def note(_connection, _cursor, statement, *_):
        asked.append(statement)
    event.listen(engine, "before_cursor_execute", note)
    try:
        set_of(db, DecisionResolutionDB(decision_slot_id=1, recipient_id=recipient_id, pick_set="x"))
    finally:
        event.remove(engine, "before_cursor_execute", note)
    [statement] = asked
    assert said in statement
