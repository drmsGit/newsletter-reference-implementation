---
id: TASK-413
title: 'How-to: connecting a website, a CRM and an external trigger'
status: To Do
assignee: []
created_date: '2026-12-01T14:10:02Z'
updated_date: '2026-12-26 16:55'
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
Roadmap 2027, tier B, opened 2026-12-01; listed without a task in docs/business/PRESENTATIONS-2026-11.md. task-119 scopes what an external trigger and the CRM must be able to do; this is the guide an adopter reads once that is known: integration keys, the routes they call, consent sync, a signup from a website. The pilot's CDP integration belongs to the implementation project, but a general guide shortens it.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 It names what has not been run against a real system
- [ ] #2 A guide exists covering a website signup, a CRM consent sync and a send started by a scheduler or another external trigger, each with a working example
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-26: task-119 is decided; the guide covers its five points (ADR-142 addendum 2026-12-26). The examples use a plain scheduler first. Any other external trigger is a caller like it; the guide names no product as the assumed one (the user, 2026-12-26). The general rule for website actions such as a download or a booking: they belong to the CRM (ADR-164 point 8), which passes on what an email needs.

Still to decide with the user, handed over from task-119: what compatibility the package promises outside callers, including when a response keeps its shape but changes its meaning. ADR-170 point 5 gives them no promise through the generated client.

2026-12-26 (task-447): the push part of the guide has to say that the website saves the time of the visitor's yes once, on its server, sends it as accepted_at on every repeat, and reads consent_status in the answer. docs/implementation/WebPush.md has the rules.

2026-12-26 (task-446): the CRM part of the guide has to say that POST /recipients/ answers 200 with ignored_fields when a value could not be used, so the caller must read it: a wrong gender, a name over 255 characters or a blocked attribute is no longer an error.

2026-12-26 (task-449): the CRM part of the guide has to say that consent_status left out or null changes nothing, that a reset has to be sent as pending, and that a contacts-only connection needs recipients.manage alone.

2026-12-26 (task-448): the push part of the guide has to say that accepted_at should always be sent, since without it the last sign-up takes the browser, and that status in the answer says whether the browser is this person's and on.

2026-12-26 (task-363): the part about starting a send from outside (a scheduler or another external trigger) has to say: a send answers only when it is finished, so set a long timeout or do not wait; a 409 'already sending' or 'already sent' on a retry is good news, not an error; HTTP 200 can carry partial_failed, so read status; fire sends one after another, not many at once.

2026-12-26, later: the task-363 note above describes the platform before the send engine (task-127). Once that is built, starting a send answers "accepted" at once, the outcome is read from the send, and sends need not be started one after another. Write that part of the guide after task-127.5.
<!-- SECTION:NOTES:END -->
