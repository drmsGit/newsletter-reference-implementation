---
id: TASK-127.1
title: 'Send engine: take the avoidable work out of the send loop'
status: Done
assignee: []
created_date: '2026-12-26 16:52'
updated_date: '2026-12-26 17:29'
labels:
  - backend
dependencies: []
documentation:
  - >-
    docs/architecture/ADR/ADR-213 — Large Sends Run in Portions Through a
    Worker.md
  - docs/architecture/interview-prep/Send Engine - final design pass.md
  - docs/how-to-choose-your-send-engine.md
parent_task_id: TASK-127
type: chore
ordinal: 200510
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The send loop as it stands does more per person than it has to; the measurement in task-127's notes shows it roughly doubles the time. Three things: every person costs two commits, after which SQLAlchemy reloads the records (about 25 statements a person); app/modules/registry.py looks at the module files on disk on each lookup; a slot that does not depend on the person is ranked again for each one (task-234, to be done with it). Useful on its own, before the worker exists. The commit before each provider call stays per person until the provider is called in batches (task-318).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The number of SQL statements per person is measured before and after, and is clearly lower
- [x] #2 A test shows the module files are not checked on disk for every person
- [x] #3 The rules of task-318, task-327 and ADR-183 still hold: the existing tests pass unchanged
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Final-design pass 2026-12-26. The send loop works in groups of 100 people; what cannot differ between them is looked up once per group instead of once per person.
1. app/delivery/service.py: records are no longer reloaded after every commit (expire_on_commit off for the loop, restored afterwards); everything is reloaded at the start of each group. **The execution row is still read fresh for every person**, because that read is what stops a second run from mailing someone twice.
2. app/decision/service.py (task-234): the ranking of a slot that does not depend on the person is reused within a group. Per group and not per send, so content withdrawn during a send still drops out. The delete of a person's own set commits only when there was one.
3. app/modules/registry.py and app/rendering/renderers/registry.py: the files on disk are checked once per group during a send, as before everywhere else.
4. app/rendering/service.py: a template is compiled once per distinct text, not once per person (found in the profile, not in the task). Keyed by the text, so an edited template is a new entry.
Not touched: the two commits per person (task-318; task-127.3 changes them), the consent check before each slot, what is recorded per person.
Governing: ADR-183, ADR-084, ADR-163 point 7, ADR-192, task-318, task-327. No Decision changes.
Tests first: statements per person; no disk check per person; withdrawn content drops out at the next group; an execution finished by another run is not mailed; the session behaves as before after a send, and after a failed one. Then deliberate breaks, the full suite, and time before and after on a scratch database.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Built 2026-12-26 as planned, with one difference: app/rendering/renderers/registry.py is not used in the send loop, so it stayed as it was.

Statements per person, one slot that ignores the person: 36 before, 17 after. Time per person on a scratch database with the demo (400 people, mock provider without delay, one process on the laptop, old and new alternating, two rounds each):
| | before | after |
|---|---|---|
| one personalised slot | 29 to 30 ms | 11 to 12 ms |
| one slot that is the same for everyone | 44 to 47 ms | 9 ms |
| no slot | 13 to 14 ms | 2.4 to 2.6 ms |

11 of the 12 new tests are about the send loop's lookups and freshness; 6 failed on the old code. 13 deliberate breaks, all caught; two survived at first and led to a stricter test for the fresh read per person and a new one for two slots. Full backend suite green in six parts, ruff clean, existing tests unchanged.

Left for task-127.8: about eight of the remaining statements ask for the same brand, profile and settings for every person with a personalised slot.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
The send works in groups of 100 people: records are no longer reloaded after every commit, a slot that ignores the person is ranked once per group, module files are checked once per group, templates are compiled once. Each person's own status is still read right before their mail. 2.5 to 5 times faster per person, not counting the provider.
<!-- SECTION:FINAL_SUMMARY:END -->
