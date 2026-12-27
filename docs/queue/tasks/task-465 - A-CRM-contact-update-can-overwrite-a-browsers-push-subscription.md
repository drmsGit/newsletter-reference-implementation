---
id: TASK-465
title: A CRM contact update can overwrite a browser's push subscription
status: To Do
assignee: []
created_date: '2026-12-27T18:28:32Z'
updated_date: '2026-12-27T18:28:49Z'
labels:
  - backend
dependencies: []
references:
  - backend/app/recipients/service.py
  - backend/app/recipients/push.py
documentation:
  - ADR-205
type: bug
ordinal: 106300
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Found by Codex (doc-55, architecture review of 2026-12-27). Found by reading the code at 19a3c0a5, not reproduced. Accepted as a bug by the user on 2026-12-27.

**The defect.** `POST /recipients` with channel `push` reaches `_upsert_address` (`backend/app/recipients/service.py:382-421`). It replaces the value of the person's first push row with the bare address and sets the row active. The browser's keys are lost, so the Web Push provider refuses to send to it. The time of the visitor's yes is lost too, so an older sign-up can take the browser back, which task-448 ruled out. A browser that had been turned off is marked active.

**How likely.** Only when a CRM sends push addresses through the contact call. Whether any does is unknown.

**Direction agreed with the user:** the contact call leaves browser subscriptions alone and names the address as ignored in its answer (`ignored_fields`), as it does for other fields it cannot use.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A contact update never changes a stored Web Push subscription: keys, time of the yes, holder and status stay
- [ ] #2 The answer names the address as ignored, and the rest of the update is applied
- [ ] #3 An older sign-up is still refused after such an update
<!-- AC:END -->
