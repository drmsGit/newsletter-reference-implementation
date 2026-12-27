---
id: doc-57
title: Architecture review - Web Push ownership changes during delivery
type: other
created_date: '2026-12-27T17:44:34Z'
updated_date: '2026-12-27T17:44:34Z'
---
**P1 · Web Push ownership changes during delivery**

Source `5dccbe62701ebc95006531f12e82de31871f9033`.

**Evidence** at `9556295d7c6228937bf9503ee4cea9264b5eadaa`

ADR-205:75–77,169–171, task-127.9:42–46 and task-127.2 AC 2. See `backend/app/delivery/service.py:1294–1305,1390–1404,1573–1579,1687–1696` and `backend/app/recipients/push.py:195–202,220–227`.

**Counterexample**

Alice's browser is eligible at the start of a 500-person portion. Before Alice's group of 100 starts, Bob takes over the browser. The previous row is marked invalid, but the worker refreshes previously selected rows by ID and still passes the old target value to the provider. Bob could see Alice's notification.

**Acceptance criterion**

At group refresh, discard endpoints that have expired, changed holder or become invalid. A transfer or browser unsubscribe committed before the group begins must prevent that notification. Keep any other eligible devices and record why the affected destination was skipped.

**Scope**

The worker now checks each portion. This case is inside one portion. Actual receipt depends on the browser subscription remaining usable.
