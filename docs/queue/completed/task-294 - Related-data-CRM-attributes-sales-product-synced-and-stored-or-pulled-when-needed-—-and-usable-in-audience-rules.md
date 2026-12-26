---
id: TASK-294
title: >-
  Related data (CRM attributes, sales, product): synced and stored, or pulled
  when needed — and usable in audience rules?
status: Done
assignee: []
created_date: '2026-10-06T19:25:00Z'
updated_date: '2026-12-26 12:08'
labels:
  - backend
  - needs-adr
milestone: m-1
dependencies: []
type: decision
ordinal: 201250
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
**How related data — CRM attributes, sales and product data — gets into the platform, and whether audience rules can use it.** Split out of the task-293 audience-editor interview by the user on 2026-10-06: "this is about 'related data' so next to other attributes this also might cover sales / product data -> how do we get this data into the system. Is it synched into the platform and stored? or are those only pulled into the platform when needed. This will need architectural decision."

**The case that raised it** (the user, for client Condor): "anyone who is interested in beach content and departure airport FRA or BER", where *preferred departure airport* is an attribute synced from the CRM. The task-293 interview already decided that a rule field takes one or more values ("is one of") and that rules stay flat — values OR within a field, fields AND within a rule, rules OR across, exclusions subtract; this task decides which data such a field can read.

**What exists today:**
- `RecipientDB.attributes` (`backend/app/recipients/db_models.py:17`), a JSON column filled by the CRM sync; no audience rule reads it — rules know only language, status and category interest (`backend/app/audience/service.py`, `find_by_criteria`).
- [[ADR-120 — CRM as Customer Source of Truth]] and [[ADR-126 — Maintain Local Recipient Projection]]: the CRM owns the person; the platform keeps a projection.
- [[ADR-123 — Audience Ownership Depends on Reuse]]: long-lived reusable audiences belong in the CRM.
- [[ADR-052 — Delivery Layer Supports Multiple Audience Resolution Modes]]: references, queries, explicit lists.

**Questions for the session** (a starting list):
- Synced and stored (a projection, like the recipient itself) or pulled on demand from the source system when an audience resolves — and what that means for resolution time, offline sends, consistency and GDPR minimisation.
- Scope beyond recipient attributes: sales and product data (orders, bookings, products), which are relations, not fields on a person.
- Which data becomes usable in a rule, and who decides: declared (e.g. a declaration file with label and kind — one of / number / yes-no — proposed in the task-293 interview and parked) or discovered.
- Sensitive attributes (health, credit) and data minimisation (ADR-004, ADR-154).
- Relation to task-215 (criteria cannot express delivery history) and task-96 (engagement-driven suggestions).

**Until then** the task-293 audience editor works only with today's fields: language, status and category interest (decided 2026-10-06).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The way related data enters the platform is decided and recorded in an ADR
- [x] #2 Which related data audience rules may use, and how it is declared, is decided
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-10-06: overlaps task-120 ('Sales and transaction data from the CRM or DWH — probably a playbook chapter rather than an implementation'); read it in the same session.

2026-10-09: interview planned, not started. The plan, the first feedback on the pull-versus-store hypothesis and the full cluster and question list (A principle, B content time and merge context, C proof and privacy, D selection time and audience rules, E seams and operations) are written down in [[Related Data Access - design interview]] (docs/architecture/interview-prep). It runs when this task is picked up: re-verify the pre-read facts in that file, then start Cluster A question 1, one question at a time. Read task-119 and task-120 in the same session. Coupling: task-136 (retention) - carve out the retention of the values used in a send, because delivery records may have to copy merge values (ADR-183 point 7, ADR-154). Gap found: no task owns the content-side merge context (ADR-005, ADR-183 point 7, the drift table in playbook-strategy) - decide at the close whether to widen this task or file a sibling. Boundary: product data that feeds decision slots belongs to the content-selection design session.

2026-11-30: a second worked case, from a pilot prospect (named only in the user's private demo notes; the client is not named here on purpose). A regulated B2C business with several brands in one CRM, introducing a CDP that so far only exports static segments to its current email tool, where every export becomes a new segment someone wires into a journey by hand. The current email tool needs a local table for every field it uses, so much of the CRM is copied into it. The user asked which values must be stored in the platform, which stay in the CDP, and which are pulled before the send. The split drafted for the demo, using the Store / Carry / Pull patterns of [[Related Data Access - design interview]]:

- **Store (the minimal projection, ADR-121, ADR-126), needed at every send and fail-closed:** a composite customer identifier (brand key + customer number) as `external_id`, because the plain customer id is empty; the brand key as the brand membership; email address and opt-in/opt-out per brand and channel (ADR-163); first and last name (the source's salutation field is empty, so the formal salutation falls back to its generic case, ADR-199); and an account flag that probably marks protected or blocked accounts, stored as an exclusion. A regulated sender must keep blocked people out of personally addressed advertising, so this flag belongs in stage 3 of the ADR-163 exclusion stack, not in an audience rule. Today it has no home there: stage 3 reads only provider-sourced suppression (ADR-195), and until it does, the source can only withhold the person or send them as opted out. Mobile number and push settings come in later, as addressability, when those channels are live.
- **Leave in the CDP (selection time), handed over as a set of `external_id`s:** registration date, birthdate, play frequency, last and highest win, sales data, quotas. This is the "CRM answers who is in segment X once" shape from the interview's first feedback, and it already works as a push: an integration key fills an audience group through `POST /api/audience-groups/{id}/members/...` and fires the send within its ceiling (task-341).
- **Hand over as interests, not as raw data:** a per-person product ranking becomes category preferences (`POST /recipients/preferences`). This is the bridge from who to what, and it suggests the CDP's derived scores may matter more to the decision layer than its raw attributes.
- **Never into the platform:** credit-check status and identity-verification data (birth name, place of birth, nationality), plus regional data unless content ever differs by region. Minimisation is the argument against a "sync everything" projection.
- **Pull once per send (content time, global, not per person):** jackpot amounts, draw results. The cheapest version needs no pull mechanism at all: the source updates a content record through the content API just before the send. Per-person values (last win, current tickets) are Carry or per-person Pull, and sit close to transactional mail (ADR-195).
- **An SSO login key** the source uses for deep links into the profile and for unsubscribe: storing it makes the email tool hold a credential. The platform's own unsubscribe token (ADR-191) removes one use; profile deep links are better minted short-lived by the source. Neither Store nor Pull: a finding for the interview's cluster C (proof and privacy).

What this adds to the open decision: in this case nearly all selection data stays in the source, and the projection is smaller than `RecipientDB.attributes` invites. The one stored field the platform cannot enforce today is the blocking flag, which makes "a source-supplied exclusion in stage 3" a candidate requirement next to the attribute question.

2026-12-01: tier C (after the pilot's go-live, or only when a client asks or pays) in docs/business/ROADMAP-2027.md; ordinal moved to the new 4xxxxx range.

2026-12-02: moved from tier C to tier A (January–February 2027) by the user. The intake document for an implementation (task-420) asks for the master data a company must deliver, and its questions follow from this decision: which fields are stored, which stay in the source, which are carried or pulled. Without the minimum CRM fields an implementation cannot start. The client-specific mapping stays in the implementation project; the decision and the generic shape do not.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Decided with the user on 2026-12-26 in six questions and recorded in [[ADR-212 — Related Data Stays in the CRM Unless It Is Declared, Carried or Pulled]], accepted the same day. Data stays in the CRM unless four questions say otherwise; store, carry and pull are recognised and only store is built; stored fields are declared in a setup file with open or fixed values; audience rules may use those fields and groups from the CRM; an outdated group only warns; orders and sales get a guide. Builds: task-422, task-443 and the two tasks filed today. The blocking flag from the pilot case is covered by ADR-208's source block (task-437). Nothing was built here.
<!-- SECTION:FINAL_SUMMARY:END -->
