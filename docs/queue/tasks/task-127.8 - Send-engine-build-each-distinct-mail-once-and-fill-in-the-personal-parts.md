---
id: TASK-127.8
title: 'Send engine: build each distinct mail once and fill in the personal parts'
status: To Do
assignee: []
created_date: '2026-12-26 17:22'
labels:
  - backend
dependencies:
  - TASK-127.1
documentation:
  - docs/how-to-choose-your-send-engine.md
parent_task_id: TASK-127
type: feature
ordinal: 200515
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The user's idea, 2026-12-26: a million people do not mean a million different mails. How many there are depends on the slot combinations (task-125: with 50 candidates a slot, 1 slot 50, 2 slots 2,500, 3 slots 125,000). Today every person's mail is rendered and its CSS inlined from scratch. Inside a group or portion: choose the content for everyone, put people with the same choice together, build each version once, fill in the personal entries (ADR-199) and the unsubscribe link, and keep versions for the next groups up to a limit. Not grouped over the whole audience beforehand: that would delay the first mail and make the choices older. Reasoning in task-127's notes of the same day. Also lets a provider that takes one template per call carry personalised mails in batches (task-127.3).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A mail filled in from a shared version is byte for byte the mail built the old way, for every module, with and without personal entries
- [ ] #2 Personal values are escaped and kept out of tags and links as today, and a person whose entry is missing is still skipped
- [ ] #3 A stored delivery still rebuilds to its hash (ADR-183)
- [ ] #4 The number of mails built follows the versions, not the people, and memory for kept versions has a limit
- [ ] #5 The time per person is measured before and after
<!-- AC:END -->
