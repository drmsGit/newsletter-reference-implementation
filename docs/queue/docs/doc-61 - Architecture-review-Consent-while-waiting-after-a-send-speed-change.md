---
id: doc-61
title: Architecture review - Consent while waiting after a send speed change
type: other
created_date: '2026-12-27T17:44:41Z'
updated_date: '2026-12-27T17:44:41Z'
---
**P1 · Consent while waiting after a send speed change**

Source `ff2da9a70f76fd72b1ddcaaa73bd368382dcd8c0`.

**Evidence** at `9556295d7c6228937bf9503ee4cea9264b5eadaa`

ADR-213:395–419, task-127.6 plan point 3. See `backend/app/delivery/pace.py:36–67`, `backend/app/delivery/service.py:1390–1404,1621–1650` and `backend/app/settings/service.py:430–433`.

**Counterexample**

A 100-mail call finishes at a high configured speed. The administrator lowers the limit to 60 per hour. The next turn can wait nearly 100 minutes because the calculation charges the last 100 mails at the new speed. The worker checks elapsed time after handing over the next mail. Someone who opted out during the wait can still receive it.

**Acceptance criterion**

Enforce the intended one-minute eligibility refresh before handover when waiting consumes the turn. Recheck opted-out recipients and give other sends a turn. Decide how to account for a completed batch across a speed change without applying the full new delay retroactively.

**Scope**

The 100 minutes follow from the pacing formula. The separate fix `30f40a80527940ec0fde83821e4a300776748178` resizes the waiting batch but leaves the previous call's cost and check order unchanged.
