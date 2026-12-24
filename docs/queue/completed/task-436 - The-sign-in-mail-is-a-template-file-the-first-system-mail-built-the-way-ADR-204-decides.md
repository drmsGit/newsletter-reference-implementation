---
id: TASK-436
title: >-
  The sign-in mail is a template file, the first system mail built the way
  ADR-204 decides
status: Done
assignee:
  - '@claude'
created_date: '2026-12-24 14:50'
updated_date: '2026-12-24 14:58'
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
- [x] #1 The sign-in mail's subject and text come from a template file in the repository, filled with the product name, the code and its lifetime; no mail text is left in deliver_code
- [x] #2 A missing template or a missing value ends as a failed delivery: nothing raises and the code is not disclosed
- [x] #3 The open points (file place and format, language, audit) are decided with the user and recorded here before the build
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Final-design pass held with the user, 2026-12-24. Decided:
- Place and format: one Jinja file per mail and language, subject and text together: backend/app/system_mail/templates/sign_in_code.en.html. Outside backend/app/templates, so retiring the Jinja UI (task-312) cannot remove it.
- Language: English only, the language in the file name; a second language is one more file plus a setting, not built.
- Audit: one entry per real attempt, system_mail.sent or system_mail.failed, actor system, subject the account, detail the kind of mail. Never the code. Bounded by the five codes per address in fifteen minutes, so ADR-153 point 6's flooding concern does not apply. The dev path sends nothing and writes nothing.
- Text: names the product, the code, its lifetime, and what to do if you did not ask for it. No link; the code is not in the subject.
Steps:
1. backend/app/system_mail/service.py: compose(mail, language, values) returns a RenderedArtifact; strict about missing values.
2. deliver_code composes from it inside its existing guard, then records the outcome in its own session (it runs after the response, with no session of its own). Provider and sender settings stay in auth until a second system mail exists.
3. Tests in backend/tests/test_system_mail.py, mutation-checked; full suite; ADR-204 addendum.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-24: 11 deliberate faults, each caught by backend/tests/test_system_mail.py; full backend suite 2372 passed. Not done: no real mail was sent (mock provider and a fake one only), so how it looks in a real inbox is unchecked until system. is verified at the provider.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
The sign-in mail comes from backend/app/system_mail/templates/sign_in_code.en.html, filled by app/system_mail/service.py compose(). It names the product and says what to do if you did not ask for it. A missing file or value ends as a failed delivery. Every real attempt writes one audit entry, sent or failed, for the account, without code or address. Decisions: ADR-204 addendum 2026-12-24. Verified by the new tests, mutation checks and the full suite; not seen in a real inbox.
<!-- SECTION:FINAL_SUMMARY:END -->
