---
id: doc-55
title: Architecture review - CRM updates must preserve Web Push subscriptions
type: other
created_date: '2026-12-27T17:44:30Z'
updated_date: '2026-12-27T17:44:30Z'
---
**P1 · CRM updates must preserve Web Push subscriptions**

Source `237605b5109c92954a62d44ace10dc30c6c3fe6a`.

**Evidence** at `9556295d7c6228937bf9503ee4cea9264b5eadaa`

ADR-205:161–176, task-448 AC 1–2. See `backend/app/recipients/service.py:363–365,387–415`, `backend/app/recipients/consent.py:515–518`, `backend/app/recipients/push.py:143–154,178–202` and `backend/app/delivery/providers/webpush.py:98–102`.

**Counterexample**

A browser is turned off. A CRM contact update submits the same push endpoint as an ordinary address. If that browser is the selected row, the generic upsert replaces the full subscription with a token and marks it active. This loses the delivery keys and the acceptance time used to prevent older sign-ups reclaiming the browser.

**Acceptance criterion**

Keep generic CRM address writes from replacing Web Push subscriptions. A repeated contact sync must preserve the subscription's keys, acceptance time, holder and expiry state. An older sign-up must still be rejected after the sync.

**Scope**

The code permits this sequence. Whether any live integration sends the endpoint this way is unknown.
