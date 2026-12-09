"""The scheduler's diagnostics on a toy model that has one Cell of each kind it cannot schedule statically, and the
same look-back made schedulable by a declared bound. Prints what the tool reports.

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
    if not S.problems:
        print("  month order:", " -> ".join(S.insts[k].name for k in S.month_order))
        print("  history:", {S.insts[k].name: d for k, d in S.hist_depth.items()})
    return S.problems


if __name__ == "__main__":
    p1 = report("toy_config.json")
    p2 = report("toy_config_declared.json")
    cells = {p["cell"] for p in p1}
    missing = {c for c in ("y", "z", "d", "s", "w", "rr") if c not in cells} | \
        (set() if cells & {"p", "q"} else {"p/q (cycle within a month)"})
    print("every planted case reported:", not missing, "" if not missing else f"(missing {missing})")
    print("declared bound schedules z:", not p2)
