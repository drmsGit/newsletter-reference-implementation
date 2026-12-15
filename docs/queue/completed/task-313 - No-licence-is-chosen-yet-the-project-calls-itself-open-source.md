---
id: TASK-313
title: No licence is chosen, yet the project calls itself open-source
status: Done
assignee:
  - '@claude'
created_date: '2026-10-09T07:06:00Z'
updated_date: '2026-12-03T18:04:26Z'
labels:
  - docs
milestone: m-0
dependencies: []
type: decision
ordinal: 200200
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
**Decision: the project has no licence, yet calls itself open-source.** Split out of task-306 on 2026-10-09. The user kept the licence open for now while the rest of the repository's front door was done. `README.md` now says "Not chosen yet; this is an open decision."

**Why it matters.**
- `CLAUDE.md` describes the project as an "open-source newsletter architecture MVP". Without a licence file, nobody outside has rights to reuse the code or the documents.
- The repository is private today (github.com/drmsGit/newsletter-reference-implementation), so nothing is exposed yet. This matters at the first outside reader: an external reviewer, the beta's publication (`docs/business/BETA-SCOPE.md`, Definition A: the playbook and repository are published).

**What the decision has to answer.**
1. **One licence or two.** The code and the playbook/docs are different kinds of work: the published material is the playbook, and the code proves it. Permissive code licences (MIT, Apache-2.0) and documentation licences (CC BY, CC BY-SA) answer different questions. Apache-2.0 also carries a patent grant.
2. **What "teachable and tailorable" needs.** Adopters are meant to copy and adapt the architecture (CLAUDE.md, positioning). A copyleft licence would constrain how they ship what they build from it.
3. **Timing against the name.** The product name is provisional and not legally cleared. The repository is planned to move to the product's own GitHub account once it is (the naming decision's 2026-10-05 entry, `docs/business/decisions/naming-brand-tarrow.md`). Choosing before or after that move changes nothing legally, but the copyright line names a holder.
4. **Third-party content.** The seed content (`backend/scripts/seed_content_chatgpt.csv`) and any assets must be licensable under whatever is chosen.

A business decision, recorded in `docs/business/decisions/`, not an ADR. Then add `LICENSE` (and a docs licence note if two), and update the licence section of `README.md`.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 A licence decision is recorded in the playbook decision log (docs/playbook-strategy.md §5), covering code and docs
- [x] #2 LICENSE (and a docs licence note if the docs differ) exists, and README.md's licence section names it
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. Weigh the code options (Apache-2.0, MIT, MPL-2.0, AGPL-3.0, BSL/FSL) and the docs options (CC BY, CC BY-SA) against BRIEF.md, ROADMAP-2027.md and playbook §5.
2. Check the installed Python and npm dependencies for licence compatibility.
3. The user decides.
4. Add LICENSE, NOTICE and docs/LICENSE, update README.md's licence section, and log the decision in playbook §5.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-10-11, the user set the November 2026 presentations as the focus (docs/business/PRESENTATIONS-2026-11.md): licensing options are what the agencies will ask about first.

2026-12-01: tier A (must be done by summer 2027) in docs/business/ROADMAP-2027.md; ordinal and milestone set from its timeline.

2026-12-03: AC #1 reworded from docs/business/decisions/ to the playbook decision log. A licence is not confidential, and CLAUDE.md keeps docs/business/decisions/ for confidential decisions only.

Dependency check (2026-12-03): 58 locked Python packages and 608 npm packages. No GPL. Runtime: MIT, BSD, Apache-2.0, PSF, ISC, 0BSD; psycopg2-binary is LGPL-3.0 and certifi is MPL-2.0, both used unmodified. Dev-only: MPL-2.0 (lightningcss, axe-core), BlueOak-1.0.0, CC-BY-4.0 data (caniuse-lite), Python-2.0, CC0. No option was ruled out.

The options were laid out in a comparison page for the user, the Code Licence Guide (https://claude.ai/artifact/2jWJiLrZuBdCFyBMdgtEbo, private). The user chose Apache-2.0 for code and CC BY 4.0 for docs/, with Diede Slembrouck as copyright holder. AGPL-3.0 was considered and rejected; the reasons are in the decision log entry. Not legal advice: a lawyer check before the first outside release is recommended.

LICENSE is the unmodified Apache-2.0 text (appendix included). docs/LICENSE is a short header followed by the unmodified CC BY 4.0 legal code. NOTICE names the holder and both licences, and does not carry the product name, so the rename script never has to touch it.

2026-12-03: follow-up done. frontend/package.json and the root entry of package-lock.json now carry "license": "Apache-2.0" ("private": true stays). npm install --package-lock-only reproduced the same lockfile.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Code licensed under Apache-2.0 (LICENSE, NOTICE) and docs/ under CC BY 4.0 (docs/LICENSE). The decision, with AGPL-3.0 knowingly rejected, is in the playbook decision log, 2026-12-03, and README.md's licence section names both licences. The dependency check found no GPL; no dependency rules out the choice. Follow-ups not done here: an SPDX "license" field in frontend/package.json (it is "private": true today), a contributor agreement or DCO before the first outside contribution, and a lawyer check before the first outside release. Nothing committed.
<!-- SECTION:FINAL_SUMMARY:END -->
