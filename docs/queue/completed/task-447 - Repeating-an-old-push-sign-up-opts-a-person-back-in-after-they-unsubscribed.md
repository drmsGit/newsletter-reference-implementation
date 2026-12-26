---
id: TASK-447
title: Repeating an old push sign-up opts a person back in after they unsubscribed
status: Done
assignee:
  - '@claude'
created_date: '2026-12-26 12:13'
updated_date: '2026-12-26 12:41'
labels:
  - backend
dependencies: []
type: bug
ordinal: 100050
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Found by Codex (doc-47, review of [[ADR-208 — A Pause Is an Event on the Person, With a Reason Code]]) and reproduced on 2026-12-26 in the test database.

**The defect.** A website's backend hands a push subscription to `POST /recipients/push-subscriptions`. The person later unsubscribes from push. When the website sends the same request again, because the reply was lost or the browser's keys were refreshed, `subscribe` (`backend/app/recipients/push.py`) finds that the latest consent is not `opted_in` and writes a new grant. The refusal is gone and nobody chose that. `PushSubscribeRequest` (`backend/app/recipients/models.py`) carries nothing that tells a retry from a new choice.

**The fix, decided by the user on 2026-12-26:** the time of the visitor's click proves a fresh opt-in. The website sends when the person accepted the soft ask, and the same time again on a retry.

- Later than the person's last refusal: a new grant.
- Earlier, or no time sent: the refusal stands. A person who never refused can still sign up without a time.
- A time in the future is refused as an error. How much clock difference is tolerated is for the build.
- The browser's address and keys are updated all the same.
- It applies to every refusal of push for that brand, not only to a company-wide one (task-437).

The rule is recorded in ADR-205's addendum of 2026-12-26. The website's side belongs to the own website and to the guide (task-413).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Repeating a push sign-up after an unsubscribe leaves the person unsubscribed
- [x] #2 A sign-up whose click is later than the unsubscribe opts the person in again
- [x] #3 Without a click time a first sign-up still works, and one after a refusal grants nothing
- [x] #4 The answer tells the website that no consent was recorded
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Proposed 2026-12-26, waiting for the user's approval; no code changed yet.
1. PushSubscribeRequest gets an optional accepted_at (a time with a time zone). PushSubscriptionResult gets consent_status, so the website can tell 'already opted in' from 'the refusal stands'.
2. subscribe() in backend/app/recipients/push.py: when the latest push consent is not a grant, look up the last opted_out event of that brand, channel and purpose. None: grant. One: grant only if accepted_at is later. Equal or missing: the refusal stands. The address and keys are stored either way.
3. More than one minute in the future, or no time zone: 422, nothing stored.
4. The accepted time goes into the consent event's note beside the wording. No migration.
5. Tests first, in backend/tests/test_push_intake.py. test_a_withdrawn_push_consent_is_granted_again_on_subscribe expects today's behaviour and changes.
6. Regenerate frontend/src/api/schema.d.ts; update docs/implementation/WebPush.md and docs/architecture/Code/recipients.md.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-26, for the final-design pass: equal times (read strictly, the refusal stands), and whether the click time is stored with the consent event as part of the proof (ADR-205 point 7).

2026-12-26: approved by the user as planned, and built. Decided with it: the same moment counts as not later; one minute of clock difference is tolerated; the time is kept in the event's note; consent_status in the answer. latest_consent_event in backend/app/recipients/consent.py got a status filter, which the plan did not name.
"Last refusal" is the latest opted_out event, not the latest event: a pending written after an opt-out does not lift it.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
A repeated push sign-up no longer undoes an unsubscribe. After an opt-out, a grant needs accepted_at later than it (ADR-205 addendum 2026-12-26). Verified: six new cases failed on the old code and pass now; eleven deliberate breaks of the code are each caught; the full backend suite, ruff and the client type check pass. The client types are regenerated.
<!-- SECTION:FINAL_SUMMARY:END -->
