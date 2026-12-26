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
2. A batch call gets no answer: are all its people "uncertain", or may the same
   call be repeated with its idempotency key where the provider supports that?
   *Facts, 2026-12-26:* Resend accepts a key on batch calls for 24 hours; the
   same key with the same content returns the first answer and sends nothing
   again, and with different content it is refused. Postmark's API pages mention
   no such key. *Suggested:* the worker repeats the identical call a few times
   where the adapter says this is safe; otherwise, or when no answer comes, those
   people are "uncertain" as today.
3. A worker dies: does another take over its portion by itself, or does a person
   release it as today (ADR-192)?
4. Can a person stop a running send?
5. What do callers read after "accepted", and what happens to those that read the
   outcome from the answer today (approvals, process-due, task-413)?
6. Which parts may a company change: settings, server, provider adapter, and what
   beyond that?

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

## For comparison: Salesforce Marketing Cloud

Looked up 2026-12-26. No official speed for an ordinary mailing was found. A trade
site (Salesforce Ben) names up to two million mails an hour per customer in
Journey Builder, so about 30 minutes for a million at best. Salesforce itself
recommends at most 600,000 an hour, but for its Quick Send feature, not for
mailings.

## Found on the way

- `docker/own-install/scheduler/run.sh` gives up after 60 seconds, so a longer
  send is logged as failed although it goes on. Point 1 fixes it.
- ADR-161 point 5 describes a batch handoff that was never built. The new ADR has
  to say how it relates to this one.
