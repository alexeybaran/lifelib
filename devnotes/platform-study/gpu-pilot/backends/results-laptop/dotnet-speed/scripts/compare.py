"""Interleaved A/B timing of two builds of the .NET loop form (backends/dotnet-speed): MYGA, ULSG, VA (timing) and
DV01 (twins1050), loop f64, 1 worker. Rounds of one process per state and model (warm-up + 1 timed run), the order
alternated; 5 rounds, then 5 more (up to 15) while a model's two sides are not separated. Separated: best and median
differ in the same direction by more than 1%, or both differ by less than 1% (equal).
Usage: compare.py OUTDIR NAME_A BUILD_A NAME_B BUILD_B [models]"""
import json, os, subprocess, sys, statistics
BACK = os.path.expanduser("~/claude/lifelib/devnotes/platform-study/gpu-pilot/backends")
C = os.path.join(BACK, "dotnet-speed")
ENV = dict(os.environ, DOTNET_ROOT=f"{C}/.toolchain/dotnet", PATH=f"{C}/.toolchain/dotnet:" + os.environ["PATH"],
           DOTNET_CLI_TELEMETRY_OPTOUT="1", DOTNET_NOLOGO="1", PILOT_REPS="1")
BOOK = {"myga": "timing", "ulsg": "timing", "va": "timing", "dv01": "twins1050"}
def exe(build, m, prec="f64"):
    d = f"{build}/{m}/loop-{prec}/bin/Release/net10.0"
    native = f"{d}/native/Backend"
    return [native] if os.path.isfile(native) else ["dotnet", f"{d}/Backend.dll"]
def run(build, m, book, w=1, prec="f64", reps=1):
    ind = open(f"{build}/{m}/inputs_dir").read().strip()
    out = os.path.expanduser(f"~/ddiag/speed-out/{os.path.basename(build)}/{m}-{book}-{w}-{prec}")
    os.makedirs(out, exist_ok=True)
    p = subprocess.run(exe(build, m, prec) + [ind, book, str(w), out, m], env=dict(ENV, PILOT_REPS=str(reps)), capture_output=True, text=True)
    return json.loads(p.stdout.strip().splitlines()[-1])
def stat(x): return min(x), statistics.median(x)
def verdict(a, b):
    (ba, ma), (bb, mb) = stat(a), stat(b)
    db, dm = (bb / ba - 1) * 100, (mb / ma - 1) * 100
    if abs(db) < 1 and abs(dm) < 1: return db, dm, "equal"
    if db < -1 and dm < -1: return db, dm, "B faster"
    if db > 1 and dm > 1: return db, dm, "B slower"
    return db, dm, None
if __name__ == "__main__":
    out, na, ba, nb, bb = sys.argv[1:6]
    models = sys.argv[6].split(",") if len(sys.argv) > 6 else ["myga", "ulsg", "va", "dv01"]
    T = {m: {na: [], nb: []} for m in models}
    pending = list(models); rnd = 0
    while pending and rnd < 15:
        for m in pending:
            order = [(na, ba), (nb, bb)] if rnd % 2 == 0 else [(nb, bb), (na, ba)]
            for n, b in order:
                r = run(b, m, BOOK[m])
                T[m][n].append(r["best_s"])
        rnd += 1
        if rnd >= 5 and rnd % 5 == 0:
            pending = [m for m in pending if verdict(T[m][na], T[m][nb])[2] is None]
    rows = []
    for m in models:
        db, dm, v = verdict(T[m][na], T[m][nb])
        (ba_, ma), (bb_, mb) = stat(T[m][na]), stat(T[m][nb])
        rows.append({"model": m, "book": BOOK[m], "rounds": len(T[m][na]), na: T[m][na], nb: T[m][nb], "best_a": ba_, "best_b": bb_,
                     "median_a": ma, "median_b": mb, "best_change_pct": db, "median_change_pct": dm, "verdict": v or "not separated after 15"})
        print(f"| {m} | {BOOK[m]} | {ba_:.4f} ({ma:.4f}) | {bb_:.4f} ({mb:.4f}) | {db:+.1f}% ({dm:+.1f}%) | {len(T[m][na])} | {v or 'not separated'} |", flush=True)
    os.makedirs(out, exist_ok=True)
    json.dump({"a": na, "b": nb, "rows": rows}, open(os.path.join(out, f"{na}--{nb}.json"), "w"), indent=1)
