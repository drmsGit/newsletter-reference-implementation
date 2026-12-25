---
id: TASK-246
title: >-
  A consent event's free-text note has no defined content, and one path accepts
  anything a CRM sends
status: To Do
assignee: []
created_date: '2026-10-03T09:47:00Z'
updated_date: '2026-12-25T16:44:18Z'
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
- [ ] #2 The CRM sync input enforces that decision
- [x] #3 Whether and how notes are minimised on erasure is stated for task-136
- [ ] #4 The wording version a push visitor accepted is kept in a field of its own, and existing values are carried over
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-01: tier A (must be done by summer 2027) in docs/business/ROADMAP-2027.md; ordinal and milestone set from its timeline.

2026-12-13, the user's position (given in chat during task-347.2, recorded here, not yet worked through as a decision): whatever the consent note becomes is a work in progress until a legal approval before go-live; there are no lawyers yet. So any rule decided here is provisional and must be listed for legal review before real people's data is used.

2026-12-25, decided by the user: the note becomes a short reason code from the fixed list in ADR-208, and no free text (ADR-163 addendum 2026-12-25). Provisional until legal review. For task-136 and erasure: a code carries nothing personal, so it can stay in the minimised consent proof (ADR-154 point 6). What is left is the build, AC #2. Open for the final-design pass: notes already stored, and the internal notes create_recipient and the seed write. Shares its list with task-437.

2026-12-25, found while checking the records: backend/app/recipients/push.py stores the accepted soft-ask wording version only in this note, and ADR-205 requires keeping it. It has to move before the note is restricted, or the proof of push consent is lost.
<!-- SECTION:NOTES:END -->
