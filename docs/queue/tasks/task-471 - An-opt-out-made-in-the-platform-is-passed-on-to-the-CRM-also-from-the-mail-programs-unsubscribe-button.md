---
id: TASK-471
title: >-
  An opt-out made in the platform is passed on to the CRM, also from the mail
  program's unsubscribe button
status: To Do
assignee: []
created_date: '2027-01-01 16:15'
updated_date: '2027-01-01 16:20'
labels:
  - backend
dependencies:
  - TASK-409
references:
  - backend/app/subscriptions/service.py
  - backend/app/recipients/service.py
type: feature
ordinal: 202210
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
**[Feature]** Asked for by the user on 2027-01-01: a List-Unsubscribe header in the mail, and a process for what happens when someone uses that button instead of the unsubscribe page.

**What already exists (ADR-191, checked 2027-01-01).** Every marketing mail carries `List-Unsubscribe` and `List-Unsubscribe-Post` (`backend/app/delivery/providers/resend.py`, `_payload`). The button in the mail program opts the person out at once, from marketing by email of the brand that sent it. The visible link opens a page with a confirm button and ends in the same function (`unsubscribe` in `backend/app/subscriptions/service.py`). Both write the same consent event, with source `unsubscribe`, reason `unsubscribed` and the delivery it came from. The next send leaves the person out, and the campaign results count it.

**What is missing.** The process ends inside the platform. The CRM is not told; the opt-out only shows as a difference in the consent drift list (`page_consent_drift` in `backend/app/recipients/service.py`) until someone acts on it. ADR-191 left this to task-135, which is done without it: ADR-208 covers pauses and reason codes, not passing opt-outs on. task-128 is archived. ADR-202 decides the way (contract item b, write a consent; point 5, the outbox), and task-409 builds the adapter and the outbox for double opt-in, but its criteria do not name opt-outs. So no open task covers it.

**Why it matters.** The CRM still holds the old yes. By ADR-163 a CRM yes written after an opt-out wins. A routine contact update that carries `opted_in` (`create_recipient` in `backend/app/recipients/service.py`) therefore differs from the opt-out in force, is written, and the person gets mail again without having asked for it. After a bounce or complaint only the recorded consent flips; the send stays blocked (ADR-195 point 2). Found by reading the code, not reproduced. Other systems that send from the CRM's data would also keep writing to the person.

**Scope.** Every opt-out the platform writes itself is passed on the same way: the button, the page (also with "everything from the company", which covers push), and a bounce or complaint. Turning push off in the browser writes no opt-out; it only expires the address (ADR-205 point 5). The button must not get a path of its own.

**Decided by the user on 2027-01-01** (ADR-163, addendum of that day): until the CRM has confirmed the opt-out, a yes from the CRM does not lift it. Afterwards a later CRM yes wins, as before. A new yes by the person always counts.

**For the final-design pass:** what counts as confirmed, also in an installation without a CRM adapter; how a new yes given through the CRM is told apart from an old one, since neither CRM call carries the time of the yes; whether the ignored yes is still recorded and how the answer names it; and that ADR-202 item b names only status, source, time and event ID, while this also needs brand, channel, purpose and reason.

**Not part of this:** the page where a person chooses what they get (task-348), the stored company-wide refusal (task-437), and the drift list that keeps a confirmed opt-out (task-466, a bug of its own).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 An opt-out through the mail program's button reaches the CRM with brand, channel, purpose, reason, time and the consent event ID
- [ ] #2 While the CRM cannot be reached the person is opted out in the platform at once, and the call is retried and shown as failed after the last try (ADR-202 point 5)
- [ ] #3 A CRM yes that arrives before the CRM has taken the opt-out is handled as decided, with a test for the contact call and for the consent sync
- [ ] #4 A new yes by the person after the opt-out still counts
- [ ] #5 Once the CRM has taken the opt-out it is no longer on the drift list
- [ ] #6 An opt-out through the page (each brand and channel it covers) and a bounce or complaint reach it the same way
- [ ] #7 ADR-191 has an addendum that says task-471 passes the opt-out on
<!-- AC:END -->
