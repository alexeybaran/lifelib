"""Final measurements of the best state (b3-hist) against the main back end's build (b0-main), interleaved, 5 rounds
(one process each, warm-up + 1 timed run): 8 and 16 workers f64 at 100,000 policies (DV01: twins1050), 8 workers f32;
and start-up: process wall time on the shipped book with no timed run, for main, the best state (JIT) and AOT.
Usage: finalt.py OUTJSON"""
import json, os, sys, time, subprocess, statistics
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import compare as CM
C = CM.C
A, B, AOT = f"{C}/b0-main", f"{C}/b3-hist", f"{C}/b5-aot"
res = {"scaling": [], "startup": []}
for w, prec in ((8, "f64"), (16, "f64"), (8, "f32")):
    for m in ("myga", "ulsg", "va", "dv01"):
        book = "twins1050" if m == "dv01" else "100000"
        T = {"main": [], "best": []}
        for r in range(5):
            for n, b in ([("main", A), ("best", B)] if r % 2 == 0 else [("best", B), ("main", A)]):
                T[n].append(CM.run(b, m, book, w, prec, 1)["best_s"])
        (ba, ma), (bb, mb) = CM.stat(T["main"]), CM.stat(T["best"])
        row = {"model": m, "book": book, "workers": w, "prec": prec, "main": T["main"], "best": T["best"],
               "best_change_pct": (bb / ba - 1) * 100, "median_change_pct": (mb / ma - 1) * 100}
        res["scaling"].append(row)
        print(f"| {m} | {book} | {w} | {prec} | {ba:.4f} ({ma:.4f}) | {bb:.4f} ({mb:.4f}) | {row['best_change_pct']:+.1f}% ({row['median_change_pct']:+.1f}%) |", flush=True)
for m in ("myga", "ulsg", "va", "dv01"):
    T = {"main": [], "best": [], "aot": []}
    for r in range(5):
        for n, b in [("main", A), ("best", B), ("aot", AOT)][::(1 if r % 2 == 0 else -1)]:
            ind = open(f"{b}/{m}/inputs_dir").read().strip()
            out = os.path.expanduser(f"~/ddiag/speed-out/startup/{n}-{m}"); os.makedirs(out, exist_ok=True)
            t0 = time.perf_counter()
            p = subprocess.run(CM.exe(b, m) + [ind, "shipped", "1", out, m], env=dict(CM.ENV, PILOT_REPS="0"), capture_output=True, text=True)
            T[n].append(time.perf_counter() - t0)
            assert json.loads(p.stdout.strip().splitlines()[-1])["ok"]
    row = {"model": m, **{k: v for k, v in T.items()}}
    res["startup"].append(row)
    print(f"| {m} | startup | " + " | ".join(f"{k} {min(v):.3f} ({statistics.median(v):.3f})" for k, v in T.items()) + " |", flush=True)
json.dump(res, open(sys.argv[1], "w"), indent=1)
