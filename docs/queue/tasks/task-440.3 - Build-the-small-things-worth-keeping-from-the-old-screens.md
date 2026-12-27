---
id: TASK-440.3
title: Build the small things worth keeping from the old screens
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-27 17:05'
updated_date: '2026-12-27 18:12'
labels:
  - frontend
  - backend
dependencies: []
parent_task_id: TASK-440
type: feature
ordinal: 201630
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Third step of task-440, approved by the user 2026-12-27. Approvals: a link to the campaign or send before deciding, and who asked. A planned send: see the exact email that will go out. Subject suggestions: earlier ones too. Audiences: people per group, and matches per rule. The person page: address, language, status, and what they opened and clicked. Sign-in: back to the page that was asked for. Each old screen goes once its part is built.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Every item is in the React client with a test
- [ ] #2 The old screens they came from are removed
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Part 1, the person page (approved by the user 2026-12-27): each mail is a block with the audience it was sent through, what was chosen for the person and why in plain words, and what they opened and clicked with the interest that raised. Address per channel, language and status at the top; the reason of an opt-out in the consent history. The separate decisions table goes. The strategy files turn their own stored reason into words. The old recipient list and page are removed; links from remaining old screens go to the client. Then the other parts, each with its old screen.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-27, agreed with the user: the person page answers why did this person get this in one place. Beside the audiences and decisions it already shows: per mail what they opened and clicked, and which interest that raised, in plain words. It replaces the old tables of single signals and decisions; developers keep the API.

2026-12-27: with each part, its old screen goes: campaigns, planning and sending, deliveries, audiences (adding by criteria included), recipients, approvals. Duplicating a campaign waits for task-408.

2026-12-27, part 1 built: the person page. Per mail: the audience, what was chosen and why in plain words, what they did and the interest it raised. The words come from the strategy that wrote the stored reason (explain in app/decision/strategies); what it cannot read is left out, never guessed. A choice made again since the mail went out does not explain the old mail. Which rule matched on the day is not recorded, so the page does not claim it. The decisions table went; the API keeps the decisions. The old recipient list and page are removed, their links go to the client. No ADR changes: ADR-120, ADR-126, ADR-163, ADR-085. Checked: 2784 server and 530 client tests, seven deliberate breaks caught, seen in the app on a copy of the dev data. Left in this task: approvals, a planned send's exact email, earlier subject suggestions, people per group and matches per rule, sign-in back to the asked page.
<!-- SECTION:NOTES:END -->
