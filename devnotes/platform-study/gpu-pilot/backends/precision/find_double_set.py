"""Find a smallest double set of a model on the CPU, with the reference interpreter's f32/mixed semantics.

    python3 find_double_set.py MODEL [--candidates a,b,c] [--max-size 3] [--out DIR]

Runs the float64 reference and the all-float32 build; if f32 passes the precision test the set is empty. Otherwise
tries every subset of the candidates, smallest first (and, within a size, in the candidates' order), and stops at
the first size with a passing subset; prints every subset tried with its worst test values. Candidates default to
every floating month cell that carries state between months (has a ring) - the variables through which rounding
error compounds.
"""
import argparse, itertools, json, os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
BACK = os.path.dirname(HERE)
PY = sys.executable


def run(model, prec, out, double=None):
    for book in ("shipped", "timing"):
        cmd = [PY, os.path.join(BACK, "reference", "interp.py"), os.path.join(BACK, "schedule", f"{model}.json"),
               "--book", book, "--prec", prec, "--out", out]
        if double is not None:
            cmd += ["--double", ",".join(double)]
        subprocess.run(cmd, check=True, capture_output=True)


def test(model, ref, cand):
    j = cand + "/check.json"
    p = subprocess.run([PY, os.path.join(HERE, "precision_check.py"), model, ref, cand, "--json", j],
                       capture_output=True, text=True)
    return json.load(open(j))


def summary(r):
    return "; ".join(f"{k.split(',')[0]} {v.get('worst rel', v.get('worst (of policy max)', v.get('differing cell values')))}"
                     f"{'' if v['pass'] else ' FAIL'}" for k, v in r["tests"].items())


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("model")
    ap.add_argument("--candidates", default=None)
    ap.add_argument("--max-size", type=int, default=3)
    ap.add_argument("--prune", default=None, help="start from this passing set and drop members while it passes")
    ap.add_argument("--out", default=os.path.join(BACK, "precision", "work"))
    a = ap.parse_args()
    S = json.load(open(os.path.join(BACK, "schedule", f"{a.model}.json")))
    base = os.path.join(a.out, a.model)
    ref = os.path.join(base, "f64"); run(a.model, "f64", ref)
    f32 = os.path.join(base, "f32"); run(a.model, "f32", f32)
    r = test(a.model, ref, f32)
    log = {"model": a.model, "f32": r, "tried": []}
    print(f"f32: {'PASS' if r['pass'] else 'FAIL'}  {summary(r)}")
    found = [] if r["pass"] else None
    if not r["pass"] and a.prune:
        cur = a.prune.split(",")
        d = os.path.join(base, "prune_start"); run(a.model, "mixed", d, cur); r = test(a.model, ref, d)
        print(f"start ({len(cur)}): {'PASS' if r['pass'] else 'FAIL'}  {summary(r)}", flush=True)
        log["tried"].append({"double": list(cur), "pass": r["pass"], "tests": r["tests"]})
        if r["pass"]:
            for x in list(cur):
                trial = [y for y in cur if y != x]
                d = os.path.join(base, "prune_" + str(len(log["tried"])))
                run(a.model, "mixed", d, trial); r = test(a.model, ref, d)
                log["tried"].append({"double": trial, "pass": r["pass"], "tests": r["tests"]})
                print(f"{'drop' if r['pass'] else 'keep'} {x}: {summary(r)}", flush=True)
                if r["pass"]: cur = trial
            found = cur
            d = os.path.join(base, "final"); run(a.model, "mixed", d, cur); log["final"] = test(a.model, ref, d)
    elif not r["pass"]:
        cands = a.candidates.split(",") if a.candidates else \
            [c["name"] for c in S["month"]["cells"] if c["type"] == "f64" and "ring_depth" in c]
        print(f"candidates ({len(cands)}): {', '.join(cands)}")
        for k in range(1, a.max_size + 1):
            for sub in itertools.combinations(cands, k):
                d = os.path.join(base, "mixed_" + "+".join(sub))[:200]
                run(a.model, "mixed", d, list(sub))
                r = test(a.model, ref, d)
                log["tried"].append({"double": list(sub), "pass": r["pass"], "tests": r["tests"]})
                print(f"{'PASS' if r['pass'] else 'fail'} {{{', '.join(sub)}}}: {summary(r)}", flush=True)
                if r["pass"]:
                    found = list(sub); break
            if found: break
    log["double"] = found
    json.dump(log, open(os.path.join(base, "search.json"), "w"), indent=1)
    print(f"double set for {a.model}: {found}")


if __name__ == "__main__":
    main()
