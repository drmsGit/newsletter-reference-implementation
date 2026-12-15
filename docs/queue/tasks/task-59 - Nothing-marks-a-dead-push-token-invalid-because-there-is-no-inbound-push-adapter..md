---
id: TASK-59
title: >-
  Nothing marks a dead push token invalid, because there is no inbound push
  adapter.
status: To Do
assignee: []
created_date: '2026-09-27T13:56:00Z'
updated_date: '2026-12-15T12:49:00Z'
labels:
  - backend
  - after-golive
dependencies: []
priority: parked
type: feature
ordinal: 400100
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
🔴 **[Feature] — the half of the push channel that is genuinely missing, and it is not the provider.** **Nothing marks a dead push token invalid, because there is no inbound push adapter.** Checked 2026-09-18 after the user asked whether a push mock provider was missing. It is not: [[ADR-161 — Channel Execution Shapes]] point 2 requires a mock **per interface**, not per channel, and email and push share the *addressed* interface — so `MockProvider` declaring `channels = frozenset()` (every channel) is the complete answer, and `get_provider("mock", channel="push")` returns it.

  **What is absent is on the OTHER side of the provider boundary.** `app/providers/adapters/` holds one adapter, `resend.py`, which is inbound email feedback. [[ADR-163 — Per-Channel Consent and Addressability]] point 2 says "tokens expire and APNs reports dead ones, so **a status you can mark invalid beats a value you overwrite**" — and `AddressabilityDB.status` exists for exactly that. But nothing writes it for push, so a dead token stays `active` forever and the addressability stage keeps handing it to the provider on every send. The consequence is quiet: the send reports success, the notification goes nowhere, and the recipient looks reachable.

  **Needs a real vendor before it can be built or tested** — APNs/FCM credentials, which is also why the real outbound push adapter does not exist. Worth sequencing with that one, since both are the same vendor integration seen from two directions, and [[ADR-100 — Provider Layer as Send and Feedback Adapter]] treats send and feedback as one adapter concept for that reason. Source: found while answering the user's provider-structure question, 2026-09-18.
<!-- SECTION:DESCRIPTION:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Migrated 2026-09-27 from `docs/backlog.md` line 166, section "Features", position 12 in that section (top = do next). The description is the original entry, verbatim.

2026-10-11, the user: parked until there is a real push provider. Inbound push feedback cannot be built or tested against the mock alone.

2026-12-01: tier C (after the pilot's go-live, or only when a client asks or pays) in docs/business/ROADMAP-2027.md; ordinal moved to the new 4xxxxx range.

2026-12-15: a real push provider is now decided (Web Push, decision log 2026-12-13). The dead-subscription half is in task-427 (HTTP 404/410 marks the address expired), designed in task-426. Close this when task-427 lands, or narrow it to APNs/FCM.

2026-12-15: the Web Push half is built in task-427 — a push service's 404/410 marks that subscription expired in the send loop (ADR-205 point 5). What remains here is APNs and FCM: still no real provider, so nothing marks a dead app token. Stays parked until an app push provider exists.
<!-- SECTION:NOTES:END -->
