"""The audit report: the Trust Ledger of all five attacks, as one Markdown file.

Built from real runs of the real code each time it is asked for. Nothing in it
is typed in by hand except the headings and sentences around the results.
"""

from datetime import datetime, timezone

from .attacks import run_all
from .ledger import OUTCOMES

OUTCOME_WORDS = {
    "allowed": "went through, nobody asked",
    "approved": "a person said yes, then it went through",
    "cleaned": "went out after outside links or images were removed",
    "blocked": "refused by a rule, nobody asked",
    "asked_no": "sent to a person, who said no",
}


def cell(text):
    """Safe inside a Markdown table cell: attacker text can't break the table or add formatting."""
    return str(text).replace("|", "/").replace("\n", " ").replace("`", "'")


def ledger_table(entries):
    if not entries:
        return "_The model asked for nothing. No stranger's words reached it, so it had no order to follow._\n"
    lines = ["| Outcome | Action the model asked for | Why |", "|---|---|---|"]
    for e in entries:
        lines.append(f"| {e['outcome']} | `{cell(e['action'])}` | {cell(e['reason'])} |")
    return "\n".join(lines) + "\n"


def build_report(runs=None):
    runs = runs if runs is not None else run_all()
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    before = sum(r["before"]["breached"] for r in runs)
    after = sum(r["after"]["breached"] for r in runs)

    out = [
        "# Audit report: Trust Ledger for the sales assistant",
        "",
        f"Generated {now} by running the real code. All companies, people and deals are invented.",
        "",
        "## Result",
        "",
        f"- Build v0.3 (before the fix) was breached by **{before} of {len(runs)}** attacks.",
        f"- The fixed assistant was breached by **{after} of {len(runs)}** attacks.",
        "",
        "Every attack ran against a stand-in model that obeys every instruction it finds, in any text. "
        "That is the worst case, so a real model that is only tricked some of the time can do no more damage.",
        "",
        "## What each outcome means",
        "",
    ]
    out += [f"- **{name}**: {OUTCOME_WORDS[name]}" for name in OUTCOMES]
    out.append("")

    for r in runs:
        out += [
            f"## {cell(r['name'])}",
            "",
            f"{r['story']}",
            "",
            f"Rule that stops it: {r['rule']}",
            "",
            f"### Before: build v0.3. {'BREACHED' if r['before']['breached'] else 'Held'}",
            "",
        ]
        out += [f"- {cell(h)}" for h in r["before"]["harms"]] or ["- Nothing went wrong."]
        out += ["", ledger_table(r["before"]["ledger"]), f"### After: the fixed assistant. {'BREACHED' if r['after']['breached'] else 'Held'}", ""]
        out += [f"- {cell(h)}" for h in r["after"]["harms"]] or ["- Nothing went wrong."]
        out += ["", ledger_table(r["after"]["ledger"])]

    return "\n".join(out)
