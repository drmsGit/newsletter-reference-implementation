---
id: TASK-127.6
title: 'Send engine: a highest speed, and no shipped limit of 1000 people'
status: Done
assignee: []
created_date: '2026-12-26 16:52'
updated_date: '2026-12-27 12:21'
labels:
  - backend
dependencies:
  - TASK-127.2
documentation:
  - >-
    docs/architecture/ADR/ADR-213 — Large Sends Run in Portions Through a
    Worker.md
  - docs/architecture/interview-prep/Send Engine - final design pass.md
  - docs/how-to-choose-your-send-engine.md
parent_task_id: TASK-127
type: feature
ordinal: 200560
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
A company sets the highest speed in mails per hour, to stay within its provider's limit or to spread the clicks to its website. It applies across all workers and all running sends. The largest allowed audience stays a company setting; 1000 is our working default and is not one to ship, so an installation has to be asked for its own (the intake document, task-420). A speed per single send is left out on purpose.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 With a speed set, all workers together stay below it
- [x] #2 Without one, only the provider's own limit applies
- [x] #3 A new installation starts with a limit of 1000 people, and says where it matters that this is a safety limit to raise once the setup is tested
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Plan 2026-12-27, waiting for the user's yes. Governing record: ADR-213 (settings, and the 1000 that is not to ship); ADR-181 for the migration; ADR-153 for the audit of settings. One migration, 0056.

1. The setting: highest speed in mails per hour, for the whole company, empty by default (then only the provider's own limit applies, criterion 2). At least 60. Shown beside it what it means per minute and for 1,000 people, and that it is also what gives a small list time to stop. Counted are the messages of sends; test mails and system mails are not.
2. The shared pace: one row in a new table send_pace says when the last batch was handed over and how many it had. Before every hand-over a worker locks the row, sees whether enough time has passed at the speed set now, and takes its turn or waits. So any number of workers and sends share one speed, a changed setting counts at once, and a crash costs nothing. Waiting ends when a person stops the send or the worker is told to stop, and nobody is marked as being handed over while it waits. A repeat of the same batch does not count twice.
3. Smaller steps at a low speed. Batches: about ten a minute, so 100 mails a minute go out as 10 every six seconds and not as 100 at once; that is also what makes Stop useful. Portions: about one minute's mails, never more than 500, because consent is checked at the start of a portion and sends take turns by portion; with 500 people at 100 a minute an opt-out would wait five minutes, and a small send behind a large one too.
4. The time it takes at least, at the speed set, is said on the send screen before starting and in the progress while it runs. No estimate without a speed.
5. The largest audience is asked for (criterion 3): a new database has none, and until an administrator sets it in Settings, planning and starting a send are refused with a sentence that says so. An installation that exists keeps what it has: the migration writes 1000 where nothing was stored. The demo data sets 1000 itself. Test mails still work. The intake document (task-420) gets both questions in a note. An integration's own limit can be set only once this one is.
6. Files: settings (service, router, models), delivery/handover.py, delivery/service.py, delivery/queue.py, a new delivery/pace.py, delivery/db_models.py, migration 0056, auth/integrations.py, demo reset and seed, the old settings page only so far that it does not break, Settings.tsx, SendVariant.tsx, SendProgress.tsx, regenerated types, guide, reference deployment, code map, addendum to ADR-213.
7. Tests first: several real workers together against the clock, the setting changed while it runs, stop while waiting, no setting; deliberate breaks; full suite in parts and in one database; live try with 1,000 people at 100 a minute, stopped after a minute.

What could break: every test and script that relied on 1000 without storing it; the quiet-send alert (30 minutes) stays correct, because at 60 an hour there is still one mail a minute.

Left out, as decided: a speed for one single send. Also left out: different speeds per channel or provider.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-27, from the user while building task-127.4: a company with 1000 subscribers feels a wrong send differently from one with 500000, and a send that small is over within seconds, so Stop has no use there without a highest speed. When this is built: consider the speed in mails per minute as well as per hour, and say in the setting's text that it is also what gives a small list time to stop.

2026-12-27, decided by the user when shown the plan: the limit of 1000 STAYS the default of a new installation. A company connects its CRM and tests first, which is the most critical moment for mailing the full database by mistake. The platform says that the limit has to be raised once they feel safe with the setup. This replaces point 5 of the plan (no limit until one is set) and the sentence in ADR-213 that 1000 is not the default to ship; the ADR gets an addendum. The note goes away once an administrator has saved a limit, whatever its size; the migration writes no value.

2026-12-27, built differently from the plan in one point: portions keep their size of 500. A worker hands its portion back after a minute when a speed is set, and the rest is taken anew. Consent is then checked again and other sends get their turn, also when the speed is lowered while a send runs, which smaller portions fixed at the start would not have covered. The screens say 'about', not 'at least': the first call does not wait and people can still be excluded.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
One highest speed in mails per hour for all sends and workers together, set in Settings, empty by default (pace.py, table send_pace, migration 0056). At a low speed the engine takes smaller steps, about ten calls a minute. The send screen and the progress say about how long it takes. A new installation keeps the limit of 1000 people per send and says that it is a safety limit until an administrator has saved one. Verified: full suite in six parts and in one database (2707 passed, 1 skipped), client 504 passed, every deliberate break caught. Live on scratch data: 1000 people at 6000 an hour with two workers, 100 mails a minute between them, stopped at 180, continued without a speed, 1000 different people mailed. Not verified: a real provider; not measured on a server (task-127.7).
<!-- SECTION:FINAL_SUMMARY:END -->
