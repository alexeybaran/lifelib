"""DV01's double set on this back end's CPU loop form, by the method of backends/precision/find_double_set.py:
try candidate sets (smallest first, in the order given), then prune the first passing set one member at a time while
the precision test still passes on both books (shipped, twins1050).

    python3 find_double_set_rust.py MODEL "set1;set2;..." [--prune]     (a set is comma-separated names)
Writes results-cloud/double_search_MODEL.json; prints one line per trial.
"""
import json, os, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
BACK = os.path.dirname(HERE)
OUT = os.path.join(HERE, "build", "dsearch")
BOOKS = ("shipped", "twins1050")


def sh(args, env=None):
    p = subprocess.run(args, capture_output=True, text=True, env=env)
    r = json.loads([l for l in p.stdout.splitlines() if l.startswith("{")][-1])
    if not r.get("ok"):
        raise RuntimeError(r.get("error"))
    return r


def run(model, prec, tag, double=None):
    env = dict(os.environ)
    if double is not None:
        env["RB_DOUBLE"] = ",".join(double)
    sh([os.path.join(HERE, "run.sh"), "loop-build", model, prec], env)
    res = {}
    for b in BOOKS:
        r = sh([os.path.join(HERE, "run.sh"), "loop-run", model, b, "4", prec, os.path.join(OUT, tag, b)], env)
        res[b] = r["best_s"]
    return res


def test(model, tag):
    out = {}
    ok = True
    for b in BOOKS:
        j = os.path.join(OUT, tag, b, "check.json")
        subprocess.run([sys.executable, os.path.join(BACK, "precision", "precision_check.py"), model,
                        os.path.join(OUT, "f64", b), os.path.join(OUT, tag, b), "--json", j], capture_output=True)
        r = json.load(open(j))
        ok &= r["pass"]
        out[b] = {k.split(" (")[0]: v["worst"] for k, v in r["tests"].items()}
    return ok, out


def main():
    model, sets = sys.argv[1], [[x for x in s.split(",") if x] for s in sys.argv[2].split(";")]
    prune = "--prune" in sys.argv
    log = {"model": model, "tried": []}
    t = run(model, "f64", "f64")
    log["f64_s"] = t
    t = run(model, "f32", "f32")
    ok, w = test(model, "f32")
    log["f32"] = {"pass": ok, "worst": w, "s": t}
    print(f"f32: {'PASS' if ok else 'FAIL'} {w} {t}", flush=True)
    found = None
    for k, s in enumerate(sets):
        tag = f"try{k}"
        t = run(model, "mixed", tag, s)
        ok, w = test(model, tag)
        log["tried"].append({"double": s, "pass": ok, "worst": w, "s": t})
        print(f"{'PASS' if ok else 'fail'} {{{', '.join(s)}}}: {w} {t}", flush=True)
        if ok:
            found = s
            break
    if found and prune:
        cur = list(found)
        for x in list(found):
            trial = [y for y in cur if y != x]
            tag = "prune_" + x
            t = run(model, "mixed", tag, trial)
            ok, w = test(model, tag)
            log["tried"].append({"double": trial, "pass": ok, "worst": w, "s": t, "dropped": x})
            print(f"{'drop' if ok else 'keep'} {x}: {w}", flush=True)
            if ok:
                cur = trial
        found = cur
    log["double"] = found
    os.makedirs(os.path.join(HERE, "results-cloud"), exist_ok=True)
    json.dump(log, open(os.path.join(HERE, "results-cloud", f"double_search_{model}.json"), "w"), indent=1)
    print(f"double set for {model}: {found}")


if __name__ == "__main__":
    main()
