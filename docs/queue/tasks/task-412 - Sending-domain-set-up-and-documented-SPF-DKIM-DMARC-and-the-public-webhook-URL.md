---
id: TASK-412
title: >-
  Sending domain set up and documented: SPF, DKIM, DMARC and the public webhook
  URL
status: To Do
assignee: []
created_date: '2026-12-01T14:10:02Z'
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
- [ ] #1 The own install sends from its own domain with SPF, DKIM and DMARC passing
- [ ] #2 The provider's webhooks reach the own install over a public URL and are verified
- [ ] #3 docs/reference-deployment.md has a step-by-step section for an adopter's domain
<!-- AC:END -->
