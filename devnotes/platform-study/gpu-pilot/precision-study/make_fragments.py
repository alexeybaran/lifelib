"""Write the schedule fragments of the recommended changes: for each changed body, the original and the rewritten
body (neutral schedule JSON) and the formula text, to fragments/<model>/<body>.json.
    python3 make_fragments.py"""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import runlib as R, transforms as TR
REC = {"myga": ["stable_rates", "excess_growth"], "ulsg": ["stable_rates", "excess_growth"],
       "va": ["stable_rates", "excess_growth"], "dv01_25bp": ["stable_rates", "excess_growth", "stable_price", "kahan_pv"]}


def bodies(S):
    for b in TR.bodies(S): yield b["name"], b


for m, tl in REC.items():
    S, _ = R.load_schedule(m)
    S2, counts = TR.apply(S, tl)
    orig = {}
    for nm, b in bodies(S): orig.setdefault(nm, b)
    d = os.path.join(HERE, "fragments", m); os.makedirs(d, exist_ok=True)
    changed = sorted({r["body"] for r in S2["study_rewrites"]})
    for nm, b in bodies(S2):
        if nm in changed and not os.path.exists(os.path.join(d, nm + ".json.done")):
            rw = [r for r in S2["study_rewrites"] if r["body"] == nm]
            json.dump({"body": nm, "rewrites": rw, "formula_python": orig[nm]["formula"],
                       "original_stmts": orig[nm]["stmts"], "new_stmts": b["stmts"]},
                      open(os.path.join(d, nm + ".json"), "w"), indent=1)
    print(m, counts, len(changed), "bodies")
