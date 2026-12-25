---
id: TASK-430
title: >-
  A push-only visitor has no email: the CRM contract's find-or-create needs an
  email-less create that is safe to repeat
status: To Do
assignee: []
created_date: '2026-12-15T10:19:47Z'
updated_date: '2026-12-25T16:40:03Z'
labels:
  - backend
  - docs
milestone: m-3
dependencies: []
type: decision
ordinal: 203050
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
**Why this exists.** [[ADR-205 — Web Push Is the First Push Provider, Taken In Server to Server and Expired Per Address]] (accepted 2026-12-15) point 1 says a Web Push subscription from a visitor the platform does not know is handled by asking the CRM to find or create the person through the CRM adapter and its outbox. The subscription is held until the CRM's id comes back through the sync. A visitor who only allows notifications has given no email address, though. The CRM contract does not cover a person without one:
- [[ADR-202 — The CRM Sits Behind an Adapter Contract, Called Through an Outbox]] contract item a is "Find or create a person by email" (ADR-202 line 77), and its final-design list repeats "find-or-create by email, case-insensitive, without creating duplicates" (line 144);
- the outbox's repeat safety is keyed on the email: "finding or creating a person is keyed on the email" (lines 123-124). A create with no email has no natural key, so a retried outbox call could create the same visitor twice;
- the minimum CRM an installation needs, listed in the decision log (`docs/playbook-strategy.md` §5, entry "2026-12-13 — Every installation needs a CRM", point 1), names "find or create by email" and nothing for an email-less contact.
ADR-205's Negative section names this gap and says ADR-202 likely needs an addendum. Until then, task-428 can build the known-person path: a subscription that names a person the website already knows by email or CRM id attaches to that recipient. Push for visitors the platform does not know waits on this decision.

**What has to be decided:**
- what the email-less create is keyed on, so that a retry stays safe. One candidate is a platform-minted id carried on the outbox entry and stored on the CRM contact, which a repeat call finds before it creates;
- whether this becomes contract item a's sibling, a dated addendum to ADR-202 (since ADR-202 is Accepted, never a rewrite of its Decision), and whether the minimum-CRM list in the decision log gains a line;
- what happens on an installation whose CRM cannot hold a contact without an email. ADR-205 says it can still take subscriptions from known people; the setup check should say so plainly;
- what happens when an email-less push contact later signs up by email, with the CRM merging the two. ADR-167 point 4 already says reconnecting to a known contact is the source system's job, and the platform does no identity resolution.

**To check against the own install:** whether self-hosted Twenty (the first real CRM adapter, decision log 2026-12-13 point 2) can create and later find a person with no email, by a custom field, through its API with a machine key.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 A dated addendum to ADR-202 states how a person without an email is created in the CRM and what key keeps a repeated call from creating a duplicate
- [ ] #2 Self-hosted Twenty is checked for creating and finding an email-less contact through its API, and the result is recorded in the task notes
- [x] #3 The minimum-CRM list in the decision log says whether an email-less contact is required, or that push from unknown visitors needs it
- [x] #4 The behaviour on a CRM that cannot hold an email-less contact is stated: subscriptions from known people only, said plainly at setup
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-25, decided by the user: a random ID made by the platform, carried on the outbox entry and stored on the CRM contact; an optional part of the contract (ADR-202 addendum 2026-12-25; decision log of the same day, point 4). AC #2 is what keeps this open: self-hosted Twenty has not been checked for it.
<!-- SECTION:NOTES:END -->
