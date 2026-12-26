---
id: TASK-119
title: >-
  What must n8n and the CRM actually be able to do — a finite list of use cases,
  not an open-ended connector surface.
status: Done
assignee: []
created_date: '2026-09-27T13:57:00Z'
updated_date: '2026-12-26 09:26'
labels:
  - needs-adr
  - backend
  - nice-2027
dependencies: []
type: decision
ordinal: 221980
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
📋 **What must n8n and the CRM actually be able to do — a finite list of use cases, not an open-ended connector surface.** Surfaced 2026-09-18 (user). Sequenced **after [[ADR-166 — Inbound Machine Callers Are Authenticated Principals]]**, which both consumers sit behind, and deliberately scoped small: *"automation can be 1-2 use cases (and maybe those won't change for a long time) and crm can be very limited too (get leads and consents, maybe keep track about actions on website like 'downloaded package')"*. **The reason it can be small is that the first adopter is the playbook site itself** — not a living company that constantly changes — so the requirement converges on a fixed list rather than growing. n8n is the named orchestrator because it is well known to the user and German (hosting and GDPR posture); **the CRM is not chosen yet, and choosing it is part of this item.** Note that [[ADR-167 — Anonymous Push Recipients Originate in the Source System]] already made the source system structurally authoritative — *the platform does not admit a recipient the CRM does not own* — so a CRM connection is **the enforcement path for a rule already accepted**, not an optional integration.
<!-- SECTION:DESCRIPTION:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Migrated 2026-09-27 from `docs/backlog.md` line 414, section "Needs ADR", position 3 in that section (top = do next). The description is the original entry, verbatim.

2026-10-08 queue cleanup (backlog-sequencer run 3, verified by hand): related since today: task-53 (done 2026-10-08, ADR-166 addendum) lets an integration read back what its write permission covers, through the MACHINE_READS table in backend/app/auth/policy.py. Any finite list of what n8n and the CRM must be able to do can now include reading back recipients, content, campaigns and audiences. Derived data, such as activity and signals, still needs view.

2026-10-09 (interview-review triage, Client Q5): the generated TypeScript client promises only that this checkout's client matches this checkout's server (ADR-170 point 5). Outside integrations get no compatibility promise from it. Whatever contract n8n and the CRM need, including what happens when a response's meaning changes but its shape does not, is part of this task's design.

2026-12-01: tier C (after the pilot's go-live, or only when a client asks or pays) in docs/business/ROADMAP-2027.md; ordinal moved to the new 4xxxxx range.

2026-12-02: moved to tier B with task-294's move to tier A; it scopes the integration guide (task-413).

2026-12-25, the user: website signup and the CRM consent sync are in. n8n may not be needed in the first setup, because a tool of the user's own lists a subscriber's next sends and lets them skip or move upcoming emails. That tool is not in this repository; it is on the MacBook and will be pushed. Skipped until then: read it first, then finish this list. The CRM side is fixed by ADR-202, with Twenty as the first adapter.

2026-12-26, interview with the user, answer 1: the first setup works without n8n; n8n stays optional, one possible caller for a company that already runs it. The CRM's changes come from a workflow in the CRM (ADR-202), a signup from the website's server (ADR-203), and due scheduled sends are started by a plain timer calling POST /delivery/process-due.

Correction to the note of 2026-12-25: the user's own tool is a design and one trial script (2026-12-24), not a working program. It is kept private and gets its own repository when building starts. Until it is built, the own install has no automatic sequences, only sends a person plans.

2026-12-26, interview with the user, answer 2: "downloaded package" is the user's own business case, a step in their sales funnel, and not a feature of the standard package. In the own install it is stored in the CRM only. If an email or journey needs it, the CRM passes the information on. This fits ADR-164 point 8: what was downloaded or bought belongs to the CRM or the DWH. How the CRM passes on such information (audience membership or an attribute) is task-294's question.

2026-12-26, interview with the user, answer 3: the list of five is complete. Two small additions became tasks: task-443 (a CRM names people by its own contact ids) and task-444 (reading who received a send without view). What compatibility outside callers are promised is handed to task-413.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Decided with the user on 2026-12-26 and recorded in ADR-142's addendum of that date and the playbook decision log. The first setup works without n8n. The package promises other systems five things: contacts and consent in from the CRM, signups and consent changes back to it, the CRM filling or emptying an audience, another system starting sends, and another system reading who received one. Website actions belong to the CRM. The CRM was chosen earlier: ADR-202, Twenty first. Nothing was built.
<!-- SECTION:FINAL_SUMMARY:END -->
