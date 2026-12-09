"""Facts of each model's schedule, for the comparison across the models: results/schedule_facts.json.

    python3 pilot/facts.py"""
import json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
from looptool.schedule import build, ring_size
from looptool.model import TIME
from pilot.models import spec, MODELS


def facts(name):
    sp = spec(name)
    S = build(sp.cfg, sp.base_dir)
    insts = S.insts
    orig = set(json.load(open(os.path.join(sp.input_dir, "formulas.json")))[sp.cfg["space"]])
    adj = set((sp.adjustments or {}).get("cells", {}))
    # schedule depth: the longest chain of same-month dependencies among the Cells of the month
    depth = {}
    for k in S.month_order:
        depth[k] = 1 + max((depth[d] for d in S.same_month.get(k, ()) if d in depth), default=0)
    st = [k for k in S.month_order if k in S.hist_depth]
    return {
        "cells_shipped": len(orig), "cells_as_written": len(orig - adj), "cells_adjusted": len(adj & orig),
        "cells_added": len(adj - orig), "share_as_written": round(len(orig - adj) / len(orig), 3),
        "references_added": list((sp.adjustments or {}).get("refs", {})),
        "instances": len(insts), "constants_per_policy": len(S.const_order), "cells_per_month": len(S.month_order),
        "evaluated_on_demand": len(S.func_needed), "lazy_checked": sorted(insts[k].name for k in S.lazy),
        "keyed_functions": len(S.keyed), "generic_functions": sorted(i.name for i in insts.values() if i.generic),
        "schedule_depth": max(depth.values()) if depth else 0,
        "max_delay_months": max(S.delay.values()) if S.delay else 0, "delayed_cells": len(S.delayed),
        "state_chains": len([k for k in S.cyclic if insts[k].kind == TIME]),
        "carried_cells": len(st), "carried_slots": sum(ring_size(S.hist_depth[k]) for k in st),
        "carried_bytes_per_policy": sum(ring_size(S.hist_depth[k]) * (1 if insts[k].type == "b" else 8) for k in st),
        "deepest_lookback_months": max((S.hist_depth[k] for k in st), default=0),
        "declared": {k: v for k, v in sp.cfg.items() if k in ("lookback_bounds", "extra_arg_ranges") and v},
        "problems": S.problems,
    }


if __name__ == "__main__":
    out = {m: facts(m) for m in MODELS}
    p = os.path.join(ROOT, "results", "schedule_facts.json")
    json.dump(out, open(p, "w"), indent=1)
    for m, f in out.items():
        print(m, {k: v for k, v in f.items() if k not in ("lazy_checked", "problems")})
