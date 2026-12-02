---
id: TASK-408
title: >-
  The manager can rename a variant, duplicate it into another campaign, and
  duplicate a whole campaign into another brand
status: To Do
assignee: []
created_date: '2026-12-01T08:21:56Z'
updated_date: '2026-12-01T14:10:26Z'
labels:
  - frontend
  - nice-2027
dependencies: []
type: feature
ordinal: 220100
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
**[Feature]** Raised by the user on 2026-12-01, the day of the pilot demo: "I wanted to duplicate a variant but it immediately duplicated the variant in the same campaign/brand. It's called the same with a (copy) extension. I don't see a possibility to give that variant a new name. Also I thought we had an option to duplicate things into a different brand. Even the full campaign, but I don't see a duplicate campaign button. Did we not deploy that?"

**It was deployed, behind the API and in the frozen Jinja UI, and never carried into the manager app.** Three pieces, one gap each:

1. **Renaming a variant.** The server already takes a name: `PUT /campaigns/variants/{variant_id}` (`backend/app/campaigns/router.py:703`), and the client's `useSaveVariant` (`frontend/src/api/resources.ts:1063`) already sends `name` among its `changes`. No screen calls it with a name: `VariantEditor.tsx` saves only the brand profile (line 224) and the envelope fields (line 276). So a duplicate stays "… (copy)" for ever, and so does any variant created blank.

2. **Duplicating a variant somewhere else.** `useDuplicateVariant` (`frontend/src/api/resources.ts:722`) sends an empty body on purpose, so the server's rule applies: `keep` inside the variant's own campaign, which is the A/B arm case of task-229. `VariantDuplicate` (`backend/app/campaigns/models.py:321`) also accepts `target_campaign_id` (then `layout` by default, the weekly-newsletter case) and `name`, but the button offers neither. The empty-body reasoning in the client comment stays right for the *content mode*; target and name are the manager's choice and belong in the request. A variant copy never leaves its brand (`models.py:329`), and that rule is not reopened here: crossing brands is piece 3.

3. **Duplicating a campaign, also into another brand.** Built in task-50's line of work as `backend/app/campaigns/duplication.py`, exposed as `GET /campaigns/{campaign_id}/duplicate-options` and `POST /campaigns/{campaign_id}/duplicate` (`router.py:1004`, `1052`). Modes: `keep` (same brand, modules cite the same records), `copy` (other brand, records duplicated across, only with `content.manage` on the target) and `layout` (modules arrive unbound). The only screen for it is the Jinja wizard at `/ui/campaigns/{campaign_id}/duplicate` (`backend/app/frontend/router.py:1200`). Its docstring explains why it is two steps and not one button: a one-click copy produces a campaign that looks complete and is wrong in ways the manager cannot see (unpublished content refuses to send, slots resolve against a possibly empty catalogue, URLs point at the old brand). The manager's version must keep those two steps and show the response's report: `content_records_copied`, `url_carriers`, `overrides_carried` / `overrides_not_carried`, `decision_slots`.

**Why it matters beyond tidiness.** For the pilot prospect discussed on 2026-11-30, building an email once and carrying it to another brand is daily work (9 brands). The demo talk guide promises "Duplicate a campaign into another brand: Ready"; today that is true of the API only. The `url_carriers` list is the platform's answer to brand-specific links (no automatic domain rewriting; a link is set once per brand when its record is copied), so it has to be visible after the copy, not only in the JSON.

**Final-design pass before building** (CLAUDE.md): where the campaign duplicate starts (campaign list row, campaign detail, or both); whether the variant dialog and the campaign wizard share one component; how the cross-brand result switches the working brand to the target (ADR-172) or links to it; whether the rename sits in the variant editor's header or in the dialog only. Governing records: ADR-194 point 4 (profile on copy), ADR-172 (working brand), ADR-150 (permissions per target brand), task-312 (the Jinja wizard is frozen, so the manager is where this lives from now on).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A variant's name can be changed in the variant editor and is saved through the existing PUT /campaigns/variants/{variant_id}
- [ ] #2 Duplicate this variant lets the manager choose the target campaign (own campaign by default) and the copy's name before the copy is made
- [ ] #3 A campaign can be duplicated from the manager into its own or another brand, offering only the modes and brands GET /campaigns/{campaign_id}/duplicate-options returns
- [ ] #4 After a cross-brand copy the manager sees the copied content records and every link that came across verbatim (url_carriers), so none is missed
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-01: tier B (nice to have, along the way) in docs/business/ROADMAP-2027.md; ordinal moved to the 22xxxx range.
<!-- SECTION:NOTES:END -->
