---
id: TASK-457
title: An opt-out can lose to a yes that was saved before it
status: Done
assignee:
  - '@claude'
created_date: '2026-12-27 17:38'
updated_date: '2026-12-27 17:46'
labels:
  - backend
dependencies: []
type: bug
ordinal: 105700
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Found from Codex's test bd10b1a (follow-up to task-314) and confirmed 2026-12-27; the user asked for it to be fixed first. The newest consent entry decides who gets a mail, and consent_events.created_at was now(): the moment the TRANSACTION began, not the moment the entry was written. An unsubscribe or a bounce whose request began just before a CRM sync, but was written after it, got the earlier time. The CRM's opted_in then counted as newer, the person kept getting mail, and the drift list, which should show it, missed it too. Reproduced with source unsubscribe and provider. Second gap found while checking: the push sign-up reads the last refusal and then writes its yes; a refusal saved between the two was overruled, against task-447's rule. Rows written before keep the time they have: nothing recorded says which was written first except the id.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 An unsubscribe and a bounce written after a CRM sync are the consent in force, whenever their request began
- [x] #2 Such an opt-out is on the drift list
- [x] #3 A refusal that arrives while a push sign-up is being saved wins
- [x] #4 An existing database gets the change by migration
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Written time as the column default (model and migration 0059); one lock per person before consent is read or written; tests first; ADR-163 addendum.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-27, corrected while fixing: the push gap was not open before. The yes also got the time its request began, so a refusal saved in between was later. With the written time alone it would have opened, which is why the entries of one person are now written one after the other. The unsubscribe link had a gap of its own: someone already opted out writes nothing, so a yes being saved at that moment went unseen. It waits now. Rejected: ordering by id instead of time, because the demo and imports set their own times. Codex's test bd10b1a is in unchanged.

The contact sync (POST /recipients) had the same gap as the unsubscribe link: it writes only a change, so an opt-out could be skipped while a yes was being saved. Reproduced, then closed. The bounce report takes the lock too, so two reports write one entry; that one has no test of its own. Seven deliberate breaks caught. Migration 0059 tried on a copy of the dev data: 1544 entries, all times unchanged. Not applied to the dev database.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
The consent entry written last is now the one in force, for unsubscribes, bounces, the contact sync and the push sign-up, and the drift list agrees. Full suite passed in six parts and in one database (2770 passed, 1 skipped).
<!-- SECTION:FINAL_SUMMARY:END -->
