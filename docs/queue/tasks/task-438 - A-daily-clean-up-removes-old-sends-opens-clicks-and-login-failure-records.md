---
id: TASK-438
title: A daily clean-up removes old sends, opens, clicks and login-failure records
status: To Do
assignee: []
created_date: '2026-12-25T16:39:37Z'
updated_date: '2026-12-27T18:28:36Z'
labels:
  - backend
milestone: m-2
dependencies: []
documentation:
  - ADR-209
type: feature
ordinal: 202280
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Decided 2026-12-25 (ADR-209, from task-136). Nothing is pruned today except login rate-limit counters, so records about people grow for ever; `integration_auth_failures` was deferred to this decision by task-33. The default is 24 months per kind of data, a suggestion that still goes to legal review.

Watch the unsubscribe links: a token is resolved through its delivery execution, send and brand (ADR-191, addendum 2026-10-09), so deleting an execution breaks the link in an email already sent. How long the lookup must outlive the record is not decided; the final-design pass has to put it to the user.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Each kind of record has its own period, 24 months unless the installation changes it
- [ ] #2 A daily run removes what is older than its period and records how much it removed
- [ ] #3 The unsubscribe link of an email whose delivery record was cleaned up still works
- [ ] #4 Consent proof kept under ADR-154 point 6 is not touched
- [ ] #5 Before sends are removed their totals (sent, delivered, clicks, unique clickers) are saved per variant and campaign, in the same step
- [ ] #6 The Results section shows the saved totals of a cleaned-up campaign and says that they are saved totals
- [ ] #7 The unsubscribe record holds only token, person, brand and channel, lasts as long as the person, and an installation can shorten it
- [ ] #8 An event is removed with its send even when it is recent, and the interest it produced stays
- [ ] #9 A setting that keeps events longer than their sends is refused with the reason
- [ ] #10 Saved campaign totals are right when events have a shorter period than their send, also over several clean-ups
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-26: this settles the length the description leaves open. The unsubscribe record is kept as long as the person is in the system, unless the company sets a shorter period. Totals are saved first, without clicks per link (ADR-209, ADR-191 and ADR-196, addenda of that day).

2026-12-26, decided with the user (Codex doc-48; ADR-209, addendum of that day): a recent click on an expired send is removed with it. The interest it produced (signal_contributions, event_id nullable) stays and fades as usual, and the saved totals include the click. Keeping an emptied send as a shell was offered and not chosen. A click arriving after its send is gone is not recorded.

2026-12-26, corrects the note above: a late click is not recorded as an engagement event, but today it would still be stored. An event that matches no delivery goes to provider_event_quarantine with its full payload (ingest_provider_event, backend/app/providers/service.py; ADR-129: not silently discarded), and that table has no period. For the final-design pass, to decide with the user: drop a late click, or keep the quarantine with a period of its own.

Also affected by removing the event with its send: the content record's usage list (content_usage, backend/app/content/service.py) and the category graph's event count, both of which join the interest to the event.

2026-12-26 (from task-127.2): delivery_executions.address_key holds an unsalted SHA-256 of the address a send went to, so that two people sharing one address get one mail. It is personal data on a row ADR-154 describes as holding internal ids only. It is needed until the send can no longer be retried. Cover it here: clear it when history is kept without the person, and with old sends.

2026-12-26 (from task-127.10): send_notices rows belong to a send and are deleted with it (cascade). They hold internal account ids of who was told, no recipient data.

2026-12-27, added with the user from Codex doc-51: a company that keeps clicks for 12 months and sends for 24 loses the clicks before the totals are saved, and adding up clickers from several clean-ups would count one person twice. One way is to save a send's totals before its first event is removed; clicks that arrive after that then need a rule. doc-48 covered the opposite order.
<!-- SECTION:NOTES:END -->
