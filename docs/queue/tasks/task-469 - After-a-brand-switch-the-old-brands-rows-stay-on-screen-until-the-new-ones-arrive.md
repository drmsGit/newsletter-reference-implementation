---
id: TASK-469
title: >-
  After a brand switch the old brand's rows stay on screen until the new ones
  arrive
status: To Do
assignee: []
created_date: '2026-12-27T18:33:32Z'
labels:
  - frontend
dependencies: []
references:
  - frontend/src/api/session.ts
documentation:
  - ADR-173
type: bug
ordinal: 106700
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Found by Codex (e9f2b6d, source a8fdf105, task-440.1). **Reproduced** on 2026-12-27: the test failed three times out of three.

**The defect.** `useSwitchBrand` (`frontend/src/api/session.ts`) calls `queryClient.invalidateQueries()`. That asks again for what is on screen but keeps showing the old answer until the new one is there, and the cache keys do not contain the brand. The switcher already says "Beta" while the list still shows Acme's campaigns. By reading, not tested: every list with a brand's rows behaves the same, and if the new request fails the old rows may stay longer.

**Why it matters.** ADR-173 point 2 calls one brand's rows under another brand's name the worst available failure. The server resolves the brand itself, so no request gets the wrong brand's data; this is about what the screen shows.

**Decided by the user on 2026-12-27:** a switch drops every loaded answer except the session. New screens are then covered by themselves; the price is that screens belonging to no brand (people, categories) show their loading state too. Putting the brand into the cache keys was offered and not chosen, because every new query would have to remember it. Leaving it was not chosen either.

**What the trial showed.** `resetQueries` for everything but the session, then `invalidateQueries` for the session, makes Codex's test pass and breaks one existing test: `frontend/src/api/session.test.tsx`, "invalidates the entire cache, not just the session". It has to be reworded to what it protects: no answer of the old brand survives.

**The failing test lands together with the fix:** `git checkout e9f2b6d271ee -- frontend/src/shell/BrandSwitcher.campaigns.test.tsx`.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 After a switch no row of the old brand is shown, also while the new list loads and when loading it fails
- [ ] #2 The session and the switcher stay on screen during a switch
- [ ] #3 Codex's test BrandSwitcher.campaigns.test.tsx passes and is on main, and the session test says that no answer of the old brand survives
- [ ] #4 ADR-173 states the rule in a dated addendum
<!-- AC:END -->
