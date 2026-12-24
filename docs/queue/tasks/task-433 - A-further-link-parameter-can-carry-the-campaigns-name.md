---
id: TASK-433
title: A further link parameter can carry the campaign's name
status: To Do
assignee: []
created_date: '2026-12-24 14:05'
labels:
  - backend
  - needs-adr
  - nice-2027
dependencies: []
type: feature
ordinal: 223450
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
**[Feature]** Raised by the user on 2026-12-24. A company wants its website to know which campaign a visitor came from, through a link parameter of its own, for example so that a page can show the course or series the email belongs to. The user's idea is to define it where the parameters for every link are defined, "like google parameters", as an attribute of the company's own.

**What is there today** (read in the code on 2026-12-24, not tried in a run):
- The brand profile's "Further link parameters" (`utm_extra`, `backend/app/brand_profiles/structure.py:65`) holds `key=value` pairs that go on every link a module renders. **Each value is fixed text,** the same for every campaign that uses the profile (`link_params`, `backend/app/brand_profiles/theme.py:44`).
- **Only `utm_campaign` and `utm_content` vary.** They are the campaign's and the variant's names as slugs, and the company cannot choose the parameter's name.
- **Workaround until this is built:** a website can read `utm_campaign`. It then depends on a parameter meant for statistics, which analytics or privacy tools may strip.

**Why the link cannot simply be typed with the parameter.** A content record can be used in several campaigns ([[ADR-013 — Content Reference Instead of Content Copy]]), so a link stored in the record cannot name one of them. The value has to be added when the email is rendered.

**The idea, to settle in the design pass:** a further link parameter may take the campaign's name as its value, written for example `series={campaign}`. The name of the placeholder, and whether the variant's name is offered too, are open. It must stay a short fixed list of non-personal values: [[ADR-199 — Inline Personalisation Is a Brand's Expression Dictionary, Substituted After Escaping]] point 9 keeps personal values out of links, and this does not change that. It needs a dated addendum to [[ADR-194 — Brand Profiles Carry an Email's Look, Texts and Legal Details]] (its third addendum of 2026-10-11 decides the link tags).

**What to keep in mind:**
- No parameters are added at all unless the profile sets `utm_source` (same addendum, point 3). A company that wants only its own parameter gets nothing. Whether that stays is part of the design pass.
- The value is frozen with the snapshot, so a renamed campaign changes new emails only. Two campaigns with the same name share a value, as with `utm_campaign`.
- Push links get no parameters today (`backend/app/rendering/frame.py:375-383`). [[ADR-206 — A Personal Link Recognises the Reader on the Company's Own Website]] needs a step on push links as well, so the two are best looked at together.
- It is separate from the personal code of ADR-206: this parameter says nothing about the reader.

**Related.** task-354 (link tags), task-366 (dynamic and personalised links).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A brand profile can define a link parameter with a name of its own whose value is the sending campaign's name, as a slug
- [ ] #2 Two campaigns using the same profile each send their own value on every module link in an email
- [ ] #3 Fixed further parameters, utm tags and nl_content behave as before, and the legal footer's links stay untouched
- [ ] #4 An unknown placeholder is refused when the profile is saved, with a clear message
- [ ] #5 The value is frozen with the snapshot, so a later rename does not change a planned or sent email
- [ ] #6 ADR-194 carries a dated addendum that records the decision
<!-- AC:END -->
