---
id: doc-50
title: Regression tests — campaign Results visibility — source 8a45bbd
type: other
created_date: '2026-12-01T15:24:26Z'
updated_date: '2026-12-01T15:24:57Z'
---
# Regression-test handoff — campaign Results visibility

_Numbered doc-37 until 2026-12-24 and doc-41 until 2026-12-26; both numbers were in use twice. Task-424 cites it as doc-37._

Source tested: `8a45bbd2e2211a8982804a5294d6363658a63e71`. Test batch: `1a4ae0cf019fc648285bf7fa35b6301ad2fc4fe8`. Changed test file: `frontend/src/screens/CampaignDetail.test.tsx`.

Validated in the managed `regression-results` worktree pinned to the source, from `frontend/`. ADR-196 defines campaign reporting and the complaint figure. The 2026-10-18 DESIGN.md decision defines the initial fold state and visibility of nonzero problem figures (task-58, task-372).

- `npm test -- src/screens/CampaignDetail.test.tsx` — exit 1, 15 passed and 1 failed. `keeps a reported complaint visible with Delivery folded` passed. `starts with Delivery folded after switching to a cached campaign` failed strictly.
- `npm test` — exit 1, 456 passed and 1 failed, the same strict regression.
- `npm run lint` — exit 0, 15 existing autoFocus warnings in other files.
- `npm run build` — exit 0, TypeScript and Vite build passed. Vite printed JSON import and bundle size warnings.

Open behavior defect: after opening Delivery and navigating to an already cached campaign, the destination shows `aria-expanded=true`; each campaign view should start half open. The production files are unchanged through verified main `971a1c63c7b145aab2e0b2bf4be6c97021cbc52b`. This is a Results UI regression in the scope of task-58/372. No task-315–323 mapping applies. No infrastructure failures on the intended source.

Publication: the explicit fast-forward push to `refs/heads/codex/regression-tests` succeeded. GitHub returned `1a4ae0cf019fc648285bf7fa35b6301ad2fc4fe8` via `git ls-remote` immediately afterward. The persistent test branch remains based on older production history; it predates the Results component and was not used for source validation. Integration pending. Integrate with the behavior fix to keep main green.
