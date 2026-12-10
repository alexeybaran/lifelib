"""One runner for every platform's back end (the WSL2 laptop run, or any Linux machine): it calls each platform's
backends/<platform>/run.sh with the common commands of BACKEND-TASK.md, checks every output, and writes one results
file and one table per platform plus a summary across platforms.

    python3 backends/runner/run_platforms.py [--platforms reference:cupy,reference:ilgpu,julia,rust,...]
        [--models myga,ulsg,va] [--sizes timing,100000,1000000] [--workers 1,all] [--precs f64,f32,mixed]
        [--parts loop,gpu,check-cpu] [--reps 3] [--out backends/results-laptop] [--quick]

A platform is a folder backends/<name>/ with an executable run.sh. "name:ROUTE" runs it with PILOT_GPU_ROUTE=ROUTE
(for a platform that delivers more than one GPU route; `run.sh gpu-routes` lists them). A command that fails, or
prints no JSON line, is recorded with its error text and the run goes on.
"""
import argparse, datetime, json, math, os, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
BACK = os.path.dirname(HERE)
ROOT = os.path.dirname(BACK)
sys.path[:0] = [ROOT, os.path.join(ROOT, "gpu")]
import numpy as np                                     # noqa: E402

LOG = None


def log(msg):
    line = f"[{datetime.datetime.now().strftime('%H:%M:%S')}] {msg}"
    print(line, flush=True)
    if LOG:
        LOG.write(line + "\n"); LOG.flush()


def sched(model):
    s = json.load(open(os.path.join(BACK, "schedule", f"{model}.json")))
    s["_inputs"] = os.path.normpath(os.path.join(BACK, "schedule", s["inputs"]["dir"]))
    return s


class Refs:
    """The references of one model: shipped per-policy results, timing totals, and totals of a book of N."""

    def __init__(self, s):
        d = s["_inputs"]
        self.s = s
        P, T, Q = s["inputs"]["points"], s["inputs"]["T"], len(s["quantities"])
        self.shipped = np.fromfile(os.path.join(d, "results_shipped.bin"), "<f8").reshape(P, Q, T)
        self.timing = np.fromfile(os.path.join(d, "expected_timing.bin"), "<f8").reshape(Q, T)

    def totals(self, N):
        if N == self.s["inputs"]["timing_policies"]:
            return self.timing
        P = self.shipped.shape[0]
        cnt = np.bincount(np.arange(N) % P, minlength=P).astype(np.float64)
        out = np.zeros(self.shipped.shape[1:])
        for q in range(out.shape[0]):
            for t in range(out.shape[1]):
                out[q, t] = math.fsum(cnt * self.shipped[:, q, t])
        return out


def check(a, ref):
    a, ref = np.asarray(a, dtype=np.float64), np.asarray(ref)
    if a.size != ref.size:
        return {"pass": False, "error": f"{a.size} values for {ref.size}"}
    a = a.reshape(ref.shape)
    err = np.abs(a - ref)
    ok = (err <= 1e-6 + 1e-10 * np.abs(ref)) | (a == ref)
    rel = err / np.where(ref == 0, 1.0, np.abs(ref))
    sig = np.abs(ref) >= 1e-3 * max(1.0, float(np.abs(ref).max()))
    return {"values": int(a.size), "within_tolerance": int(ok.sum()), "bit_equal": int((a == ref).sum()),
            "pass": bool(ok.all()), "max_abs_diff": float(np.nanmax(err)), "max_rel_diff": float(np.nanmax(rel)),
            "max_rel_diff_significant": float(np.nanmax(rel[sig])) if sig.any() else 0.0}


def call(plat, route, args, timeout):
    """Run backends/<plat>/run.sh ARGS; the JSON object is the last stdout line that parses as JSON."""
    env = dict(os.environ)
    if route:
        env["PILOT_GPU_ROUTE"] = route
    t0 = time.perf_counter()
    try:
        p = subprocess.run([os.path.join(BACK, plat, "run.sh")] + [str(x) for x in args], capture_output=True,
                           text=True, env=env, timeout=timeout, cwd=os.path.join(BACK, plat))
    except subprocess.TimeoutExpired:
        return {"ok": False, "error": f"timeout after {timeout} s", "wall_s": timeout}
    except OSError as e:
        return {"ok": False, "error": f"cannot run: {e}"}
    r = None
    for ln in reversed(p.stdout.strip().splitlines()):
        try:
            r = json.loads(ln); break
        except ValueError:
            continue
    if not isinstance(r, dict):
        r = {"ok": False, "error": f"no JSON line (exit {p.returncode}): {(p.stderr or p.stdout)[-2000:]}"}
    r["wall_s"] = time.perf_counter() - t0
    if p.returncode != 0 and r.get("ok"):
        r["ok"], r["error"] = False, f"exit code {p.returncode}"
    if not r.get("ok") and p.stderr:
        r["stderr_tail"] = p.stderr[-2000:]
    return r


def book_n(s, b):
    return s["inputs"]["points"] if b == "shipped" else s["inputs"]["timing_policies"] if b == "timing" else int(b)


def out_path(s, b, out):
    if b == "shipped": return os.path.join(out, s["check"]["shipped_out"])
    if b == "timing": return os.path.join(out, s["check"]["timing_out"])
    return os.path.join(out, f"totals_{int(b)}.bin")


CHECK_DV01 = os.path.normpath(os.path.join(ROOT, "..", "round2", "pilot-inputs", "check_outputs.py"))


def verify_dv01(b, out, prec, s=None):
    """DV01: check_outputs.py on the shipped and twins1050 books (no reference for other sizes); the 25 bp variant
    has its own expected folder (the schedule's check.inputs_dir)."""
    if b not in ("shipped", "twins1050"):
        return {"pass": None, "note": "no reference for this book"}
    script, ind = CHECK_DV01, os.path.dirname(CHECK_DV01)
    if s and s.get("check", {}).get("inputs_dir"):
        script = os.path.normpath(os.path.join(BACK, "schedule", s["check"]["script"]))
        ind = os.path.normpath(os.path.join(BACK, "schedule", s["check"]["inputs_dir"]))
    p = subprocess.run([sys.executable, script, b, out, ind], capture_output=True, text=True)
    lines = [l for l in p.stdout.splitlines() if "timing" not in l]
    c = {"pass": p.returncode == 0, "lines": lines}
    if prec != "f64":
        c["float32"] = True
        c["max_rel_diff_significant"] = max([float(l.split("max relative ")[1].split(":")[0]) for l in lines
                                             if "max relative " in l] or [float("nan")])
    return c


def verify(s, refs, b, out, prec="f64"):
    p = out_path(s, b, out)
    if not os.path.isfile(p):
        return {"pass": False, "error": f"missing {os.path.basename(p)}"}
    a = np.fromfile(p, "<f8")
    c = check(a, refs.shipped if b == "shipped" else refs.totals(book_n(s, b)))
    if prec != "f64":
        c["float32"] = True               # reported as the largest relative difference, not as pass / fail
    return c


def reference_outputs(model, out):
    """The reference f64 outputs of a model (shipped results, discrete cells, timing totals), from the reference
    interpreter: the second comparison of the precision test. Made once per model and run."""
    d = os.path.join(out, "reference-f64", model)
    s = sched(model)
    if not os.path.isfile(os.path.join(d, s["check"]["timing_out"])):
        for b in ("shipped", "timing"):
            subprocess.run([sys.executable, os.path.join(BACK, "reference", "interp.py"),
                            os.path.join(BACK, "schedule", f"{model}.json"), "--book", b, "--out", d],
                           check=True, capture_output=True)
    return d


def run_platform(spec, a, ncpu, res_all):
    plat, _, route = spec.partition(":")
    name = spec.replace(":", "-")
    out = os.path.join(a.out, name)
    os.makedirs(out, exist_ok=True)
    res = {"platform": plat, "route": route or None, "cases": [], "builds": [], "checks_cpu": []}
    res_all["platforms"][name] = res
    workers = sorted({ncpu if w == "all" else int(w) for w in a.workers.split(",")})
    for model in a.models.split(","):
        s = sched(model)
        nested = "levels" in s                                   # DV01: its own books, checker and outputs
        refs = None if nested else Refs(s)
        books = (["shipped", "twins1050"] + [x for x in a.sizes.split(",") if x.isdigit()]) if nested else \
            ["shipped"] + a.sizes.split(",")
        tmpb = os.path.join(out, "tmp", model)
        if "loop" in a.parts:
            for prec in a.precs.split(","):
                tmp = os.path.join(tmpb, f"loop-{prec}")
                r = call(plat, route, ["loop-build", model, prec], a.timeout); r.update({"model": model, "precision": prec})
                res["builds"].append(r)
                log(f"{name} {model} loop-build {prec}: {'ok' if r.get('ok') else 'ERROR ' + str(r.get('error'))[:300]}")
                if not r.get("ok"):
                    continue
                for b in books:
                    for w in ([1] if b == "shipped" else workers):
                        o = os.path.join(tmp, b) if nested else tmp
                        r = call(plat, route, ["loop-run", model, b, w, prec, o], a.timeout)
                        r.update({"part": "loop", "model": model, "book": b, "workers": w, "precision": prec})
                        if r.get("ok"):
                            r["check"] = verify_dv01(b, o, prec, s) if nested else verify(s, refs, b, tmp, prec)
                        res["cases"].append(r)
                        log(f"{name} {model} loop {b} x{w} {prec}: " + (f"best {r['best_s']:.3f} s, check "
                            f"{'pass' if r['check'].get('pass') else 'max rel %.1e' % r['check'].get('max_rel_diff_significant', float('nan'))}"
                            if r.get("ok") else "ERROR " + str(r.get("error"))[:300]))
        if "gpu" in a.parts or "check-cpu" in a.parts:
            for prec in a.precs.split(","):
                if "check-cpu" in a.parts:
                    r = call(plat, route, ["gpu-check-cpu", model, prec], a.timeout)
                    r.update({"model": model, "precision": prec}); res["checks_cpu"].append(r)
                    log(f"{name} {model} gpu-check-cpu {prec}: {'ok' if r.get('ok') else 'NOT OK ' + str(r.get('error') or r.get('checks'))[:300]}")
                if "gpu" not in a.parts:
                    continue
                r = call(plat, route, ["gpu-build", model, prec], a.timeout); r.update({"model": model, "precision": prec})
                res["builds"].append(r)
                log(f"{name} {model} gpu-build {prec}: {'ok' if r.get('ok') else 'ERROR ' + str(r.get('error'))[:300]}")
                if not r.get("ok"):
                    continue
                tmp = os.path.join(tmpb, f"gpu-{prec}")
                for b in books:
                    o = os.path.join(tmp, b) if nested else tmp
                    r = call(plat, route, ["gpu-run", model, b, prec, o], a.timeout)
                    r.update({"part": "gpu", "model": model, "book": b, "precision": prec})
                    if r.get("ok"):
                        r["check"] = verify_dv01(b, o, prec, s) if nested else verify(s, refs, b, tmp, prec)
                    res["cases"].append(r)
                    log(f"{name} {model} gpu {b} {prec}: " + (f"kernel {r['best_s']:.3f} s, check "
                        f"{'pass' if r['check'].get('pass') else 'max rel %.1e' % r['check'].get('max_rel_diff_significant', float('nan'))}"
                        if r.get("ok") else "ERROR " + str(r.get("error"))[:300]))
        # the precision test: f32 and mixed against this platform's own f64, and against the reference f64
        refd = None
        if not nested:
            try:
                refd = reference_outputs(model, a.out)
            except Exception as e:
                log(f"{name} {model}: reference outputs not made: {e}")
        for part in ("loop", "gpu"):
            own = os.path.join(tmpb, f"{part}-f64", "shipped" if nested else "")
            for prec in ("f32", "mixed"):
                cand = os.path.join(tmpb, f"{part}-{prec}", "shipped" if nested else "")
                if not os.path.isdir(cand):
                    continue
                for against, ref in (("own f64", own), ("reference f64", refd)):
                    if not ref or not os.path.isdir(ref):
                        continue
                    j = os.path.join(cand, f"precision_check_{against.split()[0]}.json")
                    p = subprocess.run([sys.executable, os.path.join(BACK, "precision", "precision_check.py"), model,
                                        ref, cand, "--json", j], capture_output=True, text=True)
                    pc = json.load(open(j)) if os.path.isfile(j) else {"pass": False,
                                                                        "error": p.stdout[-1000:] + p.stderr[-1000:]}
                    pc.update({"model": model, "part": part, "precision": prec, "against": against, "text": p.stdout})
                    res.setdefault("precision", []).append(pc)
                    log(f"{name} {model} precision {part} {prec} vs {against}: {'PASS' if pc.get('pass') else 'FAIL'}")
    with open(os.path.join(out, "results.json"), "w") as f:
        json.dump(res, f, indent=1)
    with open(os.path.join(out, "results.md"), "w") as f:
        f.write(table(name, res, ncpu))


def fmt(x, f="{:.3f}"):
    return "" if x is None else f.format(x)


def _find(C, **kw):
    for c in C:
        if all(c.get(k) == v for k, v in kw.items()):
            return c
    return None


def _t(c):
    if c is None: return ""
    return "ERROR" if not c.get("ok") else fmt(c.get("best_s"))


def _ok(c):
    if c is None: return "-"
    if not c.get("ok"): return "error"
    ch = c.get("check", {})
    if "pass" in ch and ch["pass"] is None: return "n/a"
    if ch.get("float32"): return f"rel {ch.get('max_rel_diff_significant', float('nan')):.1e}"
    return "pass" if ch.get("pass") else "FAIL"


def _sp(ref, g):
    return f"{ref['best_s'] / g['best_s']:.1f}" if (ref and g and ref.get("ok") and g.get("ok")) else ""


def table(name, res, ncpu):
    """The same tables for every platform."""
    C = res["cases"]
    L = [f"# {name}", "",
         f"Times in seconds, best of the timed runs after a warm-up. Loop: the whole book on W workers. GPU: kernel time "
         f"over every chunk, without transfers. Speed-up = loop on all {ncpu} workers (f64, and in the row's own "
         f"precision) / GPU kernel. Correctness: the checker's tolerance for f64; for f32 and mixed the largest relative "
         f"difference from the reference (the precision test is the next table).", "",
         "| model | policies | precision | loop 1 worker | loop all workers | GPU kernel | GPU policies/s | speed-up over loop f64 / same precision | "
         "compile | host-to-device | device-to-host | peak device MB | correctness loop / GPU |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    models = list(dict.fromkeys(c["model"] for c in C))
    for m in models:
        for b in dict.fromkeys(c["book"] for c in C if c["model"] == m):
            for prec in ("f64", "f32", "mixed"):
                g = _find(C, model=m, book=b, part="gpu", precision=prec)
                l1 = _find(C, model=m, book=b, part="loop", workers=1, precision=prec)
                ln = _find(C, model=m, book=b, part="loop", workers=ncpu, precision=prec)
                if g is None and l1 is None and ln is None:
                    continue
                ref64 = _find(C, model=m, book=b, part="loop", workers=ncpu, precision="f64")
                pol = (l1 or ln or g).get("policies")
                ok = g and g.get("ok")
                L.append(f"| {m.upper()} | {pol if pol is not None else b} | {prec} | {_t(l1)} | {_t(ln)} | {_t(g)} | "
                         f"{fmt(g.get('policies_per_s'), '{:,.0f}') if ok else ''} | {_sp(ref64, g)} / {_sp(ln, g)} | "
                         f"{fmt(g.get('compile_s'), '{:.2f}') if ok else ''} | {fmt(g.get('h2d_s'), '{:.3f}') if ok else ''} | "
                         f"{fmt(g.get('d2h_s'), '{:.4f}') if ok else ''} | {fmt(g.get('peak_device_mb'), '{:.0f}') if ok else ''} | "
                         f"{_ok(ln or l1)} / {_ok(g)} |")
    if res.get("precision"):
        L += ["", "## Precision test (f32 and mixed against this platform's f64; backends/precision/precision_check.py)", "",
              "| model | form | variant | against | (i) monthly totals | (ii) cash-flow sums | (iii) state per policy | (iv) discrete | result |",
              "|---|---|---|---|---|---|---|---|---|"]
        for pc in res["precision"]:
            t = pc.get("tests", {})
            def w(prefix, key):
                v = [x.get(key) for k, x in t.items() if k.startswith(prefix)]
                return ", ".join(str(x) for x in v if x is not None)
            L.append(f"| {pc['model'].upper()} | {pc['part']} | {pc['precision']} | {pc.get('against', 'own f64')} | {w('(i)', 'worst rel')} | "
                     f"{w('(ii)', 'worst rel')} | {w('(iii)', 'worst (of policy max)')} | "
                     f"{w('(iv)', 'differing cell values')} | {'PASS' if pc.get('pass') else 'FAIL'} |")
    errs = [c for c in C if not c.get("ok")] + [b for b in res["builds"] if not b.get("ok")]
    if errs:
        L += ["", "## Errors", ""] + [f"- {e.get('command', e.get('part'))} {e.get('model')} {e.get('book', '')} "
                                      f"{e.get('precision', '')}: {str(e.get('error'))[:500]}" for e in errs]
    if res["checks_cpu"]:
        L += ["", "## Checks without a GPU", ""] + [f"- {c['model']} {c['precision']}: {'ok' if c.get('ok') else 'NOT OK'} "
                                                     f"{json.dumps(c.get('checks') or c.get('error'))[:600]}" for c in res["checks_cpu"]]
    return "\n".join(L) + "\n"


def summary(res_all, ncpu):
    """The headline: GPU single and mixed precision against the all-core CPU loop in double and in single."""
    names = list(res_all["platforms"])
    L = ["# Back ends: summary", "",
         f"Per model, at the largest book run: GPU kernel seconds in f32 and mixed precision, and in brackets the speed-up "
         f"over the same platform's CPU loop on all {ncpu} workers in f64 / in f32. Precision: the precision test's result "
         f"for the GPU variant (precision_check.py).", "",
         "| model | book | " + " | ".join(names) + " |", "|---|---|" + "---|" * len(names)]
    models = sorted({c["model"] for r in res_all["platforms"].values() for c in r["cases"]})
    for m in models:
        books = sorted({c["book"] for r in res_all["platforms"].values() for c in r["cases"] if c["model"] == m
                        and c["book"] != "shipped"}, key=lambda b: (b != "timing", int(b) if b.isdigit() else 0))
        for b in books[-1:] + ([books[0]] if len(books) > 1 else []):
            row = []
            for nm in names:
                r = res_all["platforms"][nm]
                C = r["cases"]
                l64 = _find(C, model=m, book=b, part="loop", workers=ncpu, precision="f64")
                l32 = _find(C, model=m, book=b, part="loop", workers=ncpu, precision="f32")
                cell = []
                if l64 and l64.get("ok"): cell.append(f"loop f64 {l64['best_s']:.2f}")
                if l32 and l32.get("ok"): cell.append(f"loop f32 {l32['best_s']:.2f}")
                for prec in ("f32", "mixed", "f64"):
                    g = _find(C, model=m, book=b, part="gpu", precision=prec)
                    if g is None: continue
                    if not g.get("ok"): cell.append(f"{prec} error"); continue
                    pt = next((pc for pc in r.get("precision", []) if pc["model"] == m and pc["part"] == "gpu"
                               and pc["precision"] == prec and pc.get("against", "own f64") == "own f64"), None)
                    pr = "" if pt is None else (" ok" if pt.get("pass") else " prec FAIL")
                    cell.append(f"GPU {prec} {g['best_s']:.3f} ({_sp(l64, g)}x / {_sp(l32, g) or '-'}x){pr}")
                row.append("; ".join(cell))
            L.append(f"| {m.upper()} | {b} | " + " | ".join(row) + " |")
    return "\n".join(L) + "\n"


def main():
    global LOG
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--platforms", default="reference:cupy,reference:ilgpu,julia,rust,dotnet,codon,mojo,python,jax")
    ap.add_argument("--models", default="myga,ulsg,va")
    ap.add_argument("--sizes", default="timing,100000,1000000")
    ap.add_argument("--workers", default="1,all", help="loop workers, e.g. 1,8 or 1,all")
    ap.add_argument("--precs", default="f64,f32,mixed")
    ap.add_argument("--parts", default="loop,gpu", help="loop, gpu, check-cpu")
    ap.add_argument("--reps", type=int, default=3)
    ap.add_argument("--timeout", type=int, default=3600, help="seconds per command")
    ap.add_argument("--out", default=os.path.join(BACK, "results-laptop"))
    ap.add_argument("--quick", action="store_true", help="the timing book only, 1 timed run")
    a = ap.parse_args()
    if a.quick:
        a.sizes, a.reps = "timing", 1
    os.environ["PILOT_REPS"] = str(a.reps)
    os.makedirs(a.out, exist_ok=True)
    LOG = open(os.path.join(a.out, "log.txt"), "a")
    from run_gpu_pilot import machine
    ncpu = os.cpu_count() or 1
    res_all = {"args": vars(a), "machine": machine(), "platforms": {}}
    log(f"machine: {json.dumps(res_all['machine'])}")
    for spec in a.platforms.split(","):
        plat = spec.partition(":")[0]
        if not os.path.isfile(os.path.join(BACK, plat, "run.sh")):
            log(f"{spec}: no backends/{plat}/run.sh: skipped")
            res_all["platforms"][spec.replace(":", "-")] = {"platform": plat, "skipped": "no run.sh", "cases": [],
                                                          "builds": [], "checks_cpu": []}
            continue
        t0 = time.perf_counter()
        try:
            run_platform(spec, a, ncpu, res_all)
        except Exception as e:
            log(f"{spec}: runner error {type(e).__name__}: {e}")
        log(f"{spec}: done in {(time.perf_counter() - t0) / 60:.1f} min")
    with open(os.path.join(a.out, "results.json"), "w") as f:
        json.dump(res_all, f, indent=1)
    with open(os.path.join(a.out, "summary.md"), "w") as f:
        f.write(summary(res_all, ncpu))
    log(f"done: {a.out}/summary.md, and per platform {a.out}/<platform>/results.md")


if __name__ == "__main__":
    main()
