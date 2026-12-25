---
id: TASK-366
title: Dynamic and personalised links — prepared in the backend, not by managers
status: To Do
assignee: []
created_date: '2026-10-11T19:10:00Z'
updated_date: '2026-12-25T16:40:04Z'
labels:
  - needs-adr
  - backend
  - nice-2027
dependencies: []
type: decision
ordinal: 223400
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
**[Decision]** Raised by the user on 2026-10-11 while designing the expression dictionary (task-365). That design keeps variables out of links on purpose: a link built from recipient data is a question about tracking and safety, and it needs its own design. In the user's words, companies will need dynamic or personalised links, such as a single-sign-on login link, or a transactional email whose image link carries a dynamic article id. It is "maybe not in the daily business of a manager" and could be prepared in the backend when needed.

**Questions for its design.**
- Who defines a dynamic link: a developer or integrator in the backend, or in a declared link type, rather than a manager in the editor.
- Where its values come from: recipient fields, the transactional payload (task-134 point c wants a global variable solution for arbitrary transactional JSON), or a signed token the platform mints, as for SSO.
- How it fits link tracking: tag_params, the nl_content attribution in `backend/app/rendering/tracking.py`, and https-only URL fields (ADR-194 addenda).
- What the delivery record keeps, so the as-sent reconstruction stays exact (ADR-183).
- Erasure, since a personal URL is personal data (ADR-154).
- Signing and expiry for links that grant access (SSO).

**Related.** task-365, task-134, task-294; ADR-183, ADR-154, ADR-194.
<!-- SECTION:DESCRIPTION:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-01: tier B (nice to have, along the way) in docs/business/ROADMAP-2027.md; ordinal moved to the 22xxxx range.

2026-12-24: [[ADR-206 — A Personal Link Recognises the Reader on the Company's Own Website]] (accepted, not built) decides the smallest useful part of this task: a random code the platform adds at render to content links to a brand's own website, so the website can ask which reader it belongs to. It answers, for that code only, the questions here on what the delivery record keeps (the code is left out), erasure (the codes are deleted) and expiry (30 days by default).

Still open here: single-sign-on links, links built from transactional JSON, and who defines a dynamic link. Also a company's own identifier in a link, for example a CRM id in a footer link so that its own system can log an unsubscribe. ADR-199 point 9 refuses that today. The user, 2026-12-24: the pilot client needs it, it can become a necessity, but it is company-specific work and not part of the starter package. For logging unsubscribes, relaying the platform's own opt-out to the CRM (task-135) may remove the need.

2026-12-25: ADR-206 has an addendum. Personal links get a switch of their own per brand, off by default. A copied link stays the person's own risk; the platform removes a code from pasted content where it can see it and never refuses the link. No task holds the build of ADR-206 yet.
<!-- SECTION:NOTES:END -->
