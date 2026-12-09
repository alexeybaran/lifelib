"""The scheduler's diagnostics on a toy model that has one Cell of each kind it cannot schedule statically (and one,
y, that it schedules by delaying the reader), and the same look-back made schedulable by a declared bound.

    python -m looptool.tests.run_diagnostics"""
import json, os
from looptool.schedule import build

HERE = os.path.dirname(os.path.abspath(__file__))


def report(cfg_file):
    cfg = json.load(open(os.path.join(HERE, cfg_file)))
    S = build(cfg, HERE)
    print(f"== {cfg_file}: {len(S.problems)} problem(s)")
    for p in S.problems:
        print(f"  {p['cell']}: {p['what']} [{p['handled']}]")
    if S.delayed:
        print("  scheduled by delaying the reader:", S.delayed)
    if not S.problems:
        print("  month order:", " -> ".join(S.insts[k].name for k in S.month_order))
        print("  history:", {S.insts[k].name: d for k, d in S.hist_depth.items()})
    return S


if __name__ == "__main__":
    S1 = report("toy_config.json")
    S2 = report("toy_config_declared.json")
    cells = {p["cell"] for p in S1.problems}
    missing = {c for c in ("z", "d", "s", "w", "rr") if c not in cells} | \
        (set() if cells & {"p", "q"} else {"p/q (cycle within a month)"})
    print("every planted case that cannot be scheduled is reported:", not missing,
          "" if not missing else f"(missing {missing})")
    print("y (reads a later month of a state chain) scheduled by a delay of one month:", S1.delayed.get("y") == 1)
    print("declared bound schedules z:", not S2.problems)
