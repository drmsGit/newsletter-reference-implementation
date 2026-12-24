---
id: TASK-436
title: >-
  The sign-in mail is a template file, the first system mail built the way
  ADR-204 decides
status: To Do
assignee: []
created_date: '2026-12-24 14:50'
updated_date: '2026-12-24 14:50'
labels:
  - backend
milestone: m-1
dependencies: []
type: feature
ordinal: 200800
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
[[ADR-204 — System Mail Is Written in Code, Sent by the Platform and Kept on Its Own Sender]] point 3 (Accepted 2026-12-13) decides that every system email is a dev-owned template file in the repository, and names this as its first build step: moving the sign-in mail out of `deliver_code`. task-123 recorded it as "not yet a task"; the user asked for it on 2026-12-24, when task-76 (the SMTP adapter) was put back on demand.

**What is there today.** `deliver_code` (`backend/app/auth/service.py`) builds the mail inline: a fixed subject and two HTML paragraphs with the code and `CODE_TTL_MINUTES`. The product name is not in it, so a person who receives it cannot tell which system it opens. The language is English in code. The sender comes from `system_mail_from()` and the provider from `system_mail_provider()`, in the same module.

**Why it matters.** Sign-in is the first system mail and not the last: approval notifications and AI alerts are meant to follow (playbook 2026-08-02, entry 13). Without one place and one shape, the second mail would copy inline HTML.

**What must not change.** `deliver_code` never raises, and its three outcomes stay (dev_not_attempted, sent, failed): the difference between the last two is a closed sign-in disclosure (gate 4b). A template that is missing or cannot be filled must end as failed, never as an error and never by showing the code. Sending stays in the background after the response (task-5). Managers cannot edit system mail.

**Left open by ADR-204 for the final-design pass:** where the files live and their format, how the language is chosen, and what the audit record holds. ADR-204 says every system-mail send is in the audit record; today only a successful sign-in is audited, and the sending of a code, or its failure, is only in the server log. [[ADR-153 — Audit and Accountability]] point 6 warns against one row per unauthenticated attempt, so the two have to be weighed together.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The sign-in mail's subject and text come from a template file in the repository, filled with the product name, the code and its lifetime; no mail text is left in deliver_code
- [ ] #2 A missing template or a missing value ends as a failed delivery: nothing raises and the code is not disclosed
- [ ] #3 The open points (file place and format, language, audit) are decided with the user and recorded here before the build
<!-- AC:END -->
