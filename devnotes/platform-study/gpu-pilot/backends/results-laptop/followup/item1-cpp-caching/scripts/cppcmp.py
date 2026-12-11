"""Item 1: the cpp copy's states, built in backends/cpp-item1/build-<state>. Interleaved A/B timing (as dotnet-speed's
compare.py: one process per state and model per round, warm-up + 1 timed run, the order alternated; 5 rounds, then 5 more
up to 15 while not separated; separated = best and median beyond 1% in the same direction, equal = both within 1%) and
the f64 checks with byte identity to the main build.
  cppcmp.py cmp OUTJSON A B [models] [workers] [book]      A, B: state names (main, s0, s1, s2, s3)
  cppcmp.py check STATE"""
import json, os, statistics, subprocess, sys, hashlib, glob
BACK = os.path.expanduser("~/claude/lifelib/devnotes/platform-study/gpu-pilot/backends")
C = f"{BACK}/cpp-item1"
sys.path.insert(0, f"{BACK}/runner")
import run_platforms as RP   # noqa: E402
BOOK = {"myga": "timing", "ulsg": "timing", "va": "timing", "dv01": "twins1050"}
def run(state, m, book, w=1, reps=1, prec="f64"):
    out = os.path.expanduser(f"~/c1/out/{state}/{m}-{book}-{w}-{prec}")
    os.makedirs(out, exist_ok=True)
    env = dict(os.environ, PILOT_BUILD_DIR=f"{C}/build-{state}", PILOT_DATA=os.path.expanduser(f"~/c1/data/{m}"), PILOT_REPS=str(reps))
    p = subprocess.run([f"{C}/run.sh", "loop-run", m, book, str(w), prec, out], env=env, capture_output=True, text=True, cwd=C)
    js = json.loads(p.stdout.strip().splitlines()[-1])
    js["_out"] = out
    return js
def stat(x): return min(x), statistics.median(x)
def verdict(a, b):
    (ba, ma), (bb, mb) = stat(a), stat(b)
    db, dm = (bb / ba - 1) * 100, (mb / ma - 1) * 100
    if abs(db) < 1 and abs(dm) < 1: return db, dm, "equal"
    if db < -1 and dm < -1: return db, dm, "B faster"
    if db > 1 and dm > 1: return db, dm, "B slower"
    return db, dm, None
if sys.argv[1] == "cmp":
    out, na, nb = sys.argv[2:5]
    models = sys.argv[5].split(",") if len(sys.argv) > 5 and sys.argv[5] else list(BOOK)
    w = int(sys.argv[6]) if len(sys.argv) > 6 else 1
    bk = (lambda m: sys.argv[7] if m != "dv01" else "twins1050") if len(sys.argv) > 7 else (lambda m: BOOK[m])
    T = {m: {na: [], nb: []} for m in models}
    pending, rnd = list(models), 0
    while pending and rnd < 15:
        for m in pending:
            for n in ([na, nb] if rnd % 2 == 0 else [nb, na]):
                r = run(n, m, bk(m), w)
                assert r.get("ok"), r
                T[m][n].append(r["best_s"])
        rnd += 1
        if rnd >= 5 and rnd % 5 == 0:
            pending = [m for m in pending if verdict(T[m][na], T[m][nb])[2] is None]
    rows = []
    for m in models:
        db, dm, v = verdict(T[m][na], T[m][nb])
        (ba, ma), (bb, mb) = stat(T[m][na]), stat(T[m][nb])
        rows.append({"model": m, "book": bk(m), "workers": w, "rounds": len(T[m][na]), na: T[m][na], nb: T[m][nb],
                     "best_a": ba, "best_b": bb, "median_a": ma, "median_b": mb, "best_change_pct": db, "median_change_pct": dm,
                     "verdict": v or "not separated after 15"})
        print(f"| {m} | {bk(m)} | {w} | {ba:.4f} ({ma:.4f}) | {bb:.4f} ({mb:.4f}) | {db:+.1f}% ({dm:+.1f}%) | {len(T[m][na])} | {v or 'not separated'} |", flush=True)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    json.dump({"a": na, "b": nb, "rows": rows}, open(out, "w"), indent=1)
elif sys.argv[1] == "check":
    st = sys.argv[2]
    def dig(d): return {os.path.basename(f): hashlib.sha256(open(f, "rb").read()).hexdigest() for f in glob.glob(f"{d}/*.bin")}
    res = {}
    for m in BOOK:
        s = RP.sched(m)
        for b in (["shipped", "twins1050"] if m == "dv01" else ["shipped", "timing"]):
            r = run(st, m, b, 1, 1); o = r["_out"]
            c = RP.verify_dv01(s, b, o, "f64") if m == "dv01" else RP.verify(s, RP.Refs(s), b, o, "f64")
            rm = run("main", m, b, 1, 1)
            same = dig(o) == dig(rm["_out"])
            res[f"{m} {b}"] = {"ok": r.get("ok"), "pass": c.get("pass"), "errors": (r.get("errors") or {}).get("policies"),
                               "identical_to_main": same, "max_err_over_tolerance": c.get("max_err_over_tolerance")}
            print(f"{st} {m} {b}: ok={r.get('ok')} pass={c.get('pass')} error-policies={res[f'{m} {b}']['errors']} identical-to-main={same}"
                  + ("" if same else f" max_err/tol={c.get('max_err_over_tolerance')}"), flush=True)
    json.dump(res, open(f"{C}/checks-{st}.json", "w"), indent=1)
