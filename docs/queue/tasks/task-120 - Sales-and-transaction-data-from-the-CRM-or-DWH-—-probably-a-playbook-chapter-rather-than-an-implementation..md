---
id: TASK-120
title: >-
  Sales and transaction data from the CRM or DWH — probably a playbook chapter
  rather than an implementation.
status: To Do
assignee: []
created_date: '2026-09-27T13:57:00Z'
updated_date: '2026-12-26 12:08'
labels:
  - needs-adr
  - docs
  - after-golive
dependencies: []
type: decision
ordinal: 400500
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
📋 **Sales and transaction data from the CRM or DWH — probably a playbook chapter rather than an implementation.** Surfaced 2026-09-18 (user). Getting revenue and order history into the platform and personalising on it is **too company-specific to ship**: *"this is very different from business to business, so this may be not implemented"*. The deliverable asked for instead is a **worked extension chapter**: *"you can create tables like this and add py files like this and now you not just have a product catalog, but connected to the recipient their sales data. if you want to use it in an email -> this is how you can adjust your modules"*. That makes it a **Phase 4D artefact** (the "AI-open" / evolve-the-package story) and a direct test of whether the plugin seams — decision strategies, modules, channels, renderers, AI tasks — actually compose for something the architecture never anticipated. **If the chapter cannot be written against the real seams, the seams are the finding**, and that is worth more than the chapter.
<!-- SECTION:DESCRIPTION:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Migrated 2026-09-27 from `docs/backlog.md` line 416, section "Needs ADR", position 4 in that section (top = do next). The description is the original entry, verbatim.

2026-12-01: tier C (after the pilot's go-live, or only when a client asks or pays) in docs/business/ROADMAP-2027.md; ordinal moved to the new 4xxxxx range.

2026-12-26, decided with the user ([[ADR-212 — Related Data Stays in the CRM Unless It Is Declared, Carried or Pulled]] point 9): a guide only, no order or sales tables in the package. It also says what needs no order data: choosing by purchases is a group from the CRM, one order in one email is carried data, products are content (task-380). The guide shows the remaining case, choosing content by what a person bought, as a company's own extension.
<!-- SECTION:NOTES:END -->
