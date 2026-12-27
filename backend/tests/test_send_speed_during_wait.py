"""A lower speed applies to a batch that was still waiting (ADR-213)."""
from types import SimpleNamespace

from sqlalchemy import text

from app.database import SessionLocal
from app.delivery import pace
from app.delivery import service as delivery
from app.settings import service as settings
from tests import test_send_speed as speed

db, world, planned = speed.db, speed.world, speed.planned
as_it_was, calls = speed.as_it_was, speed.calls


def test_a_waiting_batch_is_split_when_the_speed_drops(db, world, planned, calls, monkeypatch):
    settings.save_send_speed(db, 1200)
    db.execute(text("INSERT INTO send_pace (id, handed_over_at, mails) VALUES (1, clock_timestamp(), 600)"))
    db.commit()
    send, _, _ = planned(2)

    def advance_to_the_next_turn(_seconds):
        with SessionLocal() as other:
            if settings.get_send_speed(other) != 60:
                settings.save_send_speed(other, 60)
            other.execute(text("UPDATE send_pace SET handed_over_at = clock_timestamp() - interval '1 day'"))
            other.commit()

    monkeypatch.setattr(pace, "time", SimpleNamespace(sleep=advance_to_the_next_turn))
    delivery.send_send_instance(db, send.id, brand_id=send.brand_id)

    assert speed._statuses(db, send) == ["sent", "sent"]
    assert [count for _, count in calls] == [1, 1]
