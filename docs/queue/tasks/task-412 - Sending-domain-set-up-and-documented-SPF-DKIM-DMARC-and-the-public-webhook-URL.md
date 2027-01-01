---
id: TASK-412
title: >-
  Sending domain set up and documented: SPF, DKIM, DMARC and the public webhook
  URL
status: To Do
assignee: []
created_date: '2026-12-01T14:10:02Z'
updated_date: '2027-01-01 16:15'
labels:
  - docs
  - backend
milestone: m-2
dependencies:
  - TASK-347
documentation:
  - docs/business/ROADMAP-2027.md
type: chore
ordinal: 202500
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Roadmap 2027, tier A, opened 2026-12-01; listed without a task in docs/business/PRESENTATIONS-2026-11.md. The own install sends real mail from the product's own domain, and every adopter, the pilot client included, has to do the same. Without SPF, DKIM and DMARC the mail lands in spam; without a public webhook URL the engagement loop (gate 6) does not close. The demo ran through an ngrok tunnel, which is not a deployment.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 docs/reference-deployment.md has a step-by-step section for an adopter's domain
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-24, decided with the user: criteria 1 and 2 (the own install sends from its own domain, and receives the provider's webhooks over a public URL) moved to the private repository for the user's own installation. This task keeps the adopter's step-by-step section, written from that experience.

2027-01-01: the section must also cover the unsubscribe button. RFC 8058 wants the DKIM signature to cover both List-Unsubscribe headers, otherwise a mail program may not show the button. The platform sets the headers (ADR-191), the provider signs them. Check it once on a real mail at the first install: the h= list of the DKIM signature names list-unsubscribe and list-unsubscribe-post.
<!-- SECTION:NOTES:END -->
