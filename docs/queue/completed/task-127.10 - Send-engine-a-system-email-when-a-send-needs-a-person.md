---
id: TASK-127.10
title: 'Send engine: a system email when a send needs a person'
status: Done
assignee: []
created_date: '2026-12-26 20:21'
updated_date: '2026-12-26 21:58'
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
- [x] #1 Each of the four events sends one email to everyone who may start sends for that brand, and to nobody else
- [x] #2 A send that went well sends no email
- [x] #3 The start of each subject is fixed per event, documented for mail rules and pinned by a test
- [x] #4 A send nobody picks up is reported while no worker is running, once per incident
- [x] #5 An email that cannot be sent never stops or changes a send, and the failure is recorded
- [x] #6 The guide says what a monitoring service outside the server has to cover
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. Table send_notices (migration 0055): event, brand, send, held request, when, who was mailed, tries, when done. The queue and the approvals only write a row, together with what happened; they never mail. So a mail problem cannot stop or change a send, and workers need no system-mail settings.
2. Where rows come from. Not gone out: over a limit or nobody matches when a worker resolves the audience, and a due or integration-started send refused at its start (today a refused due send is only logged and refused again on every sweep); a person who starts a send sees the refusal and gets no mail. Waits for approval: request_approval for a send, both paths; a repeated request adds nothing; other kinds of held requests are not included. Ended with errors: failed or partial_failed with people handed over, uncertain ones, or an error that stopped it.
3. Stands still, checked by the app: an accepted send while no send at all has moved for 10 minutes (no worker), or a send without activity for 30 minutes although others move (ADR-192's threshold). Again only after it has moved in between.
4. A background thread in the app, started with the app and not at import, runs every minute under an advisory lock, so two app processes do not mail twice. It bundles per brand and event, after a short wait so that one sweep is one mail. A row that is settled meanwhile (approved, moving again) is closed without mail.
5. Recipients: active people with sends.execute in the brand, one mail each, no address shown to others. Reserved test domains and the mock provider are logged, not mailed. Failed ones are tried again after 5, 15 and 60 minutes with the same unique key, then given up. Every real attempt is an audit entry with the internal id (ADR-204 addendum 3). Nobody holds the permission: logged and audited as failed.
6. Subject: Send alert: did not go out | waiting for approval | standing still | finished with errors, then brand, then the send's name or the number of sends. No product name in it, because that may change. Headers X-Send-Alert and X-Send-Alert-Brand; the envelope gets a headers part that the Resend adapter passes on. One template per event; links to /manager/deliveries/N and /manager/approvals/N; no recipient data.
7. The system-mail settings and the hand-over move from app/auth/service.py to app/system_mail, as the note there asks for once a second caller exists. Sign-in mail behaves as before.
8. Guide: the fixed subjects and headers for rule writers, and what a monitoring service outside the server must watch: the app, the workers, the scheduler, the mail provider. Addenda to ADR-204 and ADR-213 through adr-author. Demo reset, reset script and the clean-up task know the table.
Governing: ADR-204, ADR-213, ADR-142 (notify only), ADR-192, ADR-153. What can break: the sign-in mail (moved code), lists of tables in tests, tests that import the app must not start the thread.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Verified 2026-12-26. Tests written before the code. Deliberate breaks: four went unnoticed in the first round; one was a check without effect and was removed, three got sharper tests. Found on the way and fixed: starting a send locked the row but kept a status the session had read before, so two overlapping sweeps could both start it (accept_send now reads anew under the lock). The full suite was also run in one database, as CI does. The real app was run on scratch data without a worker: it reported the waiting send once. No real mail was sent; delivery through a real provider is untested. Migration 0055 applied to the development database.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
A send that did not go out, waits for approval, stands still or ended with errors is reported by system mail to everyone who may start sends for the brand. Workers and approvals only note it (send_notices); the app mails the notes every minute, tries failed mails again and never touches the send. Fixed subject starts and headers for mail rules, pinned by tests and listed in the guide, which also says what a monitoring service outside the server must watch. Verified with new tests, deliberate breaks, the full suite and a run of the real app; addenda to ADR-204 and ADR-213.
<!-- SECTION:FINAL_SUMMARY:END -->
