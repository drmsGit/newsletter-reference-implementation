---
id: TASK-127.3
title: >-
  Send engine: hand mails over in batches, and repeat a call only where that is
  safe
status: Done
assignee: []
created_date: '2026-12-26 16:52'
updated_date: '2026-12-27 10:24'
labels:
  - backend
dependencies:
  - TASK-127.2
documentation:
  - >-
    docs/architecture/ADR/ADR-213 — Large Sends Run in Portions Through a
    Worker.md
  - docs/architecture/interview-prep/Send Engine - final design pass.md
  - docs/how-to-choose-your-send-engine.md
parent_task_id: TASK-127
type: feature
ordinal: 200530
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
A separate interface for providers that take many mails per call, as ADR-161 point 1 rules out optional methods. The adapter states its batch size, its rate limit and whether a repeated call with the same unique key is safe. Resend implements it (100 a call, key kept for 24 hours) and so does the mock. No answer: the identical call is repeated a few times where safe; otherwise the batch's people become uncertain. A refusal because of the rate limit waits and tries again rather than failing. Never tested against the real provider here.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 A provider without batches still works, one mail at a time
- [x] #2 No answer, repeat safe: the identical call with the same key is repeated and nobody is mailed twice
- [x] #3 No answer, repeat not safe or still none: the whole batch is uncertain and never sent again
- [x] #4 A partial answer records each person's own outcome
- [x] #5 A rate-limit refusal is waited out
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Final-design pass 2026-12-27. Governing: ADR-213 point 6, ADR-161 (a separate interface), ADR-101. Decisions by the user the same day: no quota feature, only a note in the guide; the rest below proposed and shown to the user.

1. app/delivery/providers/base.py: a second interface, BatchSending, beside DeliveryProvider: batch_size, repeat_is_safe, send_batch(items, key). It answers either one result per mail, or one outcome for the whole call: refused as invalid, slow down (with the seconds to wait), quota used up, or no clear answer. The mock and Resend implement it; Web Push does not and stays one at a time.
2. app/delivery/providers/resend.py: POST /emails/batch, at most 100. The payload of one mail is built by one function used by both calls. 429 is told apart by its error name: rate limit = slow down, daily or monthly quota = quota used up. 409 "still running", 5xx and a lost connection = no clear answer. Fewer ids than mails: those without one are uncertain.
3. app/delivery/service.py, _deliver_claimed: split into preparing one person (unchanged: gate, slots, render, skips) and recording one outcome (unchanged). Between them, prepared mails are collected up to the batch size, marked "sending" together, committed, and handed over. At the end of a portion the rest goes out as a smaller batch. Stopping drops prepared mails that were not marked; those people stay open for the next worker.
4. A new small module app/delivery/handover.py holds the rules for one call:
   - no clear answer, repeat safe: the identical payload with the same key, up to 3 more times with short pauses; then uncertain. Repeat not safe: uncertain at once.
   - refused as invalid: nobody was accepted, so these mails go out one at a time with their own keys, and only the bad one fails.
   - slow down: wait as long as the provider says and repeat; after 5 minutes in all the batch fails (nobody was accepted, so starting again is safe).
   - quota used up: failed at once, no waiting. The existing alert "finished with errors" goes out and starting the send again mails only those missing.
5. The key of a batch comes from the executions in it. A later run can group people differently: it only holds people who were certainly not accepted, so the old key is not needed for them.
6. Fan-out channels (several addresses per person) stay one at a time.

Not touched: portions, queue and locks, consent check, picks, rendering, delivery record, test sends, system mail. A highest speed shared by the workers is task-127.6.
Could break: the as-sent record of a person (must stay byte for byte), the per-person commit (one commit per batch now), the reading of a changed module between groups. Unverified: Resend's real behaviour; tests use its documented answers only.
Checks: tests first, deliberate breaks, full suite in parts and in one database, speed before and after with the mock, a real app run on scratch data.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Settle these before writing code (found while writing ADR-213, 2026-12-26):
1. How many people are marked "sending" at once. Suggested: only the batch being handed over, never the whole portion, and one person where the provider takes one mail per call. Otherwise a crash makes people uncertain who were never handed over.
2. Today's unique key is per person; a batch call needs one per call. A later run that puts people into a different batch gets no protection from the old key.

2026-12-27, decided by the user: no count of the provider's allowance and no warning before a send. Companies know their contract, extra mails cost little, and Resend tells only the used number. Can be built when several companies ask, the way the monthly AI token limit works. The guide says what the providers do and names that model.

Built 2026-12-27. Differs from the plan: the key of a batch is new for every hand-over instead of made from its executions; it only has to connect a call with its own repeats. A server error on a single mail through Resend counts as uncertain now, because a later batch does not carry the person's key.

Verified: tests before code; 33 deliberate breaks, 29 caught in the first round, three got tests, one line was redundant and removed; full suite in parts and in one database; as-sent records compared between single mails and batches. Real worker and real Resend adapter against a local stand-in server built from the documentation (lost answer, too fast, one bad mail): 700 people, 699 mailed exactly once, the bad address failed. Speed with the mock: 1.85 ms per person instead of 2.32; with a provider that takes 50 ms to answer, 2.5 instead of 72. Not tried with the real provider.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Mails go to the provider in batches where its adapter implements BatchSending (Resend 100, mock), one at a time elsewhere. A call is repeated only where nobody can be mailed twice; one bad mail no longer stops the others; too fast is waited out; a used-up allowance fails at once. Only the batch being handed over can become uncertain. Rules in backend/app/delivery/handover.py; ADR-213, addendum 2026-12-27; guides updated.
<!-- SECTION:FINAL_SUMMARY:END -->
