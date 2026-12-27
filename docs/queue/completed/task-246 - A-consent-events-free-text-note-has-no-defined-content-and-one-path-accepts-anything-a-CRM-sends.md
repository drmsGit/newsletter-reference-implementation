---
id: TASK-246
title: >-
  A consent event's free-text note has no defined content, and one path accepts
  anything a CRM sends
status: Done
assignee:
  - '@claude'
created_date: '2026-10-03T09:47:00Z'
updated_date: '2026-12-27 15:17'
labels:
  - backend
milestone: m-1
dependencies: []
type: feature
ordinal: 201400
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
**[Decision, data protection]** Found 2026-10-03 during task-208's response-model sweep. `ConsentEventDB.note` (`backend/app/recipients/db_models.py:67`, `String`, no length limit) is not exposed by any response (`RecipientConsentEvent`, `backend/app/recipients/models.py`, drops it), and the user asked what it was meant to hold. **Nothing specifies it**: no ADR defines its content. ADR-163 only notes in passing (line 153) that the CRM sync payload carries one.

What writes it today:
- provider suppression (`suppress_recipient`, `backend/app/recipients/service.py:39-79`): the event type, e.g. 'bounced'. Not personal.
- `create_recipient` (`service.py:264`): 'set via create_recipient for external_id=…'. An internal identifier.
- the seed: 'seed_demo_data.py'.
- **the CRM consent sync** (`backend/app/recipients/router.py:187`, `ConsentSyncRequest.note`): whatever free text the calling system sends, unbounded. This is the path that can carry personal data ('customer phoned, asked to stop, …').

Why it matters: a consent record is a compliance record (ADR-154 keeps proof of consent through erasure in minimised form), and free text can't be minimised by rule. Erasure is unbuilt (`backend/app/privacy/` is empty; task-136), so such a note would never be cleared. The user's direction (2026-10-03): don't expose it on screens; decide what it is first.

Options to weigh, not decided: drop the field from the CRM input; replace it with a short reason code (the same move task-225 proposes for override reasons); or keep it bounded and make it part of task-136's erasure scope.

Related: task-136 (retention and erasure), task-225 (override reason as a code), ADR-154, ADR-163.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 What a consent note may contain is decided and recorded (ADR or ADR-163/154 addendum via the adr-author agent)
- [x] #2 The CRM sync input enforces that decision
- [x] #3 Whether and how notes are minimised on erasure is stated for task-136
- [x] #4 The wording version a push visitor accepted is kept in a field of its own, and existing values are carried over
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Proposed 2026-12-27, waiting for the user's yes.
1. consent_events: note becomes reason (one of the ADR-208 codes, only on an opt-out), and a new wording field keeps the soft-ask version a push visitor accepted, plus the time they accepted it.
2. Each writer sets its code: a hard bounce is bounced, a complaint is complained, the unsubscribe link is unsubscribed; an opt-in has none. create_recipient, the seed and the demo write no text any more.
3. The CRM sync takes reason instead of note. An unknown one never blocks the consent: it is stored as other and named in the answer (open question to the user).
4. consent_sync_logs holds a second copy of the same free text: the field goes, from the table and from the API.
5. Migration 0058: carries the push wording and time over, turns provider notes into codes, drops all other text.
6. Not touched: pauses (task-437), the screens. Governing: ADR-163 addendum 2026-12-25, ADR-208 point 3, ADR-205 point 7, ADR-154 point 6.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-01: tier A (must be done by summer 2027) in docs/business/ROADMAP-2027.md; ordinal and milestone set from its timeline.

2026-12-13, the user's position (given in chat during task-347.2, recorded here, not yet worked through as a decision): whatever the consent note becomes is a work in progress until a legal approval before go-live; there are no lawyers yet. So any rule decided here is provisional and must be listed for legal review before real people's data is used.

2026-12-25, decided by the user: the note becomes a short reason code from the fixed list in ADR-208, and no free text (ADR-163 addendum 2026-12-25). Provisional until legal review. For task-136 and erasure: a code carries nothing personal, so it can stay in the minimised consent proof (ADR-154 point 6). What is left is the build, AC #2. Open for the final-design pass: notes already stored, and the internal notes create_recipient and the seed write. Shares its list with task-437.

2026-12-25, found while checking the records: backend/app/recipients/push.py stores the accepted soft-ask wording version only in this note, and ADR-205 requires keeping it. It has to move before the note is restricted, or the proof of push consent is lost.

2026-12-27, final-design pass, by reading: the description misses a second copy. sync_consent_from_crm writes the same note into consent_sync_logs (backend/app/recipients/service.py), and GET /recipients/consent/sync-log returns it. Also seen and not part of this task: ConsentSyncRequest.source is free text too, and nothing stops a caller from sending source=provider, which the platform reads as a provider suppression (ADR-195).

2026-12-27, built with the user's yes: an unknown reason is stored as other and never stops an opt-out. The fields are reason, wording and wording_accepted_at; note is gone from consent_events and consent_sync_logs (migration 0058, which deletes all other text for good). An old note field in a CRM call is ignored and named in the answer. The source finding is its own task now. Tried on a throwaway copy of the development database; not applied to the real one.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
A consent event carries a code from ADR-208's list and no free text, only on opt-outs. The push wording and its time have fields of their own, carried over from the old notes. Recorded in ADR-163's addendum of 2026-12-27. Verified: full suite in six parts and in one database, client tests, eleven of twelve deliberate breaks caught and the twelfth without effect, migrations tried on a copy of the development database.
<!-- SECTION:FINAL_SUMMARY:END -->
