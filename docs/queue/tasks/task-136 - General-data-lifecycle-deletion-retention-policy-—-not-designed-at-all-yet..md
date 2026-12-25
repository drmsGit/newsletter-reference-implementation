---
id: TASK-136
title: >-
  General data lifecycle / deletion & retention policy — not designed at all
  yet.
status: Done
assignee: []
created_date: '2026-09-27T13:57:00Z'
updated_date: '2026-12-25T16:42:23Z'
labels:
  - backend
milestone: m-1
dependencies: []
type: decision
ordinal: 201100
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
📋 **General data lifecycle / deletion & retention policy — not designed at all yet.** Confirmed during the interview review: the project has no deletion/cleanup story anywhere. Two concrete instances found so far, both symptoms of the same missing policy:
  - **Category/content record deletion vs. archival.** Categories accumulate historical value via preference/engagement scoring (`ContentCategoryAssignmentDB.score`, `RecipientPreferenceDB`) — hard-deleting a category breaks the ability to interpret that historical data (what a past engagement signal even meant). Leaning toward: never hard-delete a category/content record that has any historical usage — **archive** instead. An archived category stops contributing to *new* preference scoring; existing preference influence from it decays naturally over time (same mechanism as the not-yet-built Phase 3C signal decay, [[ADR-112 — Signals Use Time-Based Decay]]) rather than being force-zeroed. Only once a category is fully unused *and* decayed out would actual deletion become safe to consider.
  - **Snapshot lifecycle.** No uniqueness/idempotency key on snapshot creation means unbounded accumulation of near-duplicate snapshots per variant/recipient — consistent with "immutable append-only history" (ADR-061) but with no TTL, retention rule, or delete endpoint at all.

  Needs a dedicated ADR (none exists today) covering deletion/retention policy generally — likely also relevant to other accumulating tables (engagement events, decision resolutions, preference logs) once they're examined the same way. Tightly coupled to the Phase 3C signal layer design already flagged as open in `docs/playbook-strategy.md` §7. Source: [[Interview Prep - Content, Campaigns, Audience]] → Content Q6 (addendum); [[Interview Prep - Snapshots, Rendering, Email Modules]] → Snapshots Q6.
<!-- SECTION:DESCRIPTION:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Migrated 2026-09-27 from `docs/backlog.md` line 489, section "Needs ADR", position 20 in that section (top = do next). The description is the original entry, verbatim.

2026-10-01, from task-33: integration_auth_failures needs a retention period, and nothing prunes it. Deferred here by the user's decision because ADR-153 leaves the audit/evidence retention question to this item. Urgency is low: since task-33 the table grows linearly in time and in the number of sources (one row per real credential plus one shared UNKNOWN_KEY bucket, per client per hour), no longer per attempt. The login rate-limit counters, by contrast, are pruned on write to their longest window, because they are rate limits rather than evidence.

2026-10-09 (business interview BF-SUB1, decided by the user; ADR-191 2026-10-09 addendum): every marketing mail carries an unsubscribe link whose token resolves through its delivery execution and brand rows (backend/app/subscriptions/service.py around :52-62). Any retention clean-up of delivery records must keep that lookup working for a minimum period; the period is to be set here.

2026-10-16, from task-365 (the user: "when erasure is designed, ask that question again"). An open question to put to the user when erasure is designed, before deciding anything: since ADR-199 each delivery record keeps the personalised texts a recipient got (delivery_executions.delivery_record, key "personal", e.g. "Dear Ms Müller,"). Under ADR-154 point 2's default the executions are deleted with the person, which covers it. But should a company that takes the documented variation and keeps id-keyed activity be required to clear these values too? A sentence saying so was drafted into ADR-154's 2026-10-16 addendum and removed as undecided. See backend/app/privacy/README.md for what erasure must reach.

2026-12-01: tier A (must be done by summer 2027) in docs/business/ROADMAP-2027.md; ordinal and milestone set from its timeline.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Decided by the user 2026-12-25: a daily clean-up with a period per kind of data, 24 months by default, for legal review; unsubscribe links must survive it; personal texts are always cleared on erasure (ADR-209, ADR-154 addendum). The builds are task-438 and task-411. ADR-209 lists what is not decided, such as snapshots, signals and the audit log.
<!-- SECTION:FINAL_SUMMARY:END -->
