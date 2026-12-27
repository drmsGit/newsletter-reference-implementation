"""A send uses its own checked fallback even if another run clears it (ADR-084)."""
from app.database import SessionLocal
from app.decision import service as decision
from app.decision.strategies.base import StrategyResult
from app.decision.strategies.registry import get_strategy
from tests import test_render_skip as fixtures
from tests import test_several_picks as picks

db, world, catalogue = fixtures.db, fixtures.world, picks.catalogue


def test_a_concurrent_send_cannot_remove_the_fallback_already_chosen_for_this_mail(db, world, catalogue, monkeypatch):
    category, (earlier, fallback, _) = catalogue([9, 7, 5])
    variant = world["variant"](slots=2)
    upper, lower = picks._slots(db, variant)
    upper.decision_strategy = "recipient_top_score"
    lower.decision_strategy = "top_score"
    picks._configure(db, upper, [category], 1)
    picks._configure(db, lower, [category], 1)
    person = world["person"]()
    lower_id, person_id = lower.id, person.id
    another_send_selected = []
    real_store = decision._store
    monkeypatch.setattr(type(get_strategy("recipient_top_score")), "rank",
                        lambda *_, **__: [StrategyResult(earlier, None, 1.0, "test")])

    def store(session, slot, owner, results):
        saved = real_store(session, slot, owner, results)
        if slot.id == lower_id and owner == person_id and not another_send_selected:
            assert saved.content_record_id == fallback
            with SessionLocal() as other:
                # The other mail already has the fallback, so it can use the
                # shared pick. Its usual cleanup removes this person's override.
                selected = decision.execute_decision_slot(
                    other, lower_id, person_id, exclude=frozenset({fallback}),
                )
                another_send_selected.append(selected.content_record_id)
        return saved

    monkeypatch.setattr(decision, "_store", store)
    world["send"](variant, [person])

    assert another_send_selected == [earlier]
    assert [record for record, _ in picks._picked(picks._execution(db, person))] == [earlier, fallback]
