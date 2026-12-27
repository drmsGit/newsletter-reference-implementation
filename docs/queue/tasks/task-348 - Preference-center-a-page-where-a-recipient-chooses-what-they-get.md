---
id: TASK-348
title: 'Preference center: a page where a recipient chooses what they get'
status: To Do
assignee: []
created_date: '2026-10-10T21:16:00Z'
updated_date: '2026-12-27 12:31'
labels:
  - backend
  - frontend
  - nice-2027
dependencies: []
priority: parked
type: feature
ordinal: 222000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
**[Feature, parked]** Today a recipient can only unsubscribe: from one brand, or from everything if the company setting allows (ADR-191). There is no page where they choose which newsletters, purposes or channels they want. That is what a footer's 'manage your preferences' link would point to.

Filed by the user's decision in task-301's design session (2026-10-10, ADR-193 point 7): out of the header/footer work, and parked until prioritised. The visible footer has nothing to link to until this exists; the fixed unsubscribe line covers the legal minimum.

What it would build on:
- the per-message unsubscribe token and public page (ADR-191);
- consent recorded per brand, channel and purpose (ADR-163);
- the purpose vocabulary in task-134;
- the company-wide refusal noted on task-135.

Parked: it must be prioritised before anything else happens to it.
<!-- SECTION:DESCRIPTION:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-10-11, the user, while trying the manager app: in the long run the preference center should also show a recipient their **interest profile** (the category affinities the platform has learned from their clicks) and let them correct it:
- **deselecting** a category sets its affinity to 0, so the platform stops choosing it for them;
- **selecting** a category gives it a push (an increase), so it is chosen more.
Open for its design: whether a deselection is a hard exclusion or a score the engine may still raise again from later clicks; how the push is sized against learned signal (task-86, negative affinities, and the signal layer); and whether these corrections are recorded as signals of their own source, so the audit can tell what the recipient chose from what the engine learned. The categories shown come from the shared taxonomy (ADR-150's 2026-09-15 addendum); ADR-080 keeps the taxonomy human-governed.

2026-12-01: tier B (nice to have, along the way) in docs/business/ROADMAP-2027.md; ordinal moved to the 22xxxx range.

2026-12-27, decided by the user, answers the open question of 2026-10-11 about deselecting:
- **Deselecting is a hard exclusion until the person restores it.** Later clicks do not bring the topic back.
- **It applies to the whole person:** no brand picks content because of that topic, and audience rules based on that interest no longer include the person.
- **Only the chosen topic is affected.** Its parents and children keep their scores, and an article can still be picked for another of its topics.
- **Restoring lifts the exclusion.** All recorded reading counts again, including what was read meanwhile, faded as usual.

For the design: setting the score to 0 is not enough. `recipient_top_score` still accepts a category whose signal is 0 (`if category_id in signals`), and such a record can win on its content score. The topic has to be left out before ranking, and in the audience criteria, which read the same signals. Recipient attributes are not a safe place to store the choice, because an update of the person replaces them as a whole. How a selection is pushed up stays open.
<!-- SECTION:NOTES:END -->
