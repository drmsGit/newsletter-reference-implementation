---
id: TASK-452
title: >-
  A shared mail can lose text that a custom template shows only for certain
  personal values
status: Done
assignee: []
created_date: '2026-12-27 08:50'
updated_date: '2026-12-27 08:58'
labels:
  - backend
dependencies: []
documentation:
  - >-
    docs/architecture/ADR/ADR-183 — A Snapshot Freezes the Composition and Every
    Delivery Records What It Got.md
type: bug
ordinal: 105500
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Found by Codex (8c0e091, source 427f32b, task-127.8). A mail is built once and filled in per person after it proved itself with one awkward test value (backend/app/rendering/shared_mail.py). A template that decides by a personal text, such as an if comparing a headline with a name, takes the same branch for every test value, so the proof passes and the person the condition is for gets the mail without that text. The module said so itself only for a template that asks how long a value is. None of the shipped templates does this; a company adds its own. A rebuild of the delivery (ADR-183) would show the text, so it would differ from the recorded hash.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 A mail whose template decides by a personal value is built for each person
- [x] #2 Every shipped email module is still shared
- [x] #3 A condition on a field without a personal value does not stop sharing
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Verified 2026-12-27: the Codex test failed before and passes now, own tests beside it, full suite passed, deliberate breaks caught. Breaking it on purpose also led to a gap in the first version of the check (a personal text kept in a Jinja namespace), closed with a test.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Before a mail is shared, the structure of its templates is read (backend/app/rendering/template_check.py): one that compares, changes or loops over a personal text is built for each person. Every shipped module is still shared. This replaces the guide's warning about texts judged by length. ADR-213, addendum 2026-12-27.
<!-- SECTION:FINAL_SUMMARY:END -->
