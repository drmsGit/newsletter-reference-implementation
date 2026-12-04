---
type: reference
status: draft
created: 2026-12-03
---

# Journeys and automated triggering — the answer

Written for task-373. Agencies and the pilot client asked: **"How do you do
journeys?"** and **"Can our CDP trigger sends automatically?"**
([[DEMO-2026-12-01]], `playbook-strategy.md` §5, 2026-12-01). This is the
answer to give in a talk and to keep in the playbook. Checked against the
code as of 2026-12-03.

## The short answer

1. **There is no journey canvas, on purpose.** The platform owns the actions:
   who may be mailed, what they get, and the record of it. The flow, meaning
   *when* and *because of what*, belongs to the system that already knows the
   customer: the CRM, the CDP, or an orchestrator such as n8n
   ([[ADR-142 — Autonomous Workflows and the Automation Boundary]],
   [[ADR-169 — Operational Flows Are Sequenced Variants, Not a Canvas]]).
2. **Triggers come from outside, through an integration key.** Each system
   has its own key, its own permissions per brand, and its own **ceiling**:
   up to that many recipients it may send unattended, above it a person
   approves first ([[ADR-166 — Inbound Machine Callers Are Authenticated Principals]]).
   This is built and tested (task-341).
3. **Every automated send goes through the same checks as a manual one.**
   Consent is checked per person at the moment of sending, along with
   suppression and the company's send cap. Every delivery is recorded and
   audited, with the integration named as the one who fired it.
4. **Multi-step sequences** (a welcome series, a reminder if not opened) are
   designed as a campaign's **ordered variants with follow-up rules** (ADR-169).
   That design is **not built yet** (task-299). Today a sequence runs as a
   few scheduled calls from the CDP or n8n. Section 3 has two examples.

## 1. What runs where

| Part | Where it runs | Built? |
|---|---|---|
| Knowing that something happened (signup, purchase, inactivity, a CDP segment) | CRM / CDP | the client's system |
| Deciding *when* to send, and repeating it | CDP, n8n, or a cron job | the client's system |
| Keeping the person and their consent current | CDP → `POST /recipients/`, `POST /recipients/{id}/consent` | yes |
| Putting a person into a group, or taking them out | CDP → audience group members API | yes |
| Who is in a group by rule: language, interest, *received / opened / clicked a send or campaign, within or more than N days* | the platform (audience rules, [[ADR-188 — Audience Rules Are Flat, and May Read Engagement History]]) | yes |
| Planning and firing a send, for now or for a set time | CDP or n8n → delivery API; scheduled sends fire when something calls `POST /delivery/process-due` | yes |
| Consent, suppression, the send cap, the ceiling, approvals | the platform, every time | yes |
| What each reader gets (personal picks, salutations) | the platform, per reader, at send time | yes |
| Opens and clicks back into interest scores | the platform, from the provider's webhook | yes |
| Telling the CRM about opens, clicks or unsubscribes | — | **no**. The CRM can read them through the API; nothing is pushed to it. |
| Follow-up rows ("if not opened after 3 days, send B") | the platform, per ADR-169 | **no** (task-299) |

## 2. How a trigger works today, step by step

An integration key with the right permissions does this, all over the REST
API. There is no special connector; n8n uses its plain HTTP node (ADR-142).

1. **Make sure the person exists and has consent.** `POST /recipients/`
   creates or updates them by CRM id. Writing consent needs its own
   permission (`recipients.consent`).
2. **Put them where the send will find them.** Either add them to a group
   (`POST /api/audience-groups/{id}/members/{recipient_id}`), or rely on a
   rule-based group that already matches them.
3. **Plan the send** of a prepared variant to that group, now or with a
   `scheduled_at` time. Planning freezes what will be sent.
4. **Fire it**, or let the next `process-due` call fire it when its time
   comes. At this moment the group is resolved again, consent is checked
   per person, and the personal picks are made.
5. **Ceiling.** If the group has more people than the key's ceiling, the
   send is **held**. It appears in Approvals, the caller gets "pending" and
   carries on, and nothing goes out until a person approves. The default
   ceiling is 0: every send is held until the company decides otherwise.

## 3. Two worked examples

Both use only what is built. **Neither has been run end to end yet.** The
first integration-fired send measured end to end is task-363
(January–February 2027).

### A welcome series after signup

The signup itself, and the double opt-in confirmation, happen in the
client's CDP or website for now. The platform's own double opt-in entry
point is decided in task-324 and built in task-409 (March–April 2027).

- **Setup, once:** two campaigns, *Welcome 1* and *Welcome 2 (day 3)*.
  They are separate campaigns because an engagement rule can point at one
  send or one campaign, not one variant. Two audience groups:
  - **Welcome 1 due:** people the CDP adds, **minus** everyone who already
    received any send of the campaign *Welcome 1*. A rule block can exclude, so the group
    empties itself and no one gets the mail twice.
  - **Welcome 2 due:** everyone who received the campaign *Welcome 1*
    **more than 3 days ago**, minus everyone who received the campaign
    *Welcome 2*.
- **When someone confirms:** the CDP creates the person with consent and
  adds them to *Welcome 1 due*.
- **Once a day** (n8n or cron): plan and fire *Welcome 1* to *Welcome 1
  due*, and *Welcome 2* to *Welcome 2 due*. The key's ceiling is set to, say,
  200, so a normal day goes out unattended and an unusual spike waits for a
  person.

Because the groups are computed from what was actually sent, a missed day
is caught up the next day, and a second run sends nothing twice. On a day
with nobody new, planning is refused with "0 consenting recipients —
nothing to send". The n8n flow has to treat that answer as "nothing to do"
and not as a failure.

### A re-engagement send

- **Group "Quiet readers":** everyone who received a newsletter in the last
  180 days, minus everyone who clicked one in the last 90 days.
- **Once a month**, the CDP or n8n plans and fires the campaign *We miss
  you* to that group. A third rule block takes out everyone who received
  *We miss you* in the last 90 days.
- If the group is larger than the ceiling, marketing approves it in
  Approvals. That is usually wanted for a send this size.

"Did **not** open" cannot be written as one rule yet (ADR-169, addendum
2026-10-06). The examples write it as *received, minus opened or clicked*,
using an exclude block.

## 4. What is not built, and where it is decided

| Not there | Why it matters | Task |
|---|---|---|
| Follow-up rows on a variant (ADR-169's sequences) | A series is set up as groups plus a schedule, not in one place on the campaign | task-299, tier C |
| A single-recipient trigger with payload, such as an order confirmation | Transactional sends: a consent model and sender reputation still need an ADR | task-134 |
| Double opt-in inside the platform | The signup lives in the CDP or website until then | task-324, task-409 |
| A scheduler of its own | Something outside calls `process-due`. That is deliberate: the client already runs one | — |
| A send worker | A send runs inside the HTTP call. Fine for small triggered sends; large sends need batching | task-363, task-127 |
| Planning twice is not idempotent | A caller that retries after a timeout can plan a second send | task-363 |
| Telling the CRM about opt-outs and engagement | The CRM has to read them through the API for now | task-135, task-128 |
| Frequency capping across sends | Nothing yet stops one person getting several automated mails a day | task-104, tier C |
| Push and in-app through the client's provider | Only email sends for real; push runs through the mock | implementation project, task-59 |
| A canvas | By design. Reconsidered only if a real case cannot be expressed with follow-ups **and** n8n cannot cover it (ADR-169) | — |

**For the pilot:** which CDP events trigger which sends is part of the
implementation project, not of the product before it (§5, 2026-12-01,
point 3). It goes into the intake document (task-420) as a list of triggers:
event, audience, variant, timing, and the ceiling for each key.
