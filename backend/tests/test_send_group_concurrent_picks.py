"""A concurrent global slot refresh must not duplicate content in an email."""

from app.content.db_models import ContentRecordDB
from app.database import SessionLocal
from app.decision.service import execute_decision_slot
from app.decision.strategies.base import StrategyResult
from app.decision.strategies.registry import get_strategy
from app.delivery.providers.mock import MockProvider
from tests import test_render_skip as fixtures
from tests import test_several_picks as picks


db = fixtures.db
world = fixtures.world
catalogue = picks.catalogue


def test_a_concurrent_global_refresh_does_not_repeat_an_earlier_slot(db, world, catalogue, monkeypatch):
    category, (best, earlier_pick, fallback) = catalogue([9, 7, 5])
    variant = world["variant"](slots=2)
    upper, lower = picks._slots(db, variant)
    upper.decision_strategy = "recipient_top_score"
    lower.decision_strategy = "top_score"
    picks._configure(db, upper, [category], 1)
    picks._configure(db, lower, [category], 1)
    lower_id = lower.id
    people = [world["person"](), world["person"]()]

    def personal_rank(self, *args, **kwargs):
        return [StrategyResult(earlier_pick, None, 1.0, "test")]

    monkeypatch.setattr(type(get_strategy("recipient_top_score")), "rank", personal_rank)
    # Send the first mail before preparing the second, even with batching available.
    monkeypatch.setattr(MockProvider, "batch_size", 1, raising=False)
    original_send = MockProvider.send
    sent = []

    def send(self, address, artifact):
        result = original_send(self, address, artifact)
        sent.append(result)
        if len(sent) == 1:
            with SessionLocal() as other:
                other.get(ContentRecordDB, best).status = "archived"
                other.commit()
                refreshed = execute_decision_slot(other, lower_id)
                assert refreshed.content_record_id == earlier_pick
        return result

    monkeypatch.setattr(MockProvider, "send", send)
    world["send"](variant, people)

    assert len(sent) == 2
    for person in people:
        first, second = [record for record, _ in picks._picked(picks._execution(db, person))]
        assert first == earlier_pick
        assert second in {best, fallback}
