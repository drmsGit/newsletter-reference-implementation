---
id: TASK-431
title: >-
  Web Push: a send no device accepted keeps no per-device results, against
  ADR-205 point 4
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-15 14:09'
updated_date: '2026-12-15 14:23'
labels:
  - backend
milestone: m-3
dependencies: []
type: bug
ordinal: 100200
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Found 2026-12-15 by Codex's regression test 1159aa7 (codex-intake by hand; proposal in .claude/codex-intake/PROPOSALS.md, 2026-12-15). A gap in task-427 (Done) against ADR-205 point 4.

**What happens.** ADR-205 point 4 says each address's result is recorded in the execution's `delivery_record`, with no exception for a send that nobody received. The code writes the per-address list only inside `if result.success:` (`backend/app/delivery/service.py:1544-1570`). The uncertain branch leaves earlier with `continue` (`service.py:1529-1537`), and a plain failure skips the success block. So when a person's laptop answers 410 and their phone fails or goes uncertain, the execution correctly reads `failed` or `uncertain`, and the laptop's address is correctly marked expired (`service.py:1521-1525`), but which device answered what is lost.

**Decided 2026-12-15 (the user, at triage):** a failed or uncertain fan-out execution gets a `delivery_record` holding only the `addresses` list, nothing else. The full ADR-183 record (snapshot, fingerprint, picks, personal) stays what a sent message carries: what this person got. This fits ADR-205's wording as written, so no addendum is needed. Not chosen: the full record for every send (it blurs ADR-183's meaning), or an addendum dropping the requirement.

**Readers that must not take a devices-only record for a sent message.** `content_figures` filters on `status == "sent"` (`backend/app/content/kpis.py:47-52`), and the reconstruction refuses anything not sent (`service.py:1645-1650`), so both are safe. `sent_content_ids` (`service.py:1700-1718`) checks only that a record exists and then reads `record.get("snapshot_id")`, so it must also check the execution was sent, or the record carries a snapshot. Look for other readers before building (grep for delivery_record across backend/app and the API schemas the client sees).

**Evidence.** `backend/tests/test_webpush_delivery_record.py` on `origin/codex/regression-tests` (1159aa7): both cases fail on main 2fed52f with an empty address map. Take it by path; it lands together with the fix, failing test first.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A fan-out execution that ends failed or uncertain keeps one entry per address in its delivery_record: gone, failed or uncertain, with the provider message
- [ ] #2 Such a record holds only the addresses list; a sent execution's record is unchanged
- [ ] #3 Nothing that reads delivery_record treats a devices-only record as a sent message; sent_content_ids returns None for it
- [ ] #4 Codex's test from 1159aa7 passes, fails again with the fix removed, and the full backend suite passes
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. Land Codex's test (1159aa7, test_webpush_delivery_record.py) by path, as its own commit, failing until the fix.
2. backend/app/delivery/service.py send loop: build the per-address list once when fan_out, before the uncertain branch. Uncertain and failed fan-out executions get delivery_record = {addresses: [...]} and nothing else (replaced wholesale, so a retry describes its own attempt); the sent path keeps its full ADR-183 record with the same list. Pick-one channels unchanged.
3. sent_content_ids: return None unless the execution was sent, like the reconstruction does; add a test that a devices-only record credits no content.
4. Mutation-check both changes; full backend suite gated on the exit code; ruff.
<!-- SECTION:PLAN:END -->
