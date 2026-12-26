---
id: TASK-127.10
title: 'Send engine: a system email when a send needs a person'
status: To Do
assignee: []
created_date: '2026-12-26 20:21'
labels:
  - backend
dependencies:
  - TASK-127.2
documentation:
  - docs/architecture/ADR/ADR-204 — System Mail Is Written in Code
  - Sent by the Platform and Kept on Its Own Sender.md
parent_task_id: TASK-127
type: feature
ordinal: 200525
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Decided with the user on 2026-12-26 while settling task-127.2; a task of its own because it can be built and tested apart from the workers. A send that needs somebody must be noticed when nobody is signed in.

**Four events, and only these, because each needs a person to act:** (1) a send did not go out: over the company's limit, or nobody matches any more; (2) a send waits for approval; (3) a send stands still: no worker picks it up, or it makes no progress; (4) a send ended with errors: failed, or some people may not have received it. No email when all went well, or the important one goes unread. Event 2 closes a gap of today: a held request tells nobody and lapses after 24 hours.

**Recipients:** everyone who may start sends for that brand (sends.execute), no address to set up.

**The user's requirement: easy to sort with mail rules (Outlook and others),** because event 2 can mean many mails to many people. So: every subject begins with a fixed text per event that never changes with language or content; the brand and the name of the send follow in a fixed order; the sender address is always the system sender; a header names the event and the brand for programs that can filter on headers. The fixed texts are documented for people who write rules, and a test pins them, because a changed word breaks rules nobody knows about.

**Event 3 is checked by the app,** every few minutes, because a worker that is not running cannot report itself. One email per incident, not per check. Several sends held in one sweep of the scheduler make one email.

The email links to the send or the approval and decides nothing (ADR-142, notification only). Not covered: the whole server or the mail provider being down. The guide for companies has to say that this needs a monitoring service outside the server.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Each of the four events sends one email to everyone who may start sends for that brand, and to nobody else
- [ ] #2 A send that went well sends no email
- [ ] #3 The start of each subject is fixed per event, documented for mail rules and pinned by a test
- [ ] #4 A send nobody picks up is reported while no worker is running, once per incident
- [ ] #5 An email that cannot be sent never stops or changes a send, and the failure is recorded
- [ ] #6 The guide says what a monitoring service outside the server has to cover
<!-- AC:END -->
