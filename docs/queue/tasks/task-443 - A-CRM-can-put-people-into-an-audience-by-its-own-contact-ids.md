---
id: TASK-443
title: A CRM can put people into an audience by its own contact ids
status: To Do
assignee: []
created_date: '2026-12-26T09:24:00Z'
updated_date: '2026-12-27T18:28:37Z'
labels:
  - backend
  - nice-2027
dependencies: []
type: feature
ordinal: 221920
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Decided with the user on 2026-12-26 (task-119, point 3 of the list of what the package promises other systems; [[ADR-142 — Autonomous Workflows and the Automation Boundary]], addendum 2026-12-26).

**Today.** Adding by the CRM's contact id works in one place only: `POST /api/audience-groups/{group_id}/members/paste`, made for the audience screen, matches `external_id` or an email address (`_resolve_paste`, `backend/app/audience/service.py`) and needs `audiences.pin`. Its answer counts the unknown entries without naming them; `paste-preview` names them. The bulk call `POST .../members` and adding or removing one person take the platform's own recipient id. So **nothing removes a person by the CRM's id**: the caller must first call `GET /recipients/{external_id}` per person, which needs `recipients.manage`, a permission to edit contacts, only to translate a number.

**Wanted.** The caller names people by their external id, for removing as well as adding, through calls meant for other systems.

**For the final-design pass:** whether the existing routes take either kind of id, new ones are added, or the paste call is documented for this and only a removal is built; how unknown ids are named in the answer; and whether removing several people at once comes with it. The reader-queue trial of 2026-12-24 met the same gap: adding works in bulk, removing only one by one. task-89 (remove by criteria) is a neighbour, not the same thing.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A caller holding only audiences.pin can add people to an audience and remove them by the CRM's contact id
- [ ] #2 Ids the platform does not know are reported back, and the known ones are still applied
- [ ] #3 Ids are matched whole and exactly and never read as an email address, also when an id contains @, a space or a comma
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-27, added with the user from Codex doc-53: _resolve_paste (backend/app/audience/service.py) takes every entry with @ for an email address, and parse_paste splits at spaces, commas and semicolons. A CRM that uses email addresses as ids could reach the wrong person. This rules out documenting the paste call for this purpose.
<!-- SECTION:NOTES:END -->
