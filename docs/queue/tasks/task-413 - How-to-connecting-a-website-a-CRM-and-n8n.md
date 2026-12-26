---
id: TASK-413
title: 'How-to: connecting a website, a CRM and n8n'
status: To Do
assignee: []
created_date: '2026-12-01T14:10:02Z'
updated_date: '2026-12-26 14:38'
labels:
  - docs
  - nice-2027
dependencies: []
documentation:
  - docs/business/ROADMAP-2027.md
type: docs
ordinal: 221950
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Roadmap 2027, tier B, opened 2026-12-01; listed without a task in docs/business/PRESENTATIONS-2026-11.md. task-119 scopes what n8n and the CRM must be able to do; this is the guide an adopter reads once that is known: integration keys, the routes they call, consent sync, a signup from a website. The pilot's CDP integration belongs to the implementation project, but a general guide shortens it.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A guide exists covering a website signup, a CRM consent sync and an n8n-fired send, each with a working example
- [ ] #2 It names what has not been run against a real system
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-26: task-119 is decided; the guide covers its five points (ADR-142 addendum 2026-12-26). n8n is optional there: the examples use a plain timer first, and an n8n-fired send is one example of an outside caller. The general rule for website actions such as a download or a booking: they belong to the CRM (ADR-164 point 8), which passes on what an email needs.

Still to decide with the user, handed over from task-119: what compatibility the package promises outside callers, including when a response keeps its shape but changes its meaning. ADR-170 point 5 gives them no promise through the generated client.

2026-12-26 (task-447): the push part of the guide has to say that the website saves the time of the visitor's yes once, on its server, sends it as accepted_at on every repeat, and reads consent_status in the answer. docs/implementation/WebPush.md has the rules.

2026-12-26 (task-446): the CRM part of the guide has to say that POST /recipients/ answers 200 with ignored_fields when a value could not be used, so the flow must read it: a wrong gender, a name over 255 characters or a blocked attribute is no longer an error.

2026-12-26 (task-449): the CRM part of the guide has to say that consent_status left out or null changes nothing, that a reset has to be sent as pending, and that a contacts-only connection needs recipients.manage alone.

2026-12-26 (task-448): the push part of the guide has to say that accepted_at should always be sent, since without it the last sign-up takes the browser, and that status in the answer says whether the browser is this person's and on.

2026-12-26 (task-363): the n8n part of the guide has to say: a send answers only when it is finished, so set a long timeout or do not wait; a 409 'already sending' or 'already sent' on a retry is good news, not an error; HTTP 200 can carry partial_failed, so read status; fire sends one after another, not many at once.
<!-- SECTION:NOTES:END -->
