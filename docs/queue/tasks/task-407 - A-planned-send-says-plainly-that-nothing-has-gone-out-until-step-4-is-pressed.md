---
id: TASK-407
title: A planned send says plainly that nothing has gone out until step 4 is pressed
status: To Do
assignee: []
created_date: '2026-11-26T12:39:21Z'
updated_date: '2026-12-01T14:10:25Z'
labels:
  - frontend
  - nice-2027
dependencies: []
type: feature
ordinal: 220000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Surfaced 2026-11-26 in the rehearsal for the pilot demo of 2026-12-01 (docs/business/DEMO-2026-12-01.md, section 3). The user planned a mock send to the Pilot-Demo audience to make the decision engine pick content for one recipient, saw no picks, and took it for a decision that found nothing. The send had only been planned: `send_instances` row 7 had status `draft`, its delivery execution 803 status `created`, and `decision_resolutions` held nothing for the recipient. The decision runs per recipient only when the send fires (`execute_decision_slot` in `send_send_instance`, backend/app/delivery/service.py:1384), and Preview and Send a test only read the picks a fired send stored (`latest_pick_set`, backend/app/decision/sets.py:40). The user's words: "It wasn't very clear that i had to press another button."

**Why it is easy to miss.** The send screen (frontend/src/screens/SendVariant.tsx) is four numbered steps. After "Plan the send" (line 393) the page shows step 4, "4. Send" (line 441), with a sentence "Goes to N recipient(s) as of now, through …" and the button; for a mock provider the button reads only "Send to N" (line 465-467), while a real one says "Send real email to N person/people". Nothing on the page says that planning sent nothing and decided nothing, and the list in column 2 is headed "Planned and not sent yet" (line 138) only in the side list. An operator who planned once reads the plan as the send, and a mock send, where no inbox ever shows the difference, makes it easiest of all to stop there.

**Why it matters beyond the demo.** The same two steps hold for a real send: a manager who stops after planning believes a newsletter went out that never did, and nothing tells them otherwise until the results stay empty. A send that was planned and forgotten also keeps its frozen snapshot, so firing it days later sends the content as it was then.

Not a duplicate: task-396 tells a campaign's status from its delivery's status, task-395 shows the send time's timezone; neither is about the step between planning and firing.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 After planning, the send screen states in words that nothing has been sent and no decision has run yet, next to the step-4 button
- [ ] #2 The step-4 button names what happens for every provider, a mock send included (it is no longer only 'Send to N')
- [ ] #3 A component test covers the planned-not-fired state for a mock and for a real provider
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-01: tier B (nice to have, along the way) in docs/business/ROADMAP-2027.md; ordinal moved to the 22xxxx range.
<!-- SECTION:NOTES:END -->
