---
type: adr
status: accepted
topic:
  - architecture
  - data-model
  - crm
  - audience
  - recipients
created: 2026-12-26
modified: 2026-12-26
source:
  - "[[Related Data Access - design interview]], Answers, decided by the user 2026-12-26, one question at a time (task-294)"
depends_on:
  - "[[ADR-120 — CRM as Customer Source of Truth]]"
  - "[[ADR-121 — Minimal Recipient Model]]"
  - "[[ADR-126 — Maintain Local Recipient Projection]]"
  - "[[ADR-163 — Per-Channel Consent and Addressability]]"
  - "[[ADR-188 — Audience Rules Are Flat, and May Read Engagement History]]"
  - "[[ADR-201 — An Adopter's Setup Session Changes Only the Installation's Seams]]"
---

## Status
Accepted

## Context

**A company knows more about a person than the platform holds:** a preferred departure airport, a customer tier, orders, service cases. Queue task-294 asks how such data gets in, and whether audience rules can use it. The case that raised it: "anyone who is interested in beach content and departure airport FRA or BER". The airport is a CRM attribute.

**Earlier records set the frame and left this open.**

- The CRM owns customer data, purchases included ([[ADR-120 — CRM as Customer Source of Truth]]). The platform may keep only the attributes it needs ([[ADR-126 — Maintain Local Recipient Projection]]).
- [[ADR-188 — Audience Rules Are Flat, and May Read Engagement History]] point 2 keeps related data out of audience rules until this decision.
- [[ADR-199 — Inline Personalisation Is a Brand's Expression Dictionary, Substituted After Escaping]] point 2 leaves typed attribute fields in texts for later.
- [[ADR-201 — An Adopter's Setup Session Changes Only the Installation's Seams]] expects a file that declares the stored CRM fields.

**What the code does today** (read on 2026-12-26, not run).

- **`RecipientDB.attributes` is a free JSON column.** `create_recipient` in `backend/app/recipients/service.py` replaces it as a whole on every call. The API and the old recipient pages show it. No audience rule, decision, text or send reads it.
- **A blocked field name refuses the whole call.** `validate_recipient_attributes`, in the same file, rejects names such as `invoice`, `phone` or `ticket`. It runs before anything is saved, so `POST /recipients/` answers 400 and saves neither the person nor a consent sent with them.
- **Rules know a fixed set of fields:** language, status, category interest and engagement (`CRITERIA_FIELDS` in `backend/app/audience/service.py`).

## Decision

### Where a piece of data goes

**1. Three ways are recognised, and only the first is built now.**

- **Store:** the CRM sends the value and the platform keeps it on the person.
- **Carry:** the value travels with the request to send.
- **Pull:** the platform fetches the value when a message needs it.

Only what is necessary is built. What is necessary depends on the business model and the use case.

**2. Four questions decide, in this order. The first "yes" settles it.**

| | Question | If yes |
|---|---|---|
| 1 | Is it sensitive (health, credit, identity data)? | Not stored on the person. If it is needed at all, the CRM does the choosing and hands over only the resulting group. |
| 2 | Are people chosen by it? | Stored, if managers build audiences with it in the platform. If the CRM can do the choosing, it hands over the group instead. |
| 3 | Does it belong to one event? | Carried with the request to send. |
| 4 | Is it only shown in the text, and does it change often? | Pulled, later. |

**3. If every answer is "no", it stays in the CRM.** That is the default. One exception: a value that rarely changes and appears in many emails, such as a customer tier, may be stored, as the first name is.

### Stored fields

**4. Every stored field is declared in a setup file** (task-422).

- **An entry names** the field as the CRM sends it, the label a manager sees, its kind, and whether audiences may use it.
- **The kinds are** text, one of a list, number, date, and yes/no. A number may be whole or decimal; there is no separate kind for decimals.
- **The file is checked at startup.** It is filled in from the intake document (task-420).
- **A developer changes it.** There is no screen for it.

**5. A field's values are open or fixed, chosen per field.**

- **Open:** the plain value is stored. Departure airport is text with length 3. A fixed list would need a change every time a departure was forgotten.
- **Fixed:** the entry lists the allowed values. This suits a few values that rarely change, such as a customer tier.

**6. A field that is not in the file is ignored and reported.** The person and their consent are saved. Refusing the call could lose an unsubscribe that arrives in it.

### Choosing people

**7. An audience rule may read a stored, declared field** if its entry allows audiences to use it. Anything else the CRM chooses by arrives as a group: the CRM puts the people into an audience (task-443; [[ADR-142 — Autonomous Workflows and the Automation Boundary]], addendum 2026-12-26). The platform does not ask the CRM for it.

**A rule may also ask whether a person is in such a group.** It is one more field of a rule, beside language and interests, for including and for leaving out (task-445). So "in the CRM's group and interested in beach" and "everyone except those who already bought" can both be written.

**8. An outdated group from the CRM warns. It never stops a send.**

- **The screens say when the group was last updated,** and warn once it is older than the company allows.
- **Consent, unsubscribes and pauses do not depend on the group.** They are checked at every send, however old the group is ([[ADR-163 — Per-Channel Consent and Addressability]] point 7, [[ADR-208 — A Pause Is an Event on the Person, With a Reason Code]]).

### Orders, sales and products

**9. The package has no order or sales tables. It has a guide** (task-120).

- **Choosing people by purchases** is a group from the CRM.
- **One order in one email** is carried data.
- **Products are content** (task-380).
- **Choosing content by what a person bought** is a company's own extension. The guide shows how to add it. If the guide cannot be written against the real seams, that is the finding.

## Consequences

### Positive

- **Little personal data is copied.** A value is stored only when someone declared it, for a reason the four questions name.
- **A new or misspelt CRM field cannot block a person or their consent.**
- **Managers can filter on CRM values** such as the departure airport, without a call to the CRM.
- **An upgrade does not touch a company's fields.** The file is one of the installation's seams under ADR-201.
- **A CRM outage does not stop a newsletter,** because no send waits for the CRM.

### Negative

- **A new field needs a developer.** A manager cannot add one.
- **Open values are not checked against a list.** A wrong airport code of the right length is stored as sent.
- **An ignored field is easy to miss** if nobody reads the report. Rules on it then find nobody.
- **A send can use an outdated group.** Someone who no longer belongs in it may get the mail, if they have agreed to mail.
- **Carried and pulled data do not work yet.** An order confirmation with its order lines has to wait.
- **Until the group field of point 7 is built, a group from the CRM cannot be combined with a rule.** People put into an audience are added to those its rules find, and only an exclusion rule takes people out again (`_resolve` in `backend/app/audience/service.py`).

## Notes

- **The user's idea for the pull, to be planned later:** a temporary table is filled before the send, and the send takes its values from it. A slow source then cannot hold up the send. The delivery record would still keep the values used (ADR-199 point 11).
- **Proposed with point 6, not objected to by the user:**
  - A value the field does not allow (too long, wrong kind, not in the fixed list) is treated the same way, and the old value is removed rather than kept.
  - The report names the field, never the value.
  - The setup check sends one test contact and shows what was ignored.
- **Proposed after the interview, not objected to by the user: an unknown `gender` is treated like point 6.** Today `validate_personal_fields` in `backend/app/recipients/service.py` refuses the whole call, a consent in it included. It would be ignored and reported, and the greeting uses its fallback. This changes a detail of ADR-199 point 2, which gets a dated addendum (task-446).
- **For the build of the group field:** which groups a rule may name. A group that is itself made of rules could refer back to the first one.
- **Suggested with point 8 and not taken up:** stopping a send when an outdated group is used to leave people out, and stopping sends nobody watches. Those only warn too. Where nobody is watching, the warning has to reach the monitoring page.
- **Missing for point 8:** a group records neither that it comes from the CRM nor when it was last confirmed as current (`AudienceGroupDB` in `backend/app/audience/db_models.py`). The pause log of ADR-208 is not built either.
- **A legal block is not a group.** It is a `source_block` on the person (ADR-208 point 4), so an outdated group cannot weaken it.
- **Two kinds of data follow their own records.** Consent, status, language, unsubscribes and signals stay local. That was not asked again. What a person bought belongs to the CRM ([[ADR-164 — Channel Feedback and Signals]] point 8).
- **Carry and pull need a design of their own.** Neither is in the CRM contract of [[ADR-202 — The CRM Sits Behind an Adapter Contract, Called Through an Outbox]].
- **Open, not decided here:**
  - When declared fields become usable in texts, through ADR-199's dictionary.
  - Who fills the temporary table, how old a value may be, what happens to a person without a row, and when the table is emptied.
  - What happens to the existing contents of the `attributes` column, and to the list of blocked names, when the file arrives.
  - How other systems confirm a group as current.
- **No supersession.** ADR-126 gets a dated addendum, not a successor.
- **Decision log:** `docs/playbook-strategy.md` §5, entry of 2026-12-26 on related data.

## Related ADRs

### Depends On
- [[ADR-120 — CRM as Customer Source of Truth]] — the CRM owns the data this record leaves there.
- [[ADR-121 — Minimal Recipient Model]] — its optional business fields are the kind of field the file declares.
- [[ADR-126 — Maintain Local Recipient Projection]] — the projection that stored fields join.
- [[ADR-163 — Per-Channel Consent and Addressability]] — the checks at every send.
- [[ADR-188 — Audience Rules Are Flat, and May Read Engagement History]] — the rule language that gains declared fields.
- [[ADR-201 — An Adopter's Setup Session Changes Only the Installation's Seams]] — the setup file is one of these seams.

### Related
- [[ADR-123 — Audience Ownership Depends on Reuse]] — long-lived audiences belong in the CRM.
- [[ADR-142 — Autonomous Workflows and the Automation Boundary]] — the CRM puts people into an audience.
- [[ADR-164 — Channel Feedback and Signals]] — what converted belongs to the CRM.
- [[ADR-176 — A Negative Decision Outranks a Positive One]] — the audience is resolved again at every send.
- [[ADR-199 — Inline Personalisation Is a Brand's Expression Dictionary, Substituted After Escaping]] — texts, and the values a delivery record keeps.
- [[ADR-202 — The CRM Sits Behind an Adapter Contract, Called Through an Outbox]] — the path between the CRM and the platform.
- [[ADR-208 — A Pause Is an Event on the Person, With a Reason Code]] — pauses and legal blocks.
