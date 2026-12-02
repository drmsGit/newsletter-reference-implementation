---
id: TASK-410
title: A public signup form cannot be used to send mail to arbitrary addresses
status: To Do
assignee: []
created_date: '2026-12-01T14:10:01Z'
labels:
  - backend
milestone: m-2
dependencies: []
documentation:
  - docs/business/ROADMAP-2027.md
type: feature
ordinal: 202400
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Roadmap 2027, tier A, opened 2026-12-01. Logged without a task in docs/business/PRESENTATIONS-2026-11.md ('abuse protection for a public form — no task yet'). Any public endpoint that sends a confirmation mail is a spam relay unless it is limited: a bot can sign up thousands of addresses that never asked, which hurts the sending domain's reputation and is a complaint risk. The own website is the first public form; the pilot client may use one too. The login-code throttle (ADR-151 §2, counted in rows, hashed identifiers, a neutral response) is the existing pattern to look at first.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Signups are rate limited per address and per client, and a throttled request answers the same as an accepted one
- [ ] #2 A bot check or equivalent is in front of the endpoint, and its choice is recorded
- [ ] #3 CORS allows only the origins an installation configures
- [ ] #4 The protection is described in the install guide
<!-- AC:END -->
