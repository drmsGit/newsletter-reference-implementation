"""One call to the provider, and what follows from its answer (ADR-213 point 6, task-127.3).

The rule behind all of it: nobody is mailed twice. A call is repeated only when
the provider certainly accepted nobody, or when it recognises the repeat by its
key. Whoever may have been mailed and cannot be told is `uncertain`, and never
sent to again (task-318).
"""
import logging
import time
import uuid

from app.delivery.providers.base import BatchAnswer, BatchMail, BatchSending, DeliveryProvider, SendResult

logger = logging.getLogger(__name__)

#: **The most mails one call may take, for a company to change.** None: as many
#: as the provider accepts. After a person stops a send, each worker still
#: finishes the call it is in, and a crash leaves at most one call's people
#: uncertain; a smaller number makes both smaller and a large send slower.
MAILS_PER_CALL: int | None = None

#: Seconds before each repeat of a call that got no clear answer.
REPEAT_AFTER = (2, 5, 15)
#: Seconds one call waits in all while the provider says "too fast".
LONGEST_WAIT = 300
#: When it does not say for how long.
SHORT_WAIT = 1


def batch_size(provider: DeliveryProvider) -> int:
    if not isinstance(provider, BatchSending):
        return 1
    return min(provider.batch_size, MAILS_PER_CALL or provider.batch_size)


def hand_over(provider: DeliveryProvider, mails: list[BatchMail], stopping=None, halted=None) -> list[SendResult | None]:
    """An outcome for each mail, in order. None: not handed over, because the
    worker was asked to stop (`stopping`) or a person stopped the send
    (`halted`). The second still clears up a lost answer: otherwise a whole
    batch would be uncertain for nothing."""
    def either() -> bool:
        return bool((stopping is not None and stopping()) or (halted is not None and halted()))

    if not isinstance(provider, BatchSending):
        return one_by_one(provider, mails, either)

    # A new key for every hand-over: it only has to connect a call with its own
    # repeats. People in a later run are certainly not mailed yet.
    key = f"batch-{uuid.uuid4().hex}"
    repeats, waited = 0, 0
    while True:
        answer = provider.send_batch(mails, key)
        if answer.outcome == BatchAnswer.ANSWERED:
            missing = len(mails) - len(answer.results)
            return answer.results[:len(mails)] + [
                SendResult(success=False, uncertain=True, message="the provider's answer left this mail out")
                for _ in range(missing)]
        if answer.outcome == BatchAnswer.SLOW_DOWN:
            wait = _wait_for(answer.wait_seconds)
            if waited + wait <= LONGEST_WAIT:
                if _paused(wait, stopping if repeats else either):
                    waited += wait
                    continue
                if not repeats:
                    return [None] * len(mails)
        elif answer.outcome == BatchAnswer.UNCLEAR:
            repeats += 1
            if provider.repeat_is_safe and repeats <= len(REPEAT_AFTER) and _paused(REPEAT_AFTER[repeats - 1], stopping):
                logger.info("no clear answer for %d mails (%s), repeating the same call", len(mails), answer.message)
                continue
        elif answer.outcome == BatchAnswer.INVALID and not repeats:
            # Nobody was accepted because of one mail. Alone, only that one fails.
            if either():
                return [None] * len(mails)      # stopped during the call: no first mail either
            logger.warning("a batch of %d was refused (%s), sending it one by one", len(mails), answer.message)
            return one_by_one(provider, mails, either)
        # After a lost answer a refusal proves nothing: the first call may have
        # been accepted.
        return [SendResult(success=False, uncertain=repeats > 0, message=answer.message) for _ in mails]


def one_by_one(provider: DeliveryProvider, mails: list[BatchMail], stopping) -> list[SendResult | None]:
    results: list[SendResult | None] = []
    for mail in mails:
        if results and stopping is not None and stopping():
            break
        waited = 0
        while True:
            result = provider.send(mail.address, mail.artifact)
            if result.wait_seconds is None or waited + _wait_for(result.wait_seconds) > LONGEST_WAIT:
                break
            if not _paused(_wait_for(result.wait_seconds), stopping):
                result = None
                break
            waited += _wait_for(result.wait_seconds)
        results.append(result)
        if result is None:
            break
    return results + [None] * (len(mails) - len(results))


def _wait_for(seconds: float | None) -> float:
    return max(seconds or 0, SHORT_WAIT)


def _paused(seconds: float, stopping) -> bool:
    """Wait, a second at a time. False once the worker was asked to stop."""
    while seconds > 0:
        if stopping is not None and stopping():
            return False
        time.sleep(min(seconds, 1))
        seconds -= 1
    return True
