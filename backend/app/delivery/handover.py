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


def hand_over(provider: DeliveryProvider, mails: list[BatchMail], stopping=None, halted=None,
              still=None, alone=None) -> list[SendResult | None]:
    """An outcome for each mail, in order. None: not handed over, because the
    worker was asked to stop (`stopping`), a person stopped the send (`halted`),
    or this mail may no longer go (`still(position)`, asked after a wait).
    `halted` still clears up a lost answer: otherwise a whole batch would be
    uncertain for nothing. So does `still`: the repeat has to be the same call.
    `alone(position, result)` hears of each mail of a refused batch, see below."""
    def either() -> bool:
        return bool((stopping is not None and stopping()) or (halted is not None and halted()))

    if not isinstance(provider, BatchSending):
        return one_by_one(provider, mails, either, still)

    # A new key for every hand-over: it only has to connect a call with its own
    # repeats. People in a later run are certainly not mailed yet.
    key = f"batch-{uuid.uuid4().hex}"
    repeats, waited = 0, 0
    # The positions of the mails still in the call.
    going, everyone = list(range(len(mails))), mails

    def in_place(results: list) -> list[SendResult | None]:
        given = dict(zip(going, results))
        return [given.get(position) for position in range(len(everyone))]

    while True:
        answer = provider.send_batch(mails, key)
        if answer.outcome == BatchAnswer.ANSWERED:
            missing = len(mails) - len(answer.results)
            return in_place(answer.results[:len(mails)] + [
                SendResult(success=False, uncertain=True, message="the provider's answer left this mail out")
                for _ in range(missing)])
        if answer.outcome == BatchAnswer.SLOW_DOWN:
            wait = _wait_for(answer.wait_seconds)
            if waited + wait <= LONGEST_WAIT:
                if _paused(wait, stopping if repeats else either):
                    waited += wait
                    if still is not None and not repeats:
                        left = [position for position in going if still(position)]
                        if not left:
                            return [None] * len(everyone)
                        if left != going:
                            # Another call, so not the key of the first.
                            going, mails, key = left, [everyone[i] for i in left], f"batch-{uuid.uuid4().hex}"
                    continue
                if not repeats:
                    return [None] * len(everyone)
        elif answer.outcome == BatchAnswer.UNCLEAR:
            repeats += 1
            if provider.repeat_is_safe and repeats <= len(REPEAT_AFTER) and _paused(REPEAT_AFTER[repeats - 1], stopping):
                logger.info("no clear answer for %d mails (%s), repeating the same call", len(mails), answer.message)
                continue
        elif answer.outcome == BatchAnswer.INVALID and not repeats:
            # Nobody was accepted because of one mail. Alone, only that one fails.
            if either():
                return [None] * len(everyone)   # stopped during the call: no first mail either
            logger.warning("a batch of %d was refused (%s), sending it one by one", len(mails), answer.message)
            return in_place(one_by_one(provider, mails, either, still and (lambda i: still(going[i])),
                                       alone and (lambda i, *result: alone(going[i], *result))))
        # After a lost answer a refusal proves nothing: the first call may have
        # been accepted.
        return in_place([SendResult(success=False, uncertain=repeats > 0, message=answer.message) for _ in mails])


def one_by_one(provider: DeliveryProvider, mails: list[BatchMail], stopping, still=None,
               alone=None) -> list[SendResult | None]:
    """`still(position)` is asked before every try. `alone(position)` is told
    right before a mail goes for the first time, and `alone(position, result)`
    once there is one, so that each can be saved before the next one goes."""
    results: list[SendResult | None] = []
    for position, mail in enumerate(mails):
        if results and stopping is not None and stopping():
            break
        waited, stopped, begun = 0, False, False
        while True:
            if still is not None and not still(position):
                result = None
                break
            if alone is not None and not begun:
                alone(position)
            begun = True
            result = provider.send(mail.address, mail.artifact)
            if result.wait_seconds is None or waited + _wait_for(result.wait_seconds) > LONGEST_WAIT:
                break
            if not _paused(_wait_for(result.wait_seconds), stopping):
                result, stopped = None, True
                break
            waited += _wait_for(result.wait_seconds)
        if alone is not None and result is not None:
            alone(position, result)
        results.append(result)
        if stopped:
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
