---
id: doc-54
title: Architecture review - Web Push retries within the clock tolerance
type: other
created_date: '2026-12-27T17:44:28Z'
updated_date: '2026-12-27T17:44:28Z'
---
**P1 · Web Push retries within the clock tolerance**

Source `31f0427fe116cac4bf1649a788b1bd580e441534`.

**Evidence** at `9556295d7c6228937bf9503ee4cea9264b5eadaa`

ADR-205:140–156, task-447 AC 1 and implementation notes line 59. See `backend/app/recipients/push.py:54–56,133–140,176–177,204–212`.

**Counterexample**

The website clock is 30 seconds ahead. The platform records an acceptance, the person refuses ten seconds later, and the website retries the original acceptance. Its timestamp still sorts after the refusal. Task-447 fixed the general replay problem from doc-47, but the permitted clock difference leaves this case open.

**Acceptance criterion**

A previously processed acceptance must never reverse a subsequent refusal for the same person, brand, channel and purpose, even within the permitted minute. Preserve enough evidence to recognize that acceptance on replay. A genuinely new acceptance must remain possible.

**Scope**

The code acknowledges the clock risk. This requires a decision on replay identity. No live incident was verified.
