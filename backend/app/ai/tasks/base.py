"""What an AI task declares about itself — ADR-140 §4's split, made readable.

A task module is the **dev-owned scaffold**: it says what the task reads, what
shape it returns, and what it costs at worst. The prompt is *not* part of that
— it is manager-owned and versioned in settings, because a developer cannot
meaningfully evaluate marketing copy. `default_prompt` here is only the text a
deployment starts from before anyone has published one.

`settings_fields` is the extension point the settings page renders. It is empty
for every task today, and it exists so that the first task needing an extra
knob declares it here rather than pushing markup back into the template — the
same shape a module manifest uses for its `variables`, which is the idiom this
codebase already follows for decision strategies, email modules, channels and
renderers.
"""

import json
from dataclasses import dataclass, field


@dataclass
class TaskSetting:
    """One extra manager-editable setting beyond the prompt."""
    name: str
    label: str
    help_text: str = ""
    default: str = ""


@dataclass
class TaskMeta:
    #: Stable identifier. It keys the published prompt and every AIRun row, so
    #: it is permanent — renaming it orphans a prompt's version history.
    key: str
    #: What a manager sees as the card heading.
    label: str
    #: One line under the heading, in the manager's terms rather than the
    #: developer's.
    description: str
    #: The text a deployment starts from before anyone publishes.
    default_prompt: str
    #: The worst-case output size, which is what lets the spend cap be a
    #: pre-call gate rather than a mid-run kill (ADR-144 §5).
    max_output_tokens: int
    settings_fields: list[TaskSetting] = field(default_factory=list)
    #: Whether the output can be held for an approver (ADR-140 §3). False for
    #: a task whose output only ever appears where a person takes it
    #: themselves, so nothing is there to hold: Settings says so instead of
    #: offering the switch, and the server refuses `require_approval` for it
    #: (ADR-140 addendum 2026-10-16).
    held_form: bool = True
    #: What a published prompt must keep: where the platform puts the text the
    #: task works on. Without one the model answers without having seen it, and
    #: nothing says so (task-440).
    placeholders: tuple[str, ...] = ()


def json_object(text: str) -> dict | None:
    """The answer in a model's reply: its last whole JSON object.

    A reply may carry prose around the object, or more than one object: the
    real model has started over mid-reply, a cut-off object and then the whole
    one (2026-10-17). Every object that parses is read, and the last one is
    the answer. None when there is none.
    """
    decoder = json.JSONDecoder()
    found, at = None, text.find("{")
    while at >= 0:
        try:
            value, end = decoder.raw_decode(text, at)
        except ValueError:
            at = text.find("{", at + 1)
            continue
        if isinstance(value, dict):
            found = value
        at = text.find("{", end)
    return found
