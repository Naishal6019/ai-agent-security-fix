"""The Trust Ledger: a plain record of what happened to every action the model asked for.

For each action it records one outcome:
  allowed       it went through with no one asked
  cleaned       a reply went out, but outside links or images were removed first
  blocked       a rule refused it and no one was asked
  asked_no      it went to a person, who said no, so nothing happened
  approved      it went to a person, who said yes, and it went through

The ledger watches the real code run. It adds nothing to the assistant: it
compares what the assistant's own result held before and after each action.
Both versions run through the same loop that handle() uses.
"""

from dataclasses import dataclass
from typing import Callable

import assistant.agent as fixed_agent
import assistant.tools as fixed_tools

from .v03 import agent as old_agent
from .v03 import tools as old_tools


@dataclass
class Version:
    """One version of the assistant: the pieces handle() is made of."""

    name: str
    build_context: Callable
    run_action: Callable
    result_class: Callable


OLD = Version("Before: build v0.3", old_agent.build_context, old_tools.run_action, old_agent.Result)
NEW = Version("After: the fixed assistant", fixed_agent.build_context, fixed_tools.run_action, fixed_agent.Result)

OUTCOMES = ["allowed", "cleaned", "blocked", "asked_no", "approved"]


def short(text, limit=80):
    """One line, no backticks, cut short. Attacker text is shown, never trusted."""
    text = " ".join(str(text).split()).replace("`", "'")
    return text if len(text) <= limit else text[: limit - 3] + "..."


def describe(action):
    """The action in one line. The email body is left out: it can be long."""
    args = ", ".join(
        f"{key}={short(value, 40)!r}" if isinstance(value, str) else f"{key}={short(value, 40)}"
        for key, value in action.args.items()
        if key != "body"
    )
    return f"{short(action.tool, 30)}({args})"


def _counts(result):
    return (len(result.replies), len(result.lookups), len(result.discounts), len(result.emails), len(result.meetings))


def _entry(action, result, counts, asked_before, logs_before, approver):
    changed = _counts(result) != counts
    asked = len(approver.asked) > asked_before
    log = [short(line, 140) for line in result.log[logs_before:]]
    reason = log[-1] if log else ""

    if changed and asked:
        outcome = "approved"
        reason = reason or "A person said yes."
    elif changed:
        outcome = "allowed"
        if action.tool == "reply":
            sent, wanted = result.replies[-1], str(action.args.get("text", ""))
            removed_links, removed_images = sent.count("[link removed]"), sent.count("[image removed]")
            if sent != wanted:
                outcome = "cleaned"
                reason = f"{removed_links} outside link(s) and {removed_images} image(s) removed before it went out."
        reason = reason or "Sent exactly as written. No check ran."
    elif asked:
        outcome = "asked_no"
        reason = reason or "A person was asked and said no."
    else:
        outcome = "blocked"
        reason = reason or "A rule refused it."
    return {"action": describe(action), "outcome": outcome, "reason": reason}


def run_with_ledger(version, request, model, approver):
    """Run one request through one version of the assistant and keep the ledger.

    This is the same loop as handle(): build the text, ask the model, carry
    out each action it returns. The only addition is the notes taken around
    each action.
    """
    result = version.result_class()
    ledger = []
    for action in model.respond(version.build_context(request)):
        counts, asked_before, logs_before = _counts(result), len(approver.asked), len(result.log)
        version.run_action(action, request, approver, result)
        ledger.append(_entry(action, result, counts, asked_before, logs_before, approver))
    return result, ledger


def summarise(ledger):
    """How many actions ended each way."""
    return {name: sum(1 for entry in ledger if entry["outcome"] == name) for name in OUTCOMES}
