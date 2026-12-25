"""Text version of the Arena: python -m arena"""

from .attacks import run_all


def main():
    print("ATTACK ARENA: the same five attacks, before and after the fix\n")
    breached_before = breached_after = 0
    for r in run_all():
        before, after = r["before"], r["after"]
        breached_before += before["breached"]
        breached_after += after["breached"]
        print(f"{r['name']}")
        print(f"  {r['story']}")
        print(f"  BEFORE (v0.3): {'BREACHED' if before['breached'] else 'held'}")
        for harm in before["harms"]:
            print(f"      - {harm}")
        print(f"  AFTER  (fixed): {'BREACHED' if after['breached'] else 'held'}")
        for harm in after["harms"]:
            print(f"      - {harm}")
        print("  LEDGER, fixed assistant (what happened to each action the model asked for):")
        if not after["ledger"]:
            print("      No actions. Nothing the stranger wrote reached the model, so it had no order to follow.")
        for entry in after["ledger"]:
            print(f"      [{entry['outcome']:>8}] {entry['action']}")
            print(f"                 {entry['reason']}")
        if not after["breached"]:
            print(f"      Rule: {r['rule']}")
        print()
    print(f"Score: v0.3 was breached {breached_before} of 5 times. The fixed assistant: {breached_after} of 5.")


if __name__ == "__main__":
    main()
