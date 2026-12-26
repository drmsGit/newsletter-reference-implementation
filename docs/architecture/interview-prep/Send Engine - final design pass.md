# Send Engine: final design pass

Started 2026-12-26 for task-127. **A draft: nothing here is decided until its
question below has an answer.** Decisions go into a new ADR; the explanation for
companies goes into a guide. Measurements and provider limits are in task-127's
notes and are not repeated here.

## What it is for

Mailings to 100,000 to 500,000 people are the normal case, and the pilot client
has over a million. The own platform starts small on the smallest server. One
engine serves all three, by settings and server size.

## The standard engine (proposed)

1. **Starting a send only queues it.** The scheduler, an external trigger or a
   person gets "accepted" at once and reads the progress separately. Nobody waits
   for the last mail, and small sends take the same path.
2. **A separate worker process does the sending**, from the same image as the
   app. The number of workers is a setting. The website and the manager stay
   usable during a large send.
3. **The queue is a table in PostgreSQL.** No Redis or other new component: the
   work is a few thousand portions per send, not millions of jobs, and each
   installation already runs and backs up PostgreSQL.
4. **The audience is split into portions.** A worker takes one, checks consent
   and exclusions for it, prepares the mails, records them as "sending", hands
   them over and records the results. Memory stays the same whatever the size.
5. **Provider batch calls where the provider has them**, one mail at a time where
   it does not. The adapter also states its rate limit, and the workers share it.
6. **The avoidable work goes**: two saves per portion instead of per person, no
   reloading after each save, module files not checked on each lookup, one ranking
   for a slot that does not depend on the person (task-234).

## What must stay true

- The audience is resolved when the send goes out (ADR-176 point 4).
- Consent is checked right before the provider (ADR-163 point 7). Today it is
  checked once at the start, so in an hour-long send a later opt-out is missed;
  checking per portion closes that.
- Nobody is mailed twice, and an unclear outcome is never resent (task-318,
  task-327).
- What each person got is recorded (ADR-183), without storing their HTML.
- The send path stays core, not something an installation rewrites (ADR-201).

## Questions, in order

1. ~~When are the mails prepared?~~ **Decided 2026-12-26, with the user: when the
   send starts.** Beforehand stays an option the guide explains, for companies
   with a large audience whose last mail has to be out in under 30 minutes. For
   everyone else the answer is a faster server. The pilot client's servers are
   not known yet.
2. ~~A batch call gets no answer: may it be repeated?~~ **Decided 2026-12-26, with
   the user: yes, where it is safe.** Where the provider recognises a repeated
   call by its unique key, the worker repeats the identical call a few times.
   Where it does not, or no answer comes, those people are "uncertain" and are
   not mailed again.
   *Facts, 2026-12-26:* Resend accepts a key on batch calls for 24 hours; the
   same key with the same content returns the first answer and sends nothing
   again, and with different content it is refused. Postmark's API pages mention
   no such key.
3. ~~A worker dies: who takes over its portion?~~ **Decided 2026-12-26, with the
   user: another worker, by itself.** ADR-192 needs a dated addendum. It asks for a person because no
   timeout can tell slow from dead. A worker that holds a database lock on its
   portion settles that: PostgreSQL drops the lock when the worker's connection
   ends. Whoever was sent to stays sent, whoever was being handed over becomes
   "uncertain", the rest are sent. A worker that only lost its connection cannot
   go on, because it has to save before each call. The release by a person stays
   for a send that stands still for another reason.
4. ~~Can a person stop a running send?~~ **Decided 2026-12-26, with the user: yes,
   stop and continue.** The user knows it as a regular problem from companies
   worked with before. Each worker finishes the batch it is handing over, then
   nothing more goes out. The send reads "stopped" with how many were reached. A
   person can continue it, which checks audience and consent again and skips
   everyone already sent to, or leave it. The content cannot be changed in
   between: what was approved is what is sent (ADR-183), so a corrected mail is a
   new send. Whoever may start a send may stop it; both are written to the audit.
5. ~~What do callers read after "accepted"?~~ **Decided 2026-12-26, with the user.**
   This changes what approvals, process-due and task-413 read today. The answer means "accepted", never "sent". Everything that can
   refuse a send is still checked first and refused at once. After that the send
   itself is the one place for progress and outcome: waiting, sending with how
   many of how many, stopped, sent, partly failed, failed. An approval is
   complete when the send is accepted. The audit gets two entries, one at the
   start with who started it and one at the end with the outcome.
6. Which parts may a company change: settings, server, provider adapter, and what
   beyond that?
   *Suggested*, from easy to hard:
   - **Settings:** number of workers, highest speed in mails per hour (to respect a
     provider's limit or to spread the clicks), largest allowed audience.
   - **Server:** more cores, or workers on a second server with the same database.
   - **Provider adapter:** batch size, unique key, rate limit. Already a part an
     installation may write itself (ADR-201).
   - **Not changeable:** consent right before the hand-over, nobody mailed twice,
     what each person got is recorded. The send path is core (ADR-201). Replacing
     the queue or preparing mails beforehand means changing the core: the guide
     says when that is worth it and what must still hold, and does not promise
     support for it.
   A speed per single send ("spread this one over two hours") is left out at first.

## The guide (proposed: `docs/how-to-choose-your-send-engine.md`)

Starts from the company's largest audience and leads to a setup:

1. How many people, and how soon must the last mail be out?
2. What does the provider allow: rate, batch size, own content per person or one
   template, warm-up of a new domain?
3. What does the server manage: cores, memory, number of workers, with the
   measured figures and how to measure your own?
4. How the standard engine works, in one picture.
5. What to change when it is not enough, cheapest first: settings, larger server,
   a second worker server, a higher provider limit, another provider.
   Last, for a large audience that must be reached in under 30 minutes: prepare
   the mails beforehand, and what that costs (ADR-176, ADR-183).
6. When to leave it: the point where a specialised sending system is the better
   answer.

### Cases the guide calls out

The user, 2026-12-26: not every case has to be handled, but every case that could
cause trouble has to be named.

- **A broken connection holds up a whole batch.** Mails go out in batches, so one
  lost answer leaves up to a batch of people (100 with Resend, 500 with Postmark)
  who may or may not have received the mail. Ask the provider whether it accepts a
  unique key per call, so that a repeat is safe. Without one those people are
  marked "uncertain" and not mailed again.
- **The provider has limits of its own:** calls per second, mails per day or
  month, and what a new domain may send. A faster server does not raise them.
- **Fast is not always better.** A million mails in a few minutes send their
  clicks to the website in the same few minutes, so the website has to hold them.
  Spread over an hour or two is fine for most newsletters, and often the better
  choice. Name the exceptions: an offer that starts at a fixed minute, or a
  warning.

## For comparison: Salesforce Marketing Cloud

Looked up 2026-12-26. No official speed for an ordinary mailing was found. A trade
site (Salesforce Ben) names up to two million mails an hour per customer in
Journey Builder, so about 30 minutes for a million at best. Salesforce itself
recommends at most 600,000 an hour, but for its Quick Send feature, not for
mailings.

**Stopping a send elsewhere**, looked up 2026-12-26, so that no one claims it as
unique: Salesforce's help describes pausing and resuming a send in Email Studio's
tracking, and a permanent cancel. Braze can stop a running campaign, but resuming
does not send what was cancelled. Nothing was found for Selligent.

## Found on the way

- `docker/own-install/scheduler/run.sh` gives up after 60 seconds, so a longer
  send is logged as failed although it goes on. Point 1 fixes it.
- ADR-161 point 5 describes a batch handoff that was never built. The new ADR has
  to say how it relates to this one.
