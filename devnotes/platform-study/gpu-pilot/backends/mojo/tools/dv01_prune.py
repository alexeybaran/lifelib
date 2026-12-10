"""Prune a passing DV01 double set (find_double_set.py's method: drop members while the precision test still passes),
by groups first, then one at a time. Mixed builds of the CPU loop form, shipped book; the result is then checked on
twins1050.   python3 tools/dv01_prune.py START_SET LOG_JSON    (START_SET: comma-separated; most likely needed last)"""
import json, os, subprocess, sys, time

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
S = os.path.join(HERE, "build", "search")
log = []


def passes(names, book="shipped"):
    tag = "prune_%d" % len(log)
    out = os.path.join(S, tag)
    env = dict(os.environ, ONLY_SHIPPED="1" if book == "shipped" else "")
    t = time.time()
    p = subprocess.run([os.path.join(HERE, "tools", "dv01_variant.sh"), "mixed", out, ",".join(names)], env=env,
                       capture_output=True, text=True)
    if p.returncode != 0:
        raise RuntimeError(p.stdout[-2000:] + p.stderr[-2000:])
    j = os.path.join(out, "check.json")
    b = "shipped" if book == "shipped" else "twins"
    q = subprocess.run([sys.executable, os.path.join(HERE, "..", "precision", "precision_check.py"), "dv01",
                        os.path.join(S, "f64", b), os.path.join(out, b), "--json", j], capture_output=True, text=True)
    r = json.load(open(j))
    ok = bool(r.get("pass"))
    log.append({"set": names, "book": book, "pass": ok, "worst": {k: v["worst"] for k, v in r["tests"].items()},
                "s": round(time.time() - t, 1)})
    print(f"{'PASS' if ok else 'fail'} {len(names):3d} {book} {[round(v['worst'], 8) for v in r['tests'].values()]}",
          flush=True)
    return ok


def main():
    cur = [x for x in sys.argv[1].split(",") if x]
    assert passes(cur), "start set fails"
    for size in (16, 8, 4, 2, 1):
        i = 0
        while i < len(cur):
            chunk = cur[i:i + size]
            trial = cur[:i] + cur[i + size:]
            if trial and passes(trial):
                cur = trial
                print("  dropped", chunk, flush=True)
            else:
                i += size
        json.dump({"final": cur, "log": log}, open(sys.argv[2], "w"), indent=1)
    ok = passes(cur, "twins1050")
    json.dump({"final": cur, "twins1050_pass": ok, "log": log}, open(sys.argv[2], "w"), indent=1)
    print("FINAL", ",".join(cur), "twins1050", ok)


if __name__ == "__main__":
    main()
