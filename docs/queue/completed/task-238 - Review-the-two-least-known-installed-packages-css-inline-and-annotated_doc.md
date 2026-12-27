---
id: TASK-238
title: 'Review the two least-known installed packages: css-inline and annotated_doc'
status: Done
assignee:
  - '@claude'
created_date: '2026-10-01T21:26:00Z'
updated_date: '2026-12-27 14:49'
labels:
  - backend
milestone: m-1
dependencies: []
priority: p3
type: chore
ordinal: 201000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
🟡 **[Chore] — low priority, one-time provenance check.** The 2026-10-01 dependency sweep found every installed Python package to be an established name except two that deserve one look. **`css-inline` 0.21.0** is a direct dependency (`app/rendering/service.py` imports it) and processes newsletter HTML. It is a Rust-compiled wheel, so what runs is a binary and not readable Python, and it has a small maintainer base. It is real and long-standing, so this is a trust-and-maintenance question and not a name-confusion one: who maintains it, how recently it released, whether it is signed or has a public build pipeline, and whether a pure-Python alternative is worth the cost. **`annotated_doc` 0.0.4** arrives transitively (not in `requirements.txt`, not imported by us) and looks like a FastAPI-ecosystem package; confirm which parent requires it and that the PyPI project links to the expected repository. Also worth one pass when the lock exists (task-235): the frontend names `@exodus/bytes`, `obug`, `@bramus/specificity`, `uri-js-replace`, `cookie-es` and `index-to-position` are unfamiliar but all enter through known parents (jsdom, vitest, openapi-typescript) and are dev-only, so they are the lowest concern.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 For css-inline: maintainer, release cadence, repository and build provenance are recorded, with a keep or replace verdict
- [x] #2 For annotated_doc: the requiring parent package and the PyPI-to-repository link are confirmed
- [x] #3 The outcome is recorded on this task; no inventory file is added to docs unless the user asks
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. Read how both packages are used and locked. 2. Check maintainer, releases, repository, build proof and security notices at PyPI and GitHub. 3. Try the notices and the default settings on the installed version. 4. Record the verdict; a fix waits for the user's yes.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-01: tier A (must be done by summer 2027) in docs/business/ROADMAP-2027.md; ordinal and milestone set from its timeline.

2026-12-27, provenance review (nothing changed in the code).

css-inline 0.21.0. Maintainer: Dmitry Dygalo (GitHub Stranger6667), in practice one person (1216 commits; the next human contributor has 24). Repository github.com/Stranger6667/css-inline, since June 2020, not archived, 73 releases, the latest 1.0.3 on 2026-12-27; PyPI links to it. Build: public GitHub Actions workflow (python-release.yml), but PyPI holds no signed proof for any of the 16 files of 0.21.0, so nothing ties the binary to that source. Our lock pins the hashes, so the file cannot change afterwards. The wheel lists its 169 components (SBOM).

Verdict: keep, and update to 1.0.3 or later as its own change. Two published notices cover 0.21.0, both medium, both markup injection in the output: GHSA-jh54-c7gc-mvcc (class attribute, fixed in 0.22.0) and GHSA-43qc-cf67-gr85 (escaped CSS property names, fixed in 1.0.3; reproduced on the installed 0.21.0). Not reachable today as far as read: templates come from the repository, text is escaped, no template puts a typed value in a class, and brand values are checked in full against patterns without backslash or angle bracket (backend/app/brand_profiles/service.py:91-98). CI's pip-audit does not report them: the OSV database returned nothing for 0.21.0 on this date. 1.0.0 is a breaking release (option names, and media rules are kept by default), so the update needs a comparison of the mails before and after; stored delivery hashes may no longer match (ADR-183).

Second finding: backend/app/rendering/service.py:62 creates CSSInliner() with its defaults, and in 0.21.0 these load every linked stylesheet, from the web and from the server's disk (reproduced locally: a request was made, and a local file was read). A link that cannot be loaded makes the render fail. No template has such a link, and typed text cannot make one, so it is a trap for an adopter's own template and not an open hole. load_remote_stylesheets=False stops it; the 14 email templates came out identical with it. In 1.0.0 and later not loading is the default.

annotated-doc 0.0.4. Required by fastapi only (pip show, and the via note in the lock). PyPI links to github.com/fastapi/annotated-doc, by Sebastián Ramírez, FastAPI's author; both files carry a signed proof from that repository's publish.yml. 39 lines of readable Python that only hold a text. Keep.

Frontend names: @exodus/bytes, @bramus/specificity (jsdom), obug (vitest), uri-js-replace and index-to-position (openapi-typescript) are dev-only. cookie-es 3.1.1 is NOT dev-only, as the description says: it comes with react-router and is a runtime dependency. Known parent, no action.

2026-12-27, fixed with the user's yes. Loading linked stylesheets is off (its own commit), then css-inline 1.0.3 with link_tags=remove and keep_uninlined_css=none. 30 sample mails (every template, two looks, and all together) are byte for byte the same before and after, so stored delivery hashes keep matching for these. All 20 files of 1.0.3 at PyPI have the same hash as the files the public workflow put on the GitHub release; PyPI itself still has no signed proof. Every checkout needs the new lock installed: venv/bin/pip install --require-hashes -r requirements.txt in backend/.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Both packages stay. annotated-doc comes with FastAPI, by its author, with a signed origin. css-inline is essentially one person's project, updated from 0.21.0 to 1.0.3 for two medium notices, and it no longer loads stylesheets a template links to. Verified: mails unchanged, the old version fails the new test, full suite in six parts and in one database.
<!-- SECTION:FINAL_SUMMARY:END -->
