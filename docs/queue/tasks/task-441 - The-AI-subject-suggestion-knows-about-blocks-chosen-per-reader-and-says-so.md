---
id: TASK-441
title: 'The AI subject suggestion knows about blocks chosen per reader, and says so'
status: To Do
assignee: []
created_date: '2026-12-25T16:39:39Z'
updated_date: '2026-12-26 12:27'
labels:
  - backend
  - frontend
  - nice-2027
dependencies: []
documentation:
  - docs/architecture/ADR/ADR-141 — In-App Assistive AI Actions.md
type: feature
ordinal: 223300
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Decided 2026-12-25 (ADR-141 addendum, from task-125). `gather_inputs` in `backend/app/ai/tasks/subject_preheader.py` reads only the content records bound to modules. For an email with decision slots it leaves them out without telling anyone, and an email made only of slots is refused as having no content. One subject per reader was considered and refused: nobody could review them, and the cost grows with the audience.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The names of the slots' categories reach the model with the fixed content
- [ ] #2 The screen says that some blocks differ per reader when the variant has slots
- [ ] #3 A variant with only decision slots gets suggestions instead of the no-content refusal
- [ ] #4 The suggestion still returns three options and a person picks one
- [ ] #5 A slot open to every category passes on at most ten topics it can really show, from the variant's brand and language, and the model is told not to promise one of them
- [ ] #6 For an email with only dynamic blocks the screen offers one optional line about the email; left empty, suggestions still come from the topics
- [ ] #7 With no fixed content, no possible topic and no hint there is a clear message and no paid call
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-26, decided with the user (Codex doc-49): for a slot open to every category, the model is told the main topics it can really show: at most ten, most common first, taken from the content the slot could pick in the variant's brand and language, never the installation's whole category list and never a reader's picks. The model is told not to promise one topic as if every reader gets it. An omitted and an empty filter mean the same. If nothing could appear and there is no other text, it stays a clear message and no paid call.

The user added: if an email holds only dynamic blocks, ask for a fallback, if possible. What the fallback is (a line for the AI about the email, or content for the blocks) is being clarified.

2026-12-26, the fallback clarified with the user. It is an optional hint for the AI, not replacement content for readers. The three cases when a manager asks for a subject:
1. Only fixed content: the AI uses it and offers three options, as today.
2. Fixed and dynamic content: the fixed content is what the subject is about. The slots' topics go along as background (decided 2026-12-25), so the subject does not contradict what readers may see.
3. Only dynamic content: the AI gets the topics that can appear, plus the manager's optional line, and offers three options general enough for every reader. Never one subject per person.
For the final-design pass: whether a hint alone, with no possible topic, is enough to make the call, and how long the line may be.

2026-12-26: recorded in ADR-141, addendum of that day. The user confirmed case 2 as written. More for the final-design pass:
- A slot with chosen categories: pass their names as configured, or only those with content that can appear?
- What "main topics" counts (a record has scored category assignments, no main one), and whether ten is per slot or per email.
- Where the instruction not to promise one topic goes. A company's published prompt replaces DEFAULT_PROMPT, so in the default alone it would be lost.
- Whether the manager's line is stored on the run (the 2026-10-16 addendum does not store typed input), and a notice not to type personal data.
candidate_query in backend/app/decision/strategies/base.py already gives the content a slot could pick.
<!-- SECTION:NOTES:END -->
