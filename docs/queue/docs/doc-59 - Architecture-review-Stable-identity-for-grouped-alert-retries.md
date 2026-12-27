---
id: doc-59
title: Architecture review - Stable identity for grouped alert retries
type: other
created_date: '2026-12-27T17:44:37Z'
updated_date: '2026-12-27T17:44:37Z'
---
**P2 · Stable identity for grouped alert retries**

Source `53666ee5d1282572dcb664f05a454e4ed7d53bc9`.

**Evidence** at `9556295d7c6228937bf9503ee4cea9264b5eadaa`

ADR-204:147, ADR-213:211, task-127.10 implementation plan point 5. See `backend/app/delivery/notices.py:57–65,123–133,169–196,199–217` and `backend/app/system_mail/transport.py:65–79`.

**Counterexample**

A combined standing-still alert for sends A and B reaches the provider but its response is lost. A resumes before retry. The open notices are regrouped, and B alone yields a different key from A plus B. The operator may receive B's alert twice. Task-451 closes obsolete alerts but does not preserve the identity of this combined attempt.

**Acceptance criterion**

Define how to reconcile resolved incidents with a possible prior delivery. Preserve the exact message and key for any safe replay, or retain an uncertain outcome. Never send the remaining subset under a fresh key as an automatic retry of the original. Recheck the operator's brand permission before retrying.

**Scope**

This depends on an ambiguous provider response and a change to the grouped notices.
