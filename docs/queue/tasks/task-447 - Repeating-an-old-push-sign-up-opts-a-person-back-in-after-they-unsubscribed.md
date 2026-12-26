---
id: TASK-447
title: Repeating an old push sign-up opts a person back in after they unsubscribed
status: To Do
assignee: []
created_date: '2026-12-26 12:13'
updated_date: '2026-12-26 12:15'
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
- [ ] #1 Repeating a push sign-up after an unsubscribe leaves the person unsubscribed
- [ ] #2 A sign-up whose click is later than the unsubscribe opts the person in again
- [ ] #3 Without a click time a first sign-up still works, and one after a refusal grants nothing
- [ ] #4 The answer tells the website that no consent was recorded
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-26, for the final-design pass: equal times (read strictly, the refusal stands), and whether the click time is stored with the consent event as part of the proof (ADR-205 point 7).
<!-- SECTION:NOTES:END -->
