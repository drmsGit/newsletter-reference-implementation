---
type: adr
status: accepted
topic:
  - architecture
  - frontend
created: 2026-12-25
modified: 2026-12-25
source:
  - "Decided by the user in a chat session, 2026-12-25 (task-312)"
  - "The user's position of 2026-12-13, recorded on task-312"
depends_on:
  - "[[ADR-150 — Tenancy and Access Model]]"
  - "[[ADR-168 — The Manager SPA Authenticates With Its Session Cookie]]"
  - "[[ADR-170 — The Manager Client Is a Plain React SPA, Not Next.js]]"
---

## Status
Accepted

## Context

**The platform has two manager interfaces.** The React client is the one being built. The older one is rendered on the server with Jinja templates, under `/ui`. [[ADR-170 — The Manager Client Is a Plain React SPA, Not Next.js]] decides the React client. It does not decide the end of the old one, and no other record does.

**The old interface is frozen.** `backend/tests/test_jinja_freeze.py` holds the exact list of its routes (read on 2026-12-25, not run). A new route fails the test. A listed route that no longer exists fails it too. So the list can only shrink, unless somebody adds to it openly.

**Keeping both costs something.** Each pair of screens is a rule that can drift apart. Task-312 names two places where they already differ.

**The option offered and not chosen:** removing everything at once, after the last screen is covered. It is simpler to follow, but the duplicates would stay longer.

## Decision

### Decided by the user, 2026-12-25

**1. The Jinja interface goes as soon as possible.**

**2. An old screen is deleted when one of two things is true.**

- **Its React version exists.**
- **A clear note says what is to be built in its place.**

**3. It goes screen by screen,** not all at once.

**4. It starts with an inventory:** every frozen `/ui` route against the React routes.

### Proposed by the session, not confirmed by the user

**5. Each deletion removes its routes from the freeze list in the same commit.** The test already forces this.

## Consequences

### Positive

- **Duplicates disappear one at a time,** and with them the rules that can drift apart.
- **Each step is small** and can be checked by itself.
- **The existing test measures progress.** The list gets shorter with every deleted screen.
- **Nothing disappears silently.** A screen without a successor leaves a note.

### Negative

- **For a while the old interface has gaps.** Links between old screens can break as their neighbours go.
- **A screen can go before its replacement exists,** if a note is there. Until it is built, that work is possible only through the API, if at all.
- **There is no end date,** so the last few screens can linger.
- **The inventory is work before anything is deleted.**

## Notes

- **Accepted by the user on 2026-12-25. Nothing is deleted yet.** The inventory and a final-design pass come first.
- **This complements ADR-170 and supersedes nothing.**
- **No date is set.**
- **The inventory has a dated start:** `docs/react-migration-inventory.md`, swept on 2026-09-19. It lists what each route does, and which rules lived only in the old interface. It must be checked again against today's code.
- **System mails are safe.** Their templates are kept outside the folder of the old pages for this reason ([[ADR-204 — System Mail Is Written in Code, Sent by the Platform and Kept on Its Own Sender]]).
- **The docstring of the freeze test becomes out of date.** It says that no ADR records the retirement. That is for the build to correct.
- **Not decided here, for the inventory.**
  - The old sign-in, users and roles pages. React has routes for all three (`frontend/src/App.tsx`), but whether they cover everything has not been checked.
  - The switch that turns access control on or off. [[ADR-150 — Tenancy and Access Model]] keeps it out of the React client on purpose, on the old page (`POST /ui/users/enforcement`). It says this retirement must decide where the switch goes, or keep that one page.
  - Where the note of point 2 is written.
  - Where `/` and old bookmarks lead once their screen is gone.
  - The order in which screens go.
- **Decision log:** `docs/playbook-strategy.md` §5, entry of 2026-12-25, point 6.

## Related ADRs

### Depends On
- [[ADR-150 — Tenancy and Access Model]] — the access-control switch that still lives on an old page.
- [[ADR-168 — The Manager SPA Authenticates With Its Session Cookie]] — how the React client signs in.
- [[ADR-170 — The Manager Client Is a Plain React SPA, Not Next.js]] — the client that takes over.

### Related
- [[ADR-204 — System Mail Is Written in Code, Sent by the Platform and Kept on Its Own Sender]] — templates that stay.
