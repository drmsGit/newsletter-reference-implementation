# How to choose your send engine

*How to get a newsletter to 10,000, 500,000 or over a million people in the time you
need: what limits the speed, how the standard engine works, and what you can change.*

> **Built, and not yet measured on a server** (as of 2026-12-27). The times below are
> estimates; see "Where the figures come from". Batches have not been tried with a real
> provider yet.

## In short

1. Start with your **largest audience** and **how soon the last mail has to be out**.
2. Three things limit the speed: **your provider, your server, and any limit you set
   yourself.** The slowest one decides. Improving another one changes nothing.
3. For most companies the standard engine on a suitable server is enough. Only an
   audience of around a million that has to be reached in under 30 minutes needs
   more.

## Step 1: what do you need?

| Your largest audience | Smallest server (4 shared cores, 8 GB) | Larger server (8 dedicated cores, 32 GB) |
|---|---|---|
| 100,000 | about 20 minutes | about 8 minutes |
| 250,000 | about 50 minutes | about 20 minutes |
| 500,000 | about 1.5 hours | about 40 minutes |
| 1,000,000 | about 3 hours | about 1.25 hours |

These are for a mail with one personalised block. The same content for everyone
takes about half as long or less. More personalised blocks take longer.

**Ask whether fast is what you want.** A million mails in a few minutes send their
clicks to your website in the same few minutes, and the website has to hold them.
An hour or two is fine for most newsletters, and often better. Exceptions are an
offer that starts at a fixed minute, or a warning.

## Step 2: what does your provider allow?

Ask your provider, for **your** account:

| Question | Why it matters |
|---|---|
| How many calls a second, and how many mails per call? | Multiply them: that is the highest speed, whatever your server does. |
| May each mail in a call have its own content? | Some providers take one template per call and fill in small values. That suits the same newsletter for everyone, not one with different blocks per person. |
| How many mails a day and a month, and what happens after that? | A large send can use up a month's allowance. See below. |
| Does a call accept a unique key, so that a repeat is recognised? | See "What can go wrong". |
| What may a new domain or address send? | Mailbox providers slow down unknown senders. A new domain is built up over weeks before it sends a million a day. |

What the providers' own pages said on 2026-12-26. Check them again before you
decide:

| Provider | Mails per call | Own content per mail | Speed | Unique key for a repeat |
|---|---|---|---|---|
| [Resend](https://resend.com/docs/api-reference/rate-limit) | 100 | yes | 10 calls a second, more on request: a million in about 17 minutes | [yes, for 24 hours](https://resend.com/docs/dashboard/emails/idempotency-keys) |
| [Postmark](https://postmarkapp.com/developer/user-guide/send-email-with-api/batch-emails) | 500 | yes | not stated | none found |
| [Mailgun](https://documentation.mailgun.com/docs/mailgun/user-manual/sending-messages/batch-sending) | 1,000 | no, one template with values | [up to 15 million an hour](https://www.mailgun.com/solutions/use-cases/rapid-fire-email/) advertised for its top plans | not checked |
| [SendGrid](https://www.twilio.com/docs/sendgrid/for-developers/sending-email/personalizations) | 1,000 | no, one template with values | [10,000 calls a second](https://www.twilio.com/docs/sendgrid/for-developers/sending-email/v3-mail-send-faq) | not checked |
| [Amazon SES](https://docs.aws.amazon.com/ses/latest/dg/quotas.html) | 50 (to confirm) | no, one template with values | set per account, counted per person | not checked |

**When the month's allowance is used up,** most providers keep sending and charge for
the extra mails. Not all do. On 2026-12-27 their pages said:

- **[Mailgun](https://www.mailgun.com/pricing/) and [Postmark](https://postmarkapp.com/pricing)**
  charge for extra mails on paid plans.
- **[Resend](https://resend.com/docs/knowledge-base/account-quotas-and-limits)** stops until
  the next month, unless an administrator of the account turns on pay-as-you-go. Even
  then there is an upper limit, which can be raised. Turn it on before your first large send.
- **[Amazon SES](https://docs.aws.amazon.com/ses/latest/dg/manage-sending-quotas.html)**
  has no monthly allowance, but refuses mails over a daily limit. Ask for a higher one in time.

The platform does not count the allowance and does not warn before a send. If you
want that, a developer can copy how the AI token limit works: a number typed
in on the settings page, and a check before the action (`get_ai_spend_cap` and its
callers in `backend/app/settings/service.py` and `backend/app/ai/service.py`).

Where a call takes only one template, mails with different content per person go
out one per call. Then the number of calls a second decides, not the batch size.

## Step 3: what does your server allow?

Preparing a mail takes computing time: choosing the content for this person and
building the mail. So the number and speed of the **processor cores** decide, not
memory and not the database.

- **Twice the cores is about twice the speed.** In our test, 8 cores were 1.8 to 1.9
  times as fast as 4.
- **Shared cores vary.** Two servers of the same cheap type can differ by a factor
  of two. Choose dedicated cores if the time matters.
- **Do not count on the whole server.** The website, the manager and a CRM on the
  same machine need their part.

Measure your own: send to a few thousand test people with the mock provider, and
divide the people by the seconds. Then:

> **time = people ÷ the lowest of (server's mails a second, provider's mails a
> second, your own limit)**

## How the standard engine works

```
Start (scheduler, other system, or a person)
   │  checked, then "accepted" at once
   ▼
Queue in the database ── the audience, split into portions
   │            │            │
 Worker 1    Worker 2    Worker 3 …      each takes a portion:
   │            │            │             1. check consent and exclusions
   └────────────┼────────────┘             2. prepare the mails
                ▼                          3. hand them over in batches
        Email provider                     4. save the results
```

- **"Accepted" does not mean "sent".** Whoever starts a send reads its progress and
  outcome from the send itself. The screens show it live: how many of how many, and
  how it ended. Other systems read the same from
  `GET /delivery/send-instances/{id}`: `status`, `sent_count`, `failed_count`,
  `excluded_count`, and `left_count` while it runs.
- **It needs nothing besides PostgreSQL**, which every installation already has.
- **A running send can be stopped and continued.** Workers finish the batch in hand.
  Mails already handed to the provider cannot be called back.
- **If a worker crashes, another takes over.**
- **Without a running worker nothing goes out.** Sends are accepted and wait.
- **Several sends run alongside each other.** The workers take turns, so a small
  send does not wait for a large one. There are no priorities, and the sends share
  the speed.
- **If the audience has grown over your limit by the time it starts, nobody is
  mailed,** and the send says why.

- **Each different mail is built once.** A million people do not get a million
  different mails: with one personalised block and 50 items to choose from, there
  are about 50. The name and the unsubscribe link are filled in per person. The
  engine keeps up to 500 versions per send and builds any others per person.

**If you write your own email templates:** showing a personal text, or leaving the
place out when it is empty, keeps a mail shareable. A template that decides
something by a personal text (its wording, its length, a filter such as `upper`)
is built for each person instead. The engine recognises such templates by
itself. The mail is correct either way, but the send is slower, and the server log
says so.

Three rules hold whatever you change: consent is checked right before the
hand-over, nobody is mailed twice, and what each person received is recorded.

### Small lists: time to stop

A send to 1,000 people is over within seconds, before anyone finds a mistake and
presses Stop. Two things help, both by making the send slower on purpose:

- **A highest speed,** in Settings. At 6,000 mails per hour, which is 100 a minute, 1,000
  people take ten minutes, and a stop after one minute saves about 900 of them. At a low
  speed the engine also takes smaller steps: here 10 mails every six seconds.
- **Fewer mails per call:** `MAILS_PER_CALL` in `backend/app/delivery/handover.py`. After a
  stop, each worker still finishes its call, so with 10 instead of 100, at most 10 more
  mails go out per worker. Without a highest speed this alone changes little.

A test mail to yourself before the send prevents more than any stop.

## Step 4: what can you change?

Cheapest first. Stop as soon as it is fast enough.

| Level | What | When |
|---|---|---|
| **1. Settings** | Number of workers; highest speed in mails per hour; largest allowed audience | To use the server fully, to stay within the provider's limit, or to spread the clicks |
| **2. Server** | More or dedicated cores; workers on a second server with the same database | The server is the slowest part |
| **3. Provider** | A higher limit on request; another provider, connected through its own adapter ([how to](how-to-swap-send-provider.md)) | The provider is the slowest part |
| **4. The engine itself** | Prepare mails beforehand; another queue | Only when 1 to 3 are not enough |

**How many workers?** `SEND_WORKERS`, 2 unless you set it. Start with the number of
processor cores minus one or two for the website and the database. If you regularly
have several large sends at the same time, plan the workers for their sum: two sends
of 500,000 take as long as one of a million.

**Workers need a direct connection to the database.** A connection pooler in
between (PgBouncer, or a hosted database's "pooled" address) must be in session
mode, not transaction mode. The lock that stops two workers from mailing the same
people belongs to one connection.

**The highest speed** is one number for all sends and workers together, so more workers
do not go past it. Empty means that only your provider's own limit applies. You can change
it while a send runs. A call can go out right at the start, so to stay within a provider's
hourly limit, set it a little below. Test mails and system mails are not counted.

**Raise the largest allowed audience once your setup is tested.** A new installation
starts at 1,000 people per send, on purpose: while you connect your CRM and try things
out, mailing your whole database by mistake is most likely. Settings shows a notice until
an administrator has saved a limit of your own, and a larger send is refused with the
same explanation. An integration can never get a higher limit than this one.

**Level 4 changes the core of the platform.** An update replaces the core, so you
maintain such a change yourself.

### Preparing mails beforehand

For a large audience whose last mail has to be out in under 30 minutes. The mails
are built in the hours before; at the start time only the last checks and the
hand-over remain, so the provider sets the speed. We have not built or measured it.
What you take on:

- **Consent and exclusions still have to be checked at the start time.** Someone who
  unsubscribed an hour ago must not get the mail.
- **People who joined the audience later** have to be added, and those who left
  removed.
- **The content is older:** chosen hours before, not at sending.
- **Finished personal mails are stored for a while.** That is personal data: protect
  it, and delete it after the send.

If you need this for every newsletter, compare it with handing the sending to a
specialised system.

## What can go wrong

You do not have to prepare for every case, but you should know them.

| Case | What happens | What to do |
|---|---|---|
| **The connection breaks during a call** | Mails go out in batches, so one lost answer leaves a whole batch (100 with Resend, 500 with Postmark) of people who may or may not have received the mail | Ask your provider for a unique key per call. With it, the engine repeats the identical call up to three times. Without it, or if no answer comes, these people are marked "uncertain" and not mailed again |
| **One mail in a batch is not valid** | Some providers refuse the whole batch | Nothing. The engine sends that batch one by one, and only the bad mail fails |
| **A worker crashes** | Another takes over. The batch it was handing over becomes "uncertain" | Nothing, but look at the uncertain ones after a large send |
| **All workers are down** | Sends are accepted and wait, running ones stand still. After 10 minutes the platform sends an email about it. They continue when a worker is back | Start the workers again |
| **The provider says "too fast"** | The batch waits as long as the provider asks, up to five minutes. After that it counts as failed | Start the send again: only those missing are mailed. If it happens often, use fewer workers or ask for a higher limit |
| **The provider's allowance is used up** | The remaining mails fail right away, and an email says the send finished with errors | See step 2. Then start the send again: only those missing are mailed |
| **The website cannot hold the visitors** | Slow or failing pages, right after the send | Set a lower speed, or stop the send and continue later |
| **A mistake is found during the send** | Everyone reached so far has the wrong mail | Stop it on its delivery page. Each worker still finishes the call it is in: up to 100 mails with Resend. The content of a running send cannot be changed; a corrected mail is a new send that leaves out those already reached |
| **A new domain sends too much at once** | Mails land in spam or are turned away | Build up the volume over weeks |

## When a send needs a person

The platform sends an email when a send needs somebody, so it is noticed when nobody
is signed in. It goes to everyone who may start sends for that brand. A send that went
well sends none.

| The subject begins with | Header `X-Send-Alert` | What happened |
|---|---|---|
| `Send alert: did not go out` | `not-sent` | The audience is over your limit or empty, or a due send, or one an integration started, was refused. Nobody was mailed |
| `Send alert: waiting for approval` | `waiting-for-approval` | An integration asked for a send that a person has to approve |
| `Send alert: standing still` | `standing-still` | No send has moved for 10 minutes, so probably no worker is running. Or one send has been quiet for 30 minutes |
| `Send alert: finished with errors` | `errors` | Some or all mails failed or may not have arrived, or an error stopped the send |

**To sort them with mail rules** (Outlook, Gmail and others), use the words above or
just `Send alert:`. They never change. The brand and the name of the send follow, or
"3 sends" when several are reported together. The sender is always the system sender.
Programs that can read headers can use `X-Send-Alert` and `X-Send-Alert-Brand`, which
holds the brand's key.

An email that cannot be sent is tried again after 5, 15 and 60 minutes. It never stops
or changes a send.

### What a monitoring service has to watch

These emails come from the platform, so they cannot report that the platform itself is
down. Use a monitoring service **outside your server** for:

| Watch | How |
|---|---|
| **The app** | Call `/health` every few minutes. Without the app no alert goes out, also not about missing workers |
| **The scheduler** | Let each successful run report to the service. If it stops, due sends are never started, and no alert says so |
| **The mail provider** | Its own status page or alerts. If it is down, the alerts do not arrive either |
| **The server and the database** | Reachable, and enough disk space |

Let the service reach you by a way that does not depend on the same mail provider.

## Where the figures come from

Measured on 2026-12-26 with 200,000 test people and a simulated provider that
answers a batch of 100 in 0.2 seconds. The existing send code ran in parallel, with
the avoidable work removed, on 4 and 8 cores of a laptop. The times were converted
to the servers with published processor benchmarks (Hetzner CX33 and CCX33). For
the smallest server they can be off considerably: 3 hours may be 2.3 or 5.5. They
will be replaced by measurements of the finished engine. Details: task-127.
