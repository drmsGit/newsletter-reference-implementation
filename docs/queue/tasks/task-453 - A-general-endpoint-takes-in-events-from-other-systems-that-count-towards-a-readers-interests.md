---
id: TASK-453
title: >-
  A general endpoint takes in events from other systems that count towards a
  reader's interests
status: To Do
assignee: []
created_date: '2026-12-27T12:31:00Z'
updated_date: '2026-12-27T18:28:37Z'
labels:
  - needs-adr
  - backend
dependencies: []
references:
  - backend/app/insight/router.py
  - backend/app/insight/service.py
type: decision
ordinal: 223425
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
**Why this exists.** A company's website often knows better than an email click what a reader is interested in: they opened an article on their own, or marked it as read. The platform cannot take that in. Decided by the user on 2026-12-27: a general API endpoint must exist through which another system sends in events that count towards a reader's interests. Which actions count, how many points they give and how fast they fade is each installation's choice, not part of the standard package. See the addendum of 2026-12-27 to [[ADR-142 — Autonomous Workflows and the Automation Boundary]].

**What exists today** (read in the code at aecc915, not run):
- `POST /insight/events` (`backend/app/insight/router.py`) stores an event, and a second call, `POST /insight/events/{event_id}/apply-signals`, turns it into interest. `engagement_events.delivery_execution_id` is required (`backend/app/insight/db_models.py`), so an event that did not come from a message cannot be stored.
- Only `click` and `open` produce interest (`_CONTENT_TIED_EVENT_TYPES`, `backend/app/insight/service.py`), and Settings refuses a contribution type the code does not know (`save_signal_tuning`, `backend/app/settings/service.py`).
- A retry with the same provider and event id is refused with 409, but the answer does not carry the stored event's id. If the second call was lost, the caller cannot finish scoring.
- The route does not check that the delivery belongs to the working brand, or that the message carried the named content. The provider webhook does check the content.
- `POST /recipients/preferences` is no substitute: it stores a declared preference (`manual`, half-life 180 days) with no event time and no protection against a repeat.

**What has to be decided:**
- where an event without a delivery is stored: the same table with an optional delivery, or one of its own;
- how an installation declares its own event types with points and a half-life, and whether that is a setting or a file it owns ([[ADR-201 — An Adopter's Setup Session Changes Only the Installation's Seams]]);
- how one call stores and scores, and how a retry stays safe;
- whose time counts, the event's or the arrival's (the webhook uses the arrival);
- how the caller names the reader: the CRM's id, or the reference a personal link answers with ([[ADR-206 — A Personal Link Recognises the Reader on the Company's Own Website]], not built);
- how it names the content, when one article on a website belongs to several records. [[ADR-182 — A Click Credits Content Only When the Link Names It]] still holds: only named content is credited;
- which permission it needs: `insight.write` is not checked per brand;
- what stops the same act counting twice when both the email provider and the website report it;
- that reading behaviour is personal data: which consent the caller must have before it sends an event.

**Not part of this:** what somebody bought, booked or downloaded. That belongs to the CRM ([[ADR-164 — Channel Feedback and Signals]] point 8). Conversions as an interest signal are task-84; the guide for connecting a website is task-413.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 An ADR or a dated addendum answers each point under "What has to be decided"
- [ ] #2 The decision shows with a worked example how an installation adds an event type of its own without changing the core
- [ ] #3 The decision states what a repeated and a late event do to the score
- [ ] #4 The decision states how a repeated event is recognised after the clean-up has removed the stored one, so that the score does not rise again
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
For the design: ADR-164 point 7 already describes a related path, conversions sent in by the company's own system, as an extension point that still needs a documented event contract. The design should say whether this endpoint is that path (task-84).

2026-12-27, added with the user from Codex doc-62: if a repeat is recognised only by the stored event, it counts again once the clean-up (task-438) has removed that event while its points still fade. A simple answer is to refuse events older than the period in which repeats can be recognised.
<!-- SECTION:NOTES:END -->
