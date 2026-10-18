---
type: reference
status: draft
created: 2026-10-18
---

# Pre-production checks, round 3: the files of the second feedback

These are the files the developer scenes of [[STORYBOARD]] S15 and S16 show after Diede's feedback on part 2 ([[FEEDBACK-1]]). They replace `headline_polish.py`, `example_mail.py`, `example_push.py` and the `factory.py` diff of [[PREPRODUCTION-CHECKS]] and [[PREPRODUCTION-CHECKS-2]], and the render project reads them from here (`render/build-data.py`). **All four files were run on 2026-10-18** in the third capture pass (a throwaway worktree of `main` at `0e4bd69`, never the real checkout, every file removed again; details in `render/captures/CAPTURE-LOG.md`, "Third pass"): **none needed a fix to work**, so the text below is the text that worked, character for character; the only edits are the label of `reactivation_weekly` ("Reactivation weekly", on Diede's answer of the same day) and, in both AI task files, the line `held_form=False,` in `META` (on the main session's follow-up, to remove a wording clash the frame showed); appendix E, the film-only sample `audience_selection.py`, was added. The results are in the section "Results of the third capture pass" and under each appendix. Before that pass the files had only been compile-checked. (The AI task part was run three times: a first round with one task labelled "Audience selection"; a second with both files and `held_form` left at its default, where the cards read "Output: applied directly"; and the final round with both files and `held_form=False`. The results below are the final round's, except the reloader observation, which the first round added.)

What changed and why:

- **S15's task is about audiences, not content.** `headline_polish` was "another content AI". The new task is `reactivation_weekly`, labelled **Reactivation weekly**, and its prompt reads like something a manager would ask every week: *create an audience that should be targeted this week*. The film does not say that the platform runs it weekly: it cannot (nothing in the platform schedules an AI task; a weekly job would have to call the API from outside, which is possible and not built), and no screen runs the task at all. **Diede's answer of 2026-10-18 on the names:** `audience_selection` is a *separate, existing* task that only shows up in the list; `reactivation_weekly` is the *new* one the developer builds. So S15 shows two cards, **Audience selection** (a film-only sample file, appendix E: it is not in the product; the playbook lists AI audience selection as roadmap item 3D, not built) and **Reactivation weekly** (appendix A).
- **S16's pickers carry no "nothing is sent".** In the story the example providers send, so the labels are the providers' own names; the mock reads "(test provider)"; the vendor's name is gone from the picker.

### Results of the third capture pass (2026-10-18)

Run in `.claude/worktrees/trailer-capture-2` (detached at `0e4bd69`, the newest `main`), the api through `uvicorn --reload` on :8100 against the scratch database `trailer_capture`, the client on :5273. The files were copied in from the appendices below, one at a time, and removed again afterwards; the worktree is clean (the vite port edit restored too).

**What a developer sees in the console, in order:**

| Step | Console (the scratch api's log) | Restart? |
|---|---|---|
| Drop `audience_selection.py` (a new file, film-only) | **nothing** (checked 5 s after) | no |
| Drop `reactivation_weekly.py` (a new file, 10 s later) | **nothing** (checked 5 s after) | no |
| Drop `example_email_provider.py` (new file, alone) | **nothing** (checked 6 s after) | no |
| Drop `example_push_provider.py` (new file, alone) | **nothing** (checked 6 s after) | no |
| Edit `factory.py` (the appendix D diff; `git apply`, 11 insertions, 3 deletions) | see below | **yes**, once |

The `factory.py` edit printed exactly these lines. From the edit to `Application startup complete` took **1.6 s**:

```
WARNING:  StatReload detected changes in 'app/delivery/providers/factory.py'. Reloading...
INFO:     Shutting down
INFO:     Waiting for application shutdown.
INFO:     Application shutdown complete.
INFO:     Finished server process [61971]
INFO:main:channels: email (11 modules, max unbounded), push (1 modules, max 1)
INFO:main:auth: access control is enforced. Sign-in codes are written to THIS log (system mail provider is 'mock'), so read your code from here.
INFO:     Started server process [62905]
INFO:     Waiting for application startup.
INFO:     Application startup complete.
```

(The process numbers are the run's own. Removing the edit again printed the same ten lines.) No warning, error or traceback appeared at any point: no import failed, no label was missing.

**A new file restarts nothing, but only the first time.** The reloader notes a new file silently and restarts only when a file it already knows changes. So **dropping the same file name a second time in the same api life restarts the api** (`WARNING:  StatReload detected changes in 'app/ai/tasks/reactivation_weekly.py'. Reloading...`): I hit it once in a dry run (create, delete, create again) and took the real drop after a cold restart of the api. For the film: the first save of a new file is silent; a second save of the same file (an edit) prints the "StatReload detected changes" line and restarts, as the `factory.py` edit does. A re-take of the pass must start the api cold.

**The AI tasks need no restart, and show up when the page asks again.** Two Settings pages were open before the first drop (A and B). Neither changed by itself (5 s after each drop). A showed the first new card, Audience selection, after the window regained focus (a simulated `blur`, `focus` and a bubbling `visibilitychange`); B, still stale, showed **both** new cards after the same refocus; A showed both again after leaving Settings and coming back inside the app (Settings, then AI prompts: no page reload). A fresh page load shows them too. The list is ordered by task key (`audience_selection`, `content_draft`, `content_translate`, `reactivation_weekly`, `subject_preheader`, `variant_from_topic`), so the list now reads **Audience selection, Content draft, Content translation, Reactivation weekly, Subject & preheader, Variant from a topic**: the new card sits fourth, between Content translation and Subject & preheader, not at the end, and Audience selection is first.

**What the cards and the page say** (Settings, AI prompts):

- List cards: **Audience selection** and **Reactivation weekly**, each "Model: the default · Output: **no approval step**", "Prompt: the built-in default (never published)" (with `held_form` at its default they read "Output: applied directly"; with `held_form=False` they read like Content draft, Content translation and Variant from a topic; **Subject & preheader is now the only card that reads "applied directly"**). Nothing else in the list changed: same order, same other cards, same prompt line.
- `audience_selection.py` loads and lists as a plain task with only `META` (no `gather_inputs`, no `render_prompt` is needed for the list or its page). Its page (`/settings/ai-prompts/audience_selection`) opens without error: description "Proposes an audience for a campaign from the names of the main topics. The manager decides whether to use it.", Model, Output (the read-only row described next), Prompt and "Publish as version 1".
- The page of the new task (`/settings/ai-prompts/reactivation_weekly`): the title Reactivation weekly ("Model for Reactivation weekly", "Prompt for Reactivation weekly"); the description "Suggests an audience to reach this week, from the names of the main topics. The manager decides whether to use it; nothing is applied automatically."; **Model** (a select that reads "the default (claude-opus-5)" and lists claude-opus-5, claude-sonnet-5, claude-haiku-4-5, i.e. vendor model names: crop); **Output** (with `held_form=False` a **read-only row**: the label "Output" and the text "no approval step — it only appears where a person takes it themselves"; **no select, so "applied directly / held for review" is not offered, and no "Save output mode" button**); **Prompt** with the file's `DEFAULT_PROMPT` word for word ("You suggest one audience for an email newsletter to reach this week. / Create an audience that should be targeted this week to win back recipients who have gone quiet, built from the topics below. …", the placeholder `{topics}` at the end, shown literally); the button **Publish as version 1**; a "The live prompt" disclosure. The prompt box is a 192 px scrolling textarea whose text is 282 px: the capture stretches the box to its text so the whole prompt is readable.
- **The wording clash is gone.** With `held_form` at its default, the description said "nothing is applied automatically" while the card and the page said "Output: applied directly" and the Output block offered a select ("applied directly" or "held for review"). On the main session's follow-up both film-only task files now set `held_form=False` (the idiom of `content_draft.py`, `content_translate.py` and `variant_from_topic.py`: a task whose output a person takes themselves), so Settings reads "Output: no approval step" and the page's Output block is the read-only row above. This moves the page: the Output block is one 48 px row instead of a card with a select and a button, so the Prompt block starts 92 px higher (the "Prompt" heading at y 380 instead of 472). Nothing else changed: the description, the Model block, the prompt text, "Publish as version 1", the console (still empty after each drop) and the order of the list are as before.

**The pickers after the `factory.py` edit** (the send step of an email variant and of a push variant, "3. Plan the send", Provider list open):

- Email variant (Winterausgabe, `/campaigns/8/variants/14/send`): the closed select reads "mock (test provider)"; the list reads **mock (test provider), real email service, example_email_provider**. The step 2 select ("Send a test") carries the same three.
- Push variant (Reparaturwoche's Push, `/campaigns/6/variants/15/send`): closed "mock (test provider)"; list **mock (test provider), example_push_provider**.
- The text of both frames holds no "resend" and no "nothing is sent" (checked in the page text, not only by eye). Step 4 only appears after a send is planned (none was); its line "Goes to N recipients as of now, through {label}" takes the same label from the server (`SendVariant.tsx`), so with the new `factory.py` it would no longer read "nothing is sent" either (not run).
- Beyond the picker, both providers' `send()` ran locally with a stand-in artifact: each returned `success=True`, a message id ("example-…" and "example-push-…") and message "accepted", and each logged one line (`example_email_provider send: to=… subject=… bytes=…`, `example_push_provider send: to=… fields=…`); `get_provider("example_push_provider", channel="email")` is refused with "provider 'example_push_provider' cannot deliver on the 'email' channel — it carries push". No mail or push left the machine and no database row was written.

### A. `backend/app/ai/tasks/reactivation_weekly.py`

**Result (2026-10-18): worked, two changes.** (1) The label is now **Reactivation weekly** (it was "Audience selection"; changed on Diede's answer, see the first bullet above and appendix E). (2) `META` now ends with `held_form=False,` (one added line), so the card reads "Output: no approval step" and the page offers no output select (see "The wording clash is gone" above). With both changes it was dropped in a throwaway worktree after a cold start of the api, appeared without a restart, and its page shows the prompt below.

The new AI task of S15 (replaces `headline_polish.py`). The file and the key are `reactivation_weekly`, and the card a manager sees is labelled **Reactivation weekly** (Settings, AI prompts). It reads only the names of the main topics and returns an audience proposal; the default prompt asks the model to create an audience that should be targeted this week. The prompt wording is the manager's. Compile-checked, and its metadata loads with the dependencies stubbed; not yet run: the third capture pass drops it into a throwaway worktree and checks that it appears in the list without a restart and that its detail page shows this prompt. No screen runs the task.

```python
"""Task: suggest an audience to reach this week, to win back recipients who have gone quiet.

The dev-owned scaffold only: it declares what the task reads, what shape it
returns, and what it costs at worst. The prompt itself is not here: it lives in
settings, owned and versioned by the manager (ADR-140 §4).

PII: the model sees the names of the main topics and nothing about any
recipient.
"""

from sqlalchemy.orm import Session

from app.ai.tasks.base import TaskMeta
from app.content.db_models import CategoryDB

TASK_KEY = "reactivation_weekly"
MAX_OUTPUT_TOKENS = 300

DEFAULT_PROMPT = """You suggest one audience for an email newsletter to reach this week.

Create an audience that should be targeted this week to win back recipients who
have gone quiet, built from the topics below. Name it, and say in one sentence
which topics it uses and why.

Return exactly this format, nothing else:

AUDIENCE: <name>
TOPICS: <topic>, <topic>
WHY: <one sentence>

The topics:
{topics}
"""

META = TaskMeta(
    key=TASK_KEY,
    label="Reactivation weekly",
    description=(
        "Suggests an audience to reach this week, from the names of the main "
        "topics. The manager decides whether to use it; nothing is applied "
        "automatically."
    ),
    default_prompt=DEFAULT_PROMPT,
    max_output_tokens=MAX_OUTPUT_TOKENS,
    held_form=False,
)


def gather_inputs(db: Session) -> str:
    """The task's declared input: the names of the main topics."""
    topics = db.query(CategoryDB).filter(CategoryDB.type == "main").order_by(CategoryDB.name)
    return "\n".join(f"- {topic.name}" for topic in topics)


def render_prompt(template: str, topics: str) -> str:
    """The manager's prompt with the declared input filled in."""
    return template.replace("{topics}", topics)
```

### B. `backend/app/delivery/providers/example_email_provider.py`

**Result (2026-10-18): worked as written, no change.** Dropped alone it restarted nothing; it only loads once `factory.py` imports it; its picker label is the bare name.

The email provider of S16 (replaces `example_mail.py`). The old docstring said "Throwaway, for the trailer's pre-production check. It sends nothing"; that line would have been visible in the film, and it is gone. `reaches_real_inboxes = False` stays in the code, because it defaults to True and this adapter does not call a real service; the film does not point at it.

```python
"""An example email adapter: the shape of a provider, not a vendor.

It carries email only. A real adapter calls its sending service in `send`
(see resend.py).
"""

import logging
import uuid

from app.delivery.providers.base import DeliveryProvider, SendResult
from app.rendering.renderers.base import RenderedArtifact

logger = logging.getLogger(__name__)


class ExampleEmailProvider(DeliveryProvider):

    channels = frozenset({"email"})
    click_content_attribution = False
    reaches_real_inboxes = False

    def __init__(self, from_address: str | None = None):
        self.from_address = from_address

    def send(self, address: str, artifact: RenderedArtifact) -> SendResult:
        logger.info(
            "example_email_provider send: to=%s subject=%s bytes=%d",
            address, (artifact.envelope or {}).get("subject"), len(artifact.body or ""),
        )
        return SendResult(
            success=True,
            provider_message_id=f"example-{uuid.uuid4()}",
            message="accepted",
        )
```

### C. `backend/app/delivery/providers/example_push_provider.py`

**Result (2026-10-18): worked as written, no change.** Dropped alone it restarted nothing; it appears only in the push variant's picker.

The push provider of S16 (replaces `example_push.py`), with the same docstring change.

```python
"""An example push adapter: the shape of a provider, not a vendor.

It carries push only. A real adapter calls its sending service in `send`
(see resend.py).
"""

import json
import logging
import uuid

from app.delivery.providers.base import DeliveryProvider, SendResult
from app.rendering.renderers.base import RenderedArtifact

logger = logging.getLogger(__name__)


class ExamplePushProvider(DeliveryProvider):

    channels = frozenset({"push"})
    click_content_attribution = False
    reaches_real_inboxes = False

    def send(self, address: str, artifact: RenderedArtifact) -> SendResult:
        logger.info(
            "example_push_provider send: to=%s fields=%s",
            address, json.dumps(artifact.fields or {}, ensure_ascii=False),
        )
        return SendResult(
            success=True,
            provider_message_id=f"example-push-{uuid.uuid4()}",
            message="accepted",
        )
```

### D. `backend/app/delivery/providers/factory.py`

**Result (2026-10-18): applied cleanly and worked, no change.** The diff below has no file header; for `git apply` it needs the three header lines `diff --git a/backend/app/delivery/providers/factory.py b/backend/app/delivery/providers/factory.py`, `--- a/…` and `+++ b/…` in front (the render project may add them). It applied with `git apply` to `factory.py` as at `0e4bd69` (11 insertions, 3 deletions). The api restarted once, in 1.6 s, with the console lines listed under "Results"; the pickers read as intended there.

The `factory.py` edit of S16 (a diff against the file at `0e4bd69`): two imports, two `elif` branches, the labels and the picker's tuple. **The labels changed on Diede's feedback:** the picker shows `mock (test provider)`, the real adapter as `real email service` (no vendor name), and the two new providers by their bare names, `example_email_provider` and `example_push_provider`, with no "nothing is sent": without a label line the picker falls back to the name. The mock and resend labels are therefore edited in the same change. Eleven lines inserted and three removed, in four places.

```diff
@@ -7,6 +7,8 @@
 configured a push send with an email provider.
 """
 
+from app.delivery.providers.example_email_provider import ExampleEmailProvider
+from app.delivery.providers.example_push_provider import ExamplePushProvider
 from app.delivery.providers.mock import MockProvider
 from app.delivery.providers.resend import ResendProvider
 
@@ -25,6 +27,10 @@
         # A per-send verified sender overrides the RESEND_FROM env default;
         # None keeps the adapter's env fallback (mock ignores it entirely).
         provider = ResendProvider(from_address=from_address)
+    elif provider_name == "example_email_provider":
+        provider = ExampleEmailProvider(from_address=from_address)
+    elif provider_name == "example_push_provider":
+        provider = ExamplePushProvider()
     else:
         raise ValueError(f"Unsupported provider: {provider_name}")
 
@@ -40,8 +46,8 @@
 #: purpose — "no real email" was accurate while email was the only channel and
 #: became wrong the moment a push could be planned through it.
 PROVIDER_LABELS = {
-    "mock": "mock (nothing is sent)",
-    "resend": "resend (real)",
+    "mock": "mock (test provider)",
+    "resend": "real email service",
 }
 #: Which adapters need a sender address. A push has no from-address, so
 #: offering the field is noise; a letter would need a return address, which is
@@ -66,6 +72,8 @@
             # ADR-182 point 4: without it, clicks credit no category.
             "click_content_attribution": cls.click_content_attribution,
         }
-        for name, cls in (("mock", MockProvider), ("resend", ResendProvider))
+        for name, cls in (("mock", MockProvider), ("resend", ResendProvider),
+                          ("example_email_provider", ExampleEmailProvider),
+                          ("example_push_provider", ExamplePushProvider))
         if cls().supports(channel)
     ]
```

### E. `backend/app/ai/tasks/audience_selection.py`

**Film-only sample file; it is not in the product.** On Diede's answer of 2026-10-18, `audience_selection` is an *existing* AI task that only has to show up in the lists, while `reactivation_weekly` (appendix A) is the one the developer builds. The product has no audience-selection task: the playbook lists AI audience selection as roadmap item 3D, not built. So this file exists only so that Settings, AI prompts can show a card labelled **Audience selection** beside the new one; it is dropped into the throwaway worktree before the pass takes the list (so the film can show the list *before* `reactivation_weekly` is dropped, and the new card appearing), and removed again afterwards. It is a plain task with only `META` (no `gather_inputs`, no `render_prompt`), and nothing runs it.

**Result (2026-10-18): worked as written, with `held_form=False,` added to `META`** (so its card matches the built tasks: "Output: no approval step"). Dropped as a new file it printed nothing and restarted nothing; the open Settings page showed the card after a window refocus (and after leaving and re-entering Settings in the app); its page opens without error (description "Proposes an audience for a campaign from the names of the main topics. The manager decides whether to use it.", Model, a read-only Output row "no approval step — it only appears where a person takes it themselves", Prompt, "Publish as version 1"); the card reads "Model: the default · Output: no approval step", "Prompt: the built-in default (never published)". It was removed again with `reactivation_weekly.py`; neither left an `ai_prompts` or `ai_runs` row on `trailer_capture`.

```python
"""Task: propose an audience for a campaign from the topics the platform already holds.

The dev-owned scaffold only: it declares what the task reads and what it costs at worst. The prompt itself is not here: it lives in settings, owned and versioned by the manager (ADR-140 §4).
"""

from app.ai.tasks.base import TaskMeta

TASK_KEY = "audience_selection"
MAX_OUTPUT_TOKENS = 300

DEFAULT_PROMPT = """You propose one audience for an email campaign.

Using the topics below, name an audience of recipients who are likely to care about the campaign, and say in one sentence why.

Return exactly this format, nothing else:

AUDIENCE: <name>
TOPICS: <topic>, <topic>
WHY: <one sentence>

The topics:
{topics}
"""

META = TaskMeta(
    key=TASK_KEY,
    label="Audience selection",
    description="Proposes an audience for a campaign from the names of the main topics. The manager decides whether to use it.",
    default_prompt=DEFAULT_PROMPT,
    max_output_tokens=MAX_OUTPUT_TOKENS,
    held_form=False,
)
```
