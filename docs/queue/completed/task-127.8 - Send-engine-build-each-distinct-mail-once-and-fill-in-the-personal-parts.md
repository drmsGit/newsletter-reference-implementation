---
id: TASK-127.8
title: 'Send engine: build each distinct mail once and fill in the personal parts'
status: Done
assignee: []
created_date: '2026-12-26 17:22'
updated_date: '2026-12-26 18:11'
labels:
  - backend
dependencies:
  - TASK-127.1
documentation:
  - docs/how-to-choose-your-send-engine.md
parent_task_id: TASK-127
type: feature
ordinal: 200515
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The user's idea, 2026-12-26: a million people do not mean a million different mails. How many there are depends on the slot combinations (task-125: with 50 candidates a slot, 1 slot 50, 2 slots 2,500, 3 slots 125,000). Today every person's mail is rendered and its CSS inlined from scratch. Inside a group or portion: choose the content for everyone, put people with the same choice together, build each version once, fill in the personal entries (ADR-199) and the unsubscribe link, and keep versions for the next groups up to a limit. Not grouped over the whole audience beforehand: that would delay the first mail and make the choices older. Reasoning in task-127's notes of the same day. Also lets a provider that takes one template per call carry personalised mails in batches (task-127.3).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 A mail filled in from a shared version is byte for byte the mail built the old way, for every module, with and without personal entries
- [x] #2 Personal values are escaped and kept out of tags and links as today, and a person whose entry is missing is still skipped
- [x] #3 A stored delivery still rebuilds to its hash (ADR-183)
- [x] #4 The number of mails built follows the versions, not the people, and memory for kept versions has a limit
- [x] #5 The time per person is measured before and after
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Final-design pass 2026-12-26. Tried outside the app code first: a version built once with placeholders and filled in equals today's mail byte for byte for all 11 email modules, alone and together, over 19 values (apostrophe, quotes, &, <b>, no-break space, line break, emoji, a literal {{name}}). Only a carriage return and a NUL differ. Building took 4 to 7 ms, filling in 0.03 ms.
1. New app/rendering/shared_mail.py: keeps the built versions of one send run. A version's key is everything that decides the mail apart from the person: the frame, the values of the picks and which slots are empty. Filling in is one pass over the placeholders, with the value escaped as the CSS inliner writes it.
2. app/rendering/frame.py: render_frame is split into making the picks and laying out, and takes an optional shared store. Without it, everything is as today: preview, test send, snapshot check, and above all the rebuild of a delivery (reconstruct_delivery), which stays the independent check of the stored hash.
3. app/delivery/service.py: the send passes one store for its run. It is emptied when the template or manifest files change, looked at once per group.
Rules:
- A version is built on the second person who needs it, so a version used once costs nothing extra.
- **Each version proves itself when it is built:** it is filled in with an awkward test value and compared with the same mail built the old way. If they differ (a company's own template that puts a name into an attribute, a comment or a filter), that version is never shared and is built per person as today.
- A person whose value is empty or holds a control character is built the old way.
- At most 500 versions are kept, about 30 MB; when full, further versions are built as today. No eviction, so many versions cannot make it slower by rebuilding.
- The entries used and missing are kept with the version, so the delivery record and the skip for a missing entry stay the same. Subject and preheader text are filled in per person as today.
Not touched: choosing the content, consent, the commits, what is recorded, push (its fields are not built from HTML), the artifact hash.
Known limit, for the guide: a template whose layout depends on the LENGTH of a personalised text could pass the check; ours have none.
Governing: ADR-183, ADR-199, ADR-191, ADR-194, ADR-213. No Decision changes.
Tests first: every module and all together against the old way, with awkward values; a send's stored hash still matches its rebuild; the number of builds follows the versions; a template with a name in an attribute is not shared; missing entry still skipped; one person's values never in another's mail; the limit; a template changed during a send.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Built 2026-12-26 as planned: app/rendering/shared_mail.py, render_frame(mails=), one store per run of a send.

**The gain is smaller than the plan suggested.** Milliseconds per person on a scratch database with the demo (400 people, mock provider without delay, old and new alternating, three rounds):
| | before | after |
|---|---|---|
| one personalised slot, 52 to 58 versions for 396 people | 11.7 to 12.5 | 10.2 to 11.3 |
| one slot that is the same for everyone | 10.0 to 13.1 | 8.1 to 8.7 |
| no slot | 2.5 to 2.7 | 2.1 to 2.2 |

Building this small mail had cost only about 1.5 ms; the 4 to 7 ms of the trial were mails with 5 and with all 11 modules. So the gain grows with the size of the mail and with the people per version (seven here; a version costs three builds before it pays). What is left is almost only database work for choosing the content: 7.5 of 11 ms with a personalised slot (task-127.9).

Checked: 900 random deliveries from the measurement, sent by the old and the new code, rebuilt to their stored hash. 19 deliberate breaks, all caught; three survived at first and led to stricter tests. Full backend suite green in six parts, ruff clean. Not measured: memory with 500 kept versions (the 30 MB are an estimate from the size of a mail).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
A send builds each distinct mail once and fills in the personal entries and the unsubscribe link; each version proves itself byte for byte against the ordinary build before it is shared. 10 to 20 percent faster per person on the demo mail, more for larger mails.
<!-- SECTION:FINAL_SUMMARY:END -->
