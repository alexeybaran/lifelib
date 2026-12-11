"""Time split of a perf profile of the .NET loop form, over the timed runs only: the main thread's samples of the
last sum(runs_s) seconds of the process (start-up, JIT and the warm-up run excluded). Categories by symbol."""
import subprocess, sys, re, os, json, glob, shutil
P = "/usr/lib/linux-tools/6.8.0-155-generic/perf"
HELP = ("Ix", "U", "Hist", "DivF", "FloorDivI", "ModI", "ModF", "FloorDivF", "RoundN", "RoundI")
THUNK = (0x2e97f0, 0x2e97fa)    # libcoreclr: Math.Pow's FCall (push rbp; mov rbp,rsp; pop rbp; jmp pow@plt)
def cat(dso, sym, off):
    b = os.path.basename(dso)
    if b.startswith("libm"):
        if sym.startswith("__w_") or "@GLIBC_2.2.5" in sym or "plt" in sym:
            return "maths: glibc entry wrapper (errno/SVID)", sym
        return "maths: glibc core", sym
    if b.startswith("libcoreclr"):
        if off is not None and THUNK[0] <= off <= THUNK[1]:
            return "transition: Math.Pow FCall thunk (libcoreclr)", None
        return "runtime (libcoreclr, other)", None
    if b.startswith("libclrjit"):
        return "JIT compiler", None
    if "kernel" in dso:
        return "kernel", None
    if b.startswith("perf-") or dso.startswith("[JIT]"):
        if "IL_STUB" in sym or "PInvoke" in sym:
            return "transition: IL stub", sym
        m = re.search(r"Backend\.R::(\w+)", sym)
        if m:
            return ("helpers (out of line)" if m.group(1) in HELP else "other R helpers (out of line)"), m.group(1)
        if "Backend.M::" in sym:
            return "generated model code (inlined helpers included)", None
        if "Backend.LoopMain::" in sym:
            return "driver (policy and month loop)", None
        if "[unknown]" in sym:
            return "managed, unresolved", None
        return "other managed", None
    return "other: " + b, None
def split(d):
    for f in glob.glob(f"{d}/perf*.map"):
        shutil.copy(f, "/tmp/")
    runs = json.load(open(f"{d}/run.json"))["runs_s"]
    out = subprocess.run([P, "script", "-i", f"{d}/perf.data", "-F", "tid,time,ip,sym,dsoff", "-G"], capture_output=True, text=True).stdout
    rows = []
    for line in out.splitlines():
        m = re.match(r"^\s*(\d+)\s+([\d.]+):\s+([0-9a-f]+)\s+(.*?)\s+\((.*)\)$", line)
        if m:
            rows.append((int(m.group(1)), float(m.group(2)), m.group(4), m.group(5)))
    main = max(set(r[0] for r in rows), key=lambda t: sum(1 for r in rows if r[0] == t))
    rows = [r for r in rows if r[0] == main]
    end = rows[-1][1]; start = end - sum(runs)
    sel = [r for r in rows if r[1] >= start]
    tot, sub = {}, {}
    for _, _, sym, dsoff in sel:
        m = re.match(r"(.*)\+0x([0-9a-f]+)$", dsoff)
        dso, off = (m.group(1), int(m.group(2), 16)) if m else (dsoff, None)
        c, s = cat(dso, sym, off)
        tot[c] = tot.get(c, 0) + 1
        if s:
            sub[(c, s)] = sub.get((c, s), 0) + 1
    n = len(sel)
    return {k: 100 * v / n for k, v in tot.items()}, {k: 100 * v / n for k, v in sub.items()}, runs, n
if __name__ == "__main__":
    res = {}
    for d in sys.argv[1:]:
        t, s, runs, n = split(d)
        res[os.path.basename(d)] = {"split": t, "detail": {f"{a} | {b}": v for (a, b), v in s.items()}, "runs_s": runs, "samples": n}
        print(f"== {os.path.basename(d)}  best {min(runs):.3f} s  samples {n}")
        for k, v in sorted(t.items(), key=lambda x: -x[1]):
            print(f"  {v:6.2f}%  {k}")
        for (c, k), v in sorted(s.items(), key=lambda x: -x[1]):
            if v >= 0.1:
                print(f"           {v:6.2f}%  {k}")
    json.dump(res, open(os.path.expanduser("~/ddiag/split.json"), "w"), indent=1)
