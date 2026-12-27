"""A stopped send starts no fallback call after a rejected batch (ADR-213)."""
from threading import Event

from app.delivery import handover
from app.delivery.providers.base import BatchAnswer
from tests.test_batch_handover import Provider, _mails


def test_a_stop_during_a_rejected_batch_prevents_the_first_single_send():
    stopped = Event()

    class RejectsAfterStop(Provider):
        def send_batch(self, mails, key):
            answer = super().send_batch(mails, key)
            stopped.set()
            return answer

    provider = RejectsAfterStop(BatchAnswer(outcome=BatchAnswer.INVALID))
    results = handover.hand_over(provider, _mails(2), halted=stopped.is_set)

    assert len(provider.batches) == 1
    assert provider.singles == []
    assert results == [None, None]
