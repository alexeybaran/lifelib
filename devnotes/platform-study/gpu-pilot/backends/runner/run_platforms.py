"""One runner for every platform's back end (the WSL2 laptop run, or any Linux machine). It calls each platform's
backends/<platform>/run.sh with the common commands of BACKEND-TASK.md, checks every output, runs the precision
test, and writes one results file and one table per platform plus a summary across platforms.

    python3 backends/runner/run_platforms.py --stage quick|full [--platforms julia,rust,...] [--models ...]
        [--cpu-only] [--workers 1,8] [--precs f64,f32,mixed] [--dv01-n 35000] [--timeout 1800]
        [--timeout-jax 900] [--out backends/results-laptop] [--fresh]
    python3 backends/runner/run_platforms.py --estimate RESULTS_DIR [--laptop-core 1.0] [--eff8 6.5]

Stages:
  quick  books: shipped and timing (MYGA, ULSG, VA); shipped and twins1050 (dv01). f64 and the main variant (f32
         everywhere: every published double set is empty; mixed only where one is not). The shipped book on 1
         worker, the others on the most workers (8). One timed run after the warm-up (PILOT_REPS=1).
  full   books: shipped, timing, 100000, 1000000; dv01 shipped, twins1050 and --dv01-n (default 35,000: the
         fastest loop, about 3.0 s per 1,050 policies on one cloud core, takes 10 to 20 s on 8 laptop threads).
         f64 and f32. 1 worker on the timing book and twins1050 (the per-core rate), 8 workers on every book. Three
         timed runs (PILOT_REPS=3). dv01_25bp (optional) with --models ...,dv01_25bp.

Per platform and model, in this order:
  1. data-prep: `run.sh data-prep MODEL OUT` once (timed), from the model folder (--models-dir, default lifelib's
     own lifelib/libraries/uslib/products). Every later command of the model reads OUT (see ENV below).
  2. loop: loop-build per precision; loop-run per book on 1 and 8 workers (the shipped book on 1).
  3. gpu-check-cpu per precision (what is checkable without a GPU): with --cpu-only, or when --parts names it.
  4. gpu (skipped with --cpu-only): gpu-build per precision; gpu-run per book.
  Precisions: f64 (the reference), f32, and mixed where the model's published double set is not empty (MYGA, ULSG):
  where it is empty (VA, dv01_25bp) mixed is the f32 build and is not run twice.
  5. precision test: f32 and mixed against the platform's own f64 and against the reference interpreter's f64,
     per form (loop, gpu) and per book with references (shipped; dv01, dv01_25bp: shipped and twins1050).

Resume: every command's result is kept in OUT/<platform>/journal.jsonl. A rerun with the same OUT skips commands
already done (successful, or stopped by the timeout: a timeout is a result) and retries the ones that failed.
--fresh starts over.

Timeouts: --timeout per command (default 1800 s). JAX's run commands get --timeout-jax (default 900 s), since its CPU
loop is about 5 times slower. A run that hits it is recorded as `timeout` and the run goes on.

ENV set for every command (each platform reads its own names; the values are the same for all):
  PILOT_REPS; PILOT_GPU_ROUTE (for "platform:route");
  model folders: PILOT_MODELS, PILOT_MODELS_DIR (the products folder), PILOT_MODEL_DIR (the model's own folder),
  PILOT_JAX_TOOLKIT (a folder whose pilot-package/models is the products folder);
  prepared data (after a successful data-prep): PILOT_DATA, PILOT_JAX_DATA (codon, dotnet and rust record the folder
  data-prep wrote, or prepare their own at build time).

A platform is a folder backends/<name>/ with an executable run.sh. "name:ROUTE" runs it with PILOT_GPU_ROUTE=ROUTE.
A command that fails, or prints no JSON line, is recorded with its error text and the run goes on.
"""
import argparse, datetime, json, math, os, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
BACK = os.path.dirname(HERE)
ROOT = os.path.dirname(BACK)
REPO = os.path.normpath(os.path.join(ROOT, "..", "..", ".."))
sys.path[:0] = [ROOT, os.path.join(ROOT, "gpu")]
import numpy as np                                     # noqa: E402

PLATFORMS = "julia,rust,dotnet,codon,mojo,cpp,jax"     # python (Python-hosted C kernels) is an optional extra
PRODUCTS = {"myga": "fixed_deferred_annuity/MYGA_US_SEC", "dv01": "fixed_deferred_annuity/MYGA_US_SEC",
            "dv01_25bp": "fixed_deferred_annuity/MYGA_US_SEC", "ulsg": "guaranteed_ul/ULSG_US_SEC",
            "va": "variable_annuity/VA_US_SEC"}
DEVICE_ORDER_FILES = ("dv01_device.bin", "dv01_device_order.bin", "dv01_gpu.bin")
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


# ----------------------------------------------------------------------------------------------- checks of outputs
class Refs:
    """The references of a single-level model: shipped per-policy results, timing totals, totals of a book of N."""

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


def book_n(s, b):
    if b == "shipped": return s["inputs"]["points"]
    if b == "timing": return s["inputs"]["timing_policies"]
    if b == "twins1050": return 1050
    return int(b)


def out_path(s, b, out):
    if b == "shipped": return os.path.join(out, s["check"]["shipped_out"])
    if b == "timing": return os.path.join(out, s["check"]["timing_out"])
    return os.path.join(out, f"totals_{int(b)}.bin")


def verify(s, refs, b, out, prec="f64"):
    p = out_path(s, b, out)
    if not os.path.isfile(p):
        return {"pass": False, "error": f"missing {os.path.basename(p)}"}
    c = check(np.fromfile(p, "<f8"), refs.shipped if b == "shipped" else refs.totals(book_n(s, b)))
    if prec != "f64":
        c["float32"] = True               # reported as the largest relative difference; the precision test judges
    return c


def verify_dv01(s, b, out, prec):
    """DV01: the schedule's checker (index-order outputs) on shipped and twins1050; the device-order totals, when a
    platform writes them, against the precision threshold (total DV01 at time 0 within 5e-3 of the index-order one)."""
    if b in ("shipped", "twins1050"):
        script = os.path.normpath(os.path.join(BACK, "schedule", s["check"]["script"]))
        ind = os.path.normpath(os.path.join(BACK, "schedule", s["check"]["inputs_dir"]))
        p = subprocess.run([sys.executable, script, b, out, ind], capture_output=True, text=True)
        lines = [l for l in p.stdout.splitlines() if "timing" not in l]
        c = {"pass": p.returncode == 0, "lines": lines[-12:]}
        if prec != "f64":
            c["float32"] = True
            c["max_rel_diff_significant"] = max([float(l.split("max relative ")[1].split(":")[0]) for l in lines
                                                 if "max relative " in l] or [float("nan")])
    else:
        c = {"pass": None, "note": "no reference for this book"}
    idx = os.path.join(out, "dv01.bin")
    for f in DEVICE_ORDER_FILES:
        p = os.path.join(out, f)
        if os.path.isfile(p) and os.path.isfile(idx):
            nk = len(s["report"]["curves"]) - 1
            dv, di = np.fromfile(p, "<f8"), np.fromfile(idx, "<f8")
            if dv.size == di.size:
                t_dev, t_idx = dv.reshape(-1, nk)[0].sum(), di.reshape(-1, nk)[0].sum()
                lim = json.load(open(os.path.join(BACK, "precision", "thresholds.json")))["dv01"]["total_dv01_t0_rel"]
                r = abs(t_dev - t_idx) / max(abs(t_idx), 1e-300)
                c["device_order"] = {"file": f, "total_dv01_t0_rel": float(r), "limit": lim, "pass": bool(r <= lim),
                                     "max_rel_per_value": float(np.max(np.abs(dv - di) / np.maximum(np.abs(di), 1e-300)))}
            break
    return c


def device_order_cpu(plat, model, prec, s):
    """DV01 device-order totals that a platform's gpu-check-cpu wrote (the kernel code run on the CPU in GPU order):
    any folder under backends/<plat>/build whose path names the model and the precision and that holds dv01.bin beside
    a device-order file. Judged like a GPU run's (total DV01 at time 0 within 5e-3 of the index-order one)."""
    out = []
    root = os.path.join(BACK, plat, "build")
    for d, _, files in os.walk(root):
        parts = os.path.relpath(d, root).split(os.sep)
        if model not in parts or prec not in parts or "dv01.bin" not in files:
            continue
        if not any(f in files for f in DEVICE_ORDER_FILES):
            continue
        c = verify_dv01(s, "none", d, prec).get("device_order")
        if c:
            book = next((b for b in ("shipped", "twins1050") if b in parts), parts[-1])
            out.append({"book": book, "folder": os.path.relpath(d, BACK), **c})
    return out


# ----------------------------------------------------------------------------------------------- calling run.sh
class Journal:
    """The results of the commands of one platform, kept on disk so that an interrupted run can resume."""

    def __init__(self, path, fresh):
        self.path, self.done = path, {}
        if fresh and os.path.isfile(path):
            os.replace(path, path + f".{int(time.time())}.old")
        if os.path.isfile(path):
            for ln in open(path):
                try:
                    r = json.loads(ln)
                except ValueError:
                    continue
                self.done[r["_key"]] = r
        self.f = open(path, "a")

    def get(self, key):
        r = self.done.get(key)
        return r if r is not None and (r.get("ok") or r.get("timeout")) else None

    def put(self, key, r):
        r["_key"] = key
        self.done[key] = r
        self.f.write(json.dumps(r) + "\n"); self.f.flush()


def call(plat, route, args, timeout, env_extra):
    """Run backends/<plat>/run.sh ARGS; the JSON object is the last stdout line that parses as JSON."""
    env = dict(os.environ)
    env.update(env_extra)
    if route:
        env["PILOT_GPU_ROUTE"] = route
    t0 = time.perf_counter()
    try:
        p = subprocess.run([os.path.join(BACK, plat, "run.sh")] + [str(x) for x in args], capture_output=True,
                           text=True, env=env, timeout=timeout, cwd=os.path.join(BACK, plat))
    except subprocess.TimeoutExpired:
        return {"ok": False, "timeout": True, "error": f"timeout after {timeout} s", "wall_s": float(timeout)}
    except OSError as e:
        return {"ok": False, "error": f"cannot run: {e}"}
    r = None
    for ln in reversed(p.stdout.strip().splitlines()):
        try:
            r = json.loads(ln)
            if isinstance(r, dict):
                break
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


def toolkit_shim(out, products):
    """A folder whose pilot-package/models is the products folder (for a platform that wants a toolkit root)."""
    d = os.path.join(out, ".models-root")
    os.makedirs(os.path.join(d, "pilot-package"), exist_ok=True)
    ln = os.path.join(d, "pilot-package", "models")
    if os.path.islink(ln) and os.readlink(ln) != products:
        os.remove(ln)
    if not os.path.lexists(ln):
        os.symlink(products, ln)
    return d


def reference_outputs(model, books, out):
    """The reference interpreter's f64 outputs of a model, made once per run folder: the second comparison of the
    precision test. Single-level: shipped and timing in one folder; DV01: one folder per book."""
    d = os.path.join(out, "reference-f64", model)
    s = sched(model)
    nested = "levels" in s
    for b in books:
        o = os.path.join(d, b) if nested else d
        probe = os.path.join(o, "liability_pv.bin") if nested else out_path(s, b, o)
        if not os.path.isfile(probe):
            subprocess.run([sys.executable, os.path.join(BACK, "reference", "interp.py"),
                            os.path.join(BACK, "schedule", f"{model}.json"), "--book", b, "--out", o],
                           check=True, capture_output=True)
    return d


def main_variant(s):
    """The headline GPU variant (owner): mixed where the published double set is not empty, else f32."""
    return "mixed" if s.get("precision", {}).get("double") else "f32"


def model_precs(a, s):
    """The precisions to run: mixed is skipped where the published set is empty, since it is then the f32 build.
    The quick stage runs f64 and the main variant only (unless --precs is given)."""
    precs = a.precs.split(",") if a.precs else ["f64", main_variant(s)]     # every set is empty now: f64, f32
    return [p for p in precs if not (p == "mixed" and main_variant(s) == "f32")]


def book_workers(a, b):
    """Workers per book: the shipped book on 1; quick: the others on the most workers only; full: 1 worker on the
    timing book and twins1050 (the per-core rate) and the most workers on every book."""
    ws = sorted({int(w) for w in a.workers.split(",")})
    if b == "shipped":
        return [ws[0]]
    if a.stage == "quick" or b not in ("timing", "twins1050"):
        return [ws[-1]]
    return ws


def stage_books(a, nested):
    if nested:
        return ["shipped", "twins1050"] + ([str(a.dv01_n)] if a.stage == "full" else [])
    return ["shipped", "timing"] + (["100000", "1000000"] if a.stage == "full" else [])


def run_platform(spec, a, res_all):
    plat, _, route = spec.partition(":")
    name = spec.replace(":", "-")
    out = os.path.join(a.out, name)
    os.makedirs(out, exist_ok=True)
    J = Journal(os.path.join(out, "journal.jsonl"), a.fresh)
    res = {"platform": plat, "route": route or None, "data_prep": [], "builds": [], "cases": [], "checks_cpu": [],
           "precision": []}
    res_all["platforms"][name] = res
    workers = sorted({int(w) for w in a.workers.split(",")})
    is_jax = plat == "jax"
    shim = toolkit_shim(a.out, a.models_dir)

    def do(args, kind, env, extra, timeout=None):
        key = json.dumps([kind] + [str(x) for x in args])
        r = J.get(key)
        if r is not None:
            r = dict(r); r["resumed"] = True
            return key, r
        r = call(plat, route, args, timeout or a.timeout, env)
        r.update(extra)
        J.put(key, r)
        return key, r

    for model in a.models.split(","):
        s = sched(model)
        nested = "levels" in s
        refs = None if nested else Refs(s)
        books = stage_books(a, nested)
        precs = model_precs(a, s)
        env = {"PILOT_REPS": str(a.reps), "PILOT_MODELS": a.models_dir, "PILOT_MODELS_DIR": a.models_dir,
               "PILOT_MODEL_DIR": os.path.join(a.models_dir, PRODUCTS[model]), "PILOT_JAX_TOOLKIT": shim}
        tmpb = os.path.join(out, "tmp", model)
        # 1. data-prep
        dd = os.path.join(out, "data", model)
        _, r = do(["data-prep", model, dd], "data-prep", env, {"model": model})
        res["data_prep"].append(r)
        log(f"{name} {model} data-prep: " + (f"ok, {r.get('prepare_s') or r.get('wall_s', 0):.3f} s" if r.get("ok")
                                             else "ERROR " + str(r.get("error"))[:300]))
        if r.get("ok"):
            env.update({"PILOT_DATA": dd, "PILOT_JAX_DATA": dd})     # codon and dotnet record data-prep's folder
            #                                                         themselves; cpp's PILOT_INPUTS is its checkers' folder
        # 2. loop
        if "loop" in a.parts:
            for prec in precs:
                _, r = do(["loop-build", model, prec], "build", env, {"model": model, "precision": prec})
                res["builds"].append(r)
                log(f"{name} {model} loop-build {prec}: {'ok' if r.get('ok') else 'ERROR ' + str(r.get('error'))[:300]}")
                if not r.get("ok"):
                    continue
                if "PILOT_DATA" not in env:          # a platform whose data layer is built by loop-build (mojo)
                    _, r = do(["data-prep", model, dd], "data-prep", env, {"model": model, "after": "loop-build"})
                    res["data_prep"].append(r)
                    log(f"{name} {model} data-prep after loop-build: " + (
                        f"ok, {r.get('prepare_s') or r.get('wall_s', 0):.3f} s" if r.get("ok")
                        else "ERROR " + str(r.get("error"))[:300]))
                    if r.get("ok"):
                        env.update({"PILOT_DATA": dd, "PILOT_JAX_DATA": dd})
                for b in books:
                    for w in book_workers(a, b):
                        o = os.path.join(tmpb, f"loop-{prec}", b) if nested else os.path.join(tmpb, f"loop-{prec}")
                        k, r = do(["loop-run", model, b, w, prec, o], "run", env,
                                  {"part": "loop", "model": model, "book": b, "workers": w, "precision": prec},
                                  timeout=a.timeout_jax if is_jax else None)
                        if r.get("ok") and "check" not in r:
                            r["check"] = verify_dv01(s, b, o, prec) if nested else verify(s, refs, b, o, prec)
                            J.put(k, r)
                        res["cases"].append(r)
                        log(f"{name} {model} loop {b} x{w} {prec}: " + _line(r))
        # 3. checks without a GPU; 4. gpu
        for prec in precs:
            if "check-cpu" in a.parts:
                _, r = do(["gpu-check-cpu", model, prec], "check-cpu", env, {"model": model, "precision": prec})
                res["checks_cpu"].append(r)
                bad = [c for c in (r.get("checks") or []) if c.get("ok") is False]
                log(f"{name} {model} gpu-check-cpu {prec}: " + ("ok" if r.get("ok") and not bad else
                    "NOT OK " + str(r.get("error") or [c.get("what") for c in bad])[:300]))
                if nested and r.get("ok"):
                    for dv in device_order_cpu(plat, model, prec, s):
                        dv.update({"model": model, "precision": prec})
                        res.setdefault("device_order_cpu", []).append(dv)
                        log(f"{name} {model} {prec} device-order totals (gpu-check-cpu, {dv['book']}): "
                            f"{dv['total_dv01_t0_rel']:.1e} ({'ok' if dv['pass'] else 'FAIL'})")
            if "gpu" not in a.parts or a.cpu_only:
                continue
            _, r = do(["gpu-build", model, prec], "build", env, {"model": model, "precision": prec})
            res["builds"].append(r)
            log(f"{name} {model} gpu-build {prec}: {'ok' if r.get('ok') else 'ERROR ' + str(r.get('error'))[:300]}")
            if not r.get("ok"):
                continue
            for b in books:
                o = os.path.join(tmpb, f"gpu-{prec}", b) if nested else os.path.join(tmpb, f"gpu-{prec}")
                k, r = do(["gpu-run", model, b, prec, o], "run", env, {"part": "gpu", "model": model, "book": b,
                                                                        "precision": prec},
                          timeout=a.timeout_jax if is_jax else None)
                if r.get("ok") and "check" not in r:
                    r["check"] = verify_dv01(s, b, o, prec) if nested else verify(s, refs, b, o, prec)
                    J.put(k, r)
                res["cases"].append(r)
                log(f"{name} {model} gpu {b} {prec}: " + _line(r, gpu=True))
        # 5. precision test
        if "precision" in a.parts:
            pbooks = ["shipped", "twins1050"] if nested else ["shipped"]
            try:
                refd = reference_outputs(model, pbooks if nested else ["shipped", "timing"], a.out)
            except Exception as e:
                refd = None
                log(f"{name} {model}: reference outputs not made: {e}")
            for part in ("loop", "gpu"):
                for b in pbooks:
                    sub = b if nested else ""
                    own = os.path.join(tmpb, f"{part}-f64", sub)
                    for prec in [p for p in precs if p != "f64"]:
                        cand = os.path.join(tmpb, f"{part}-{prec}", sub)
                        if not os.path.isfile(os.path.join(cand, "liability_pv.bin") if nested else
                                              out_path(s, "shipped", cand)):
                            continue
                        for against, ref in (("own f64", own),
                                             ("reference f64", os.path.join(refd, sub) if refd else None)):
                            if not ref or not os.path.isdir(ref):
                                continue
                            j = os.path.join(cand, f"precision_check_{against.split()[0]}.json")
                            p = subprocess.run([sys.executable, os.path.join(BACK, "precision", "precision_check.py"),
                                                model, ref, cand, "--json", j], capture_output=True, text=True)
                            pc = json.load(open(j)) if os.path.isfile(j) else {
                                "pass": False, "error": p.stdout[-1000:] + p.stderr[-1000:]}
                            pc.update({"model": model, "part": part, "book": b, "precision": prec, "against": against,
                                       "text": p.stdout})
                            res["precision"].append(pc)
                            log(f"{name} {model} precision {part} {b} {prec} vs {against}: "
                                f"{'PASS' if pc.get('pass') else 'FAIL'}{_ratio(pc)}")
    with open(os.path.join(out, "results.json"), "w") as f:
        json.dump(res, f, indent=1)
    with open(os.path.join(out, "results.md"), "w") as f:
        f.write(table(name, res, a))


def _worst(pc):
    """The largest worst/limit of a precision-check result (single-level tests report their own keys)."""
    best = None
    for v in pc.get("tests", {}).values():
        if not isinstance(v, dict):
            continue
        lim = v.get("limit")
        w = v.get("worst")
        if w is None:
            w = next((v[k] for k in v if k.startswith("worst")), None)
        try:
            w = float(w)
        except (TypeError, ValueError):
            continue
        if isinstance(lim, (int, float)) and lim:
            best = max(best or 0.0, w / lim)
    return best


def _ratio(pc):
    w = _worst(pc)
    return "" if w is None else f" (worst ratio {w:.3f})"


def _line(r, gpu=False):
    if r.get("timeout"):
        return f"TIMEOUT ({r.get('error')})"
    if not r.get("ok"):
        return "ERROR " + str(r.get("error"))[:300]
    ch = r.get("check", {})
    c = ("pass" if ch.get("pass") else "n/a" if ch.get("pass") is None else
         ("rel %.1e" % ch.get("max_rel_diff_significant", float("nan"))) if ch.get("float32") else "FAIL")
    dv = ch.get("device_order")
    if dv:
        c += f"; device-order total {dv['total_dv01_t0_rel']:.1e} ({'ok' if dv['pass'] else 'FAIL'})"
    return f"{'kernel' if gpu else 'best'} {r.get('best_s', float('nan')):.3f} s, check {c}" + \
        (" (resumed)" if r.get("resumed") else "")


# ----------------------------------------------------------------------------------------------- tables
def fmt(x, f="{:.3f}"):
    return "" if not isinstance(x, (int, float)) else f.format(x)


def _find(C, **kw):
    for c in C:
        if all(c.get(k) == v for k, v in kw.items()):
            return c
    return None


def _t(c):
    if c is None: return ""
    if c.get("timeout"): return "timeout"
    return "ERROR" if not c.get("ok") else fmt(c.get("best_s"))


def _ok(c):
    if c is None: return "-"
    if c.get("timeout"): return "timeout"
    if not c.get("ok"): return "error"
    ch = c.get("check", {})
    if "pass" in ch and ch["pass"] is None: return "n/a"
    if ch.get("float32"): return f"rel {ch.get('max_rel_diff_significant', float('nan')):.1e}"
    return "pass" if ch.get("pass") else "FAIL"


def _sp(ref, g):
    return f"{ref['best_s'] / g['best_s']:.1f}" if (ref and g and ref.get("ok") and g.get("ok") and g.get("best_s")) else ""


def table(name, res, a):
    """The same tables for every platform."""
    C = res["cases"]
    wmax = max(int(w) for w in a.workers.split(","))
    L = [f"# {name}", "", "## Data preparation (`run.sh data-prep MODEL OUT`)", "",
         "| model | result | prepare s | wall s |", "|---|---|---|---|"]
    for r in res["data_prep"]:
        L.append(f"| {r.get('model')} | {'ok' if r.get('ok') else 'ERROR: ' + str(r.get('error'))[:200]} | "
                 f"{fmt(r.get('prepare_s'), '{:.3f}')} | {fmt(r.get('wall_s'), '{:.2f}')} |")
    L += ["", "## Runs", "",
          f"Times in seconds, best of the timed runs after a warm-up. Loop: the whole book on W workers. GPU: kernel "
          f"time over every chunk, without transfers. Speed-up = loop on {wmax} workers (f64, and in the row's own "
          f"precision) / GPU kernel. Correctness: the checker's tolerance for f64; for f32 and mixed the largest "
          f"relative difference (the precision test is the next table).", "",
          f"| model | book | policies | precision | loop 1 worker | loop {wmax} workers | GPU kernel | GPU policies/s | "
          f"speed-up over loop f64 / same precision | compile | host-to-device | device-to-host | peak device MB | "
          f"correctness loop / GPU |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for m in dict.fromkeys(c["model"] for c in C if "model" in c):
        for b in dict.fromkeys(c["book"] for c in C if c.get("model") == m):
            for prec in ("f64", "f32", "mixed"):
                g = _find(C, model=m, book=b, part="gpu", precision=prec)
                l1 = _find(C, model=m, book=b, part="loop", workers=1, precision=prec)
                ln = _find(C, model=m, book=b, part="loop", workers=wmax, precision=prec)
                if g is None and l1 is None and ln is None:
                    continue
                ref64 = _find(C, model=m, book=b, part="loop", workers=wmax, precision="f64")
                pol = (l1 or ln or g).get("policies")
                ok = g and g.get("ok")
                L.append(f"| {m} | {b} | {pol if pol is not None else ''} | {prec} | {_t(l1)} | {_t(ln)} | {_t(g)} | "
                         f"{fmt(g.get('policies_per_s'), '{:,.0f}') if ok else ''} | {_sp(ref64, g)} / {_sp(ln, g)} | "
                         f"{fmt(g.get('compile_s'), '{:.2f}') if ok else ''} | {fmt(g.get('h2d_s'), '{:.3f}') if ok else ''} | "
                         f"{fmt(g.get('d2h_s'), '{:.4f}') if ok else ''} | {fmt(g.get('peak_device_mb'), '{:.0f}') if ok else ''} | "
                         f"{_ok(ln or l1)} / {_ok(g)} |")
    if res["precision"]:
        L += ["", "## Precision test (f32 and mixed; backends/precision/precision_check.py)", "",
              "| model | form | book | variant | against | worst ratio to limit | result |", "|---|---|---|---|---|---|---|"]
        for pc in res["precision"]:
            w = _worst(pc)
            L.append(f"| {pc['model']} | {pc['part']} | {pc['book']} | {pc['precision']} | {pc['against']} | "
                     f"{'' if w is None else f'{w:.3f}'} | {'PASS' if pc.get('pass') else 'FAIL'} |")
    errs = [c for c in C + res["builds"] + res["data_prep"] if not c.get("ok")]
    if errs:
        L += ["", "## Errors and timeouts", ""] + [f"- {e.get('command', e.get('part'))} {e.get('model')} "
                                                   f"{e.get('book', '')} {e.get('precision', '')}: "
                                                   f"{str(e.get('error'))[:500]}" for e in errs]
    if res.get("device_order_cpu"):
        L += ["", "## DV01 device-order totals from the checks without a GPU", "",
              "| model | precision | book | total DV01 at time 0, relative to index order | limit | result |",
              "|---|---|---|---|---|---|"]
        for d in res["device_order_cpu"]:
            L.append(f"| {d.get('model', '')} | {d.get('precision', '')} | {d['book']} | {d['total_dv01_t0_rel']:.1e} | "
                     f"{d['limit']:g} | {'PASS' if d['pass'] else 'FAIL'} |")
    if res["checks_cpu"]:
        L += ["", "## Checks without a GPU", ""] + [f"- {c.get('model')} {c.get('precision')}: "
                                                     f"{'ok' if c.get('ok') else 'NOT OK'} "
                                                     f"{json.dumps(c.get('checks') or c.get('error'))[:600]}"
                                                     for c in res["checks_cpu"]]
    return "\n".join(L) + "\n"


def _pp(pr, prec):
    x = [p for p in pr if p.get("precision") == prec]
    bad = sorted({p["model"] for p in x if not p.get("pass")})
    return f"{sum(1 for p in x if p.get('pass'))}/{len(x)} pass" + (f" (fails: {', '.join(bad)})" if bad else "")


def dry_table(res_all):
    """Per platform: data-prep, loop f64 on the timing books and twins1050, gpu-check-cpu, precision tests."""
    L = ["| platform | data-prep | loop f64 (timing books, twins1050) | gpu-check-cpu | precision mixed | "
         "precision f32 (information: all single) | minutes |", "|---|---|---|---|---|---|---|"]
    for nm, r in res_all["platforms"].items():
        if r.get("skipped"):
            L.append(f"| {nm} | skipped: {r['skipped']} | | | | |"); continue
        dp = r.get("data_prep", [])
        lc = [c for c in r["cases"] if c.get("part") == "loop" and c.get("precision") == "f64"
              and c.get("book") in ("timing", "twins1050")]
        cc = r.get("checks_cpu", [])
        pr = r.get("precision", [])
        dm = list(dict.fromkeys(x.get("model") for x in dp))
        dpok = sum(1 for m in dm if any(x.get("ok") for x in dp if x.get("model") == m))
        late = sorted({x.get("model") for x in dp if x.get("ok") and x.get("after")})
        L.append(f"| {nm} | {dpok}/{len(dm)} ok{' (after loop-build)' if late else ''} | "
                 f"{sum(1 for c in lc if c.get('ok') and c.get('check', {}).get('pass'))}/{len(lc)} pass | "
                 f"{sum(1 for c in cc if c.get('ok') and not any(x.get('ok') is False for x in (c.get('checks') or [])))}/{len(cc)} ok | "
                 f"{_pp(pr, 'mixed')} | {_pp(pr, 'f32')} | {r.get('minutes', 0):.1f} |")
    return "\n".join(L) + "\n"


def summary(res_all, a):
    names = [n for n in res_all["platforms"] if not res_all["platforms"][n].get("skipped")]
    wmax = max(int(w) for w in a.workers.split(","))
    L = ["# Back ends: summary", "", f"Stage `{a.stage}`. Machine: {json.dumps(res_all.get('machine'))}", "",
         "## Pass / fail per platform", "", dry_table(res_all), headline(res_all, names, wmax),
         f"## Times (seconds; loop on {wmax} workers; GPU kernel with its speed-up over the loop f64 / same precision)",
         "", "| model | book | " + " | ".join(names) + " |", "|---|---|" + "---|" * len(names)]
    models = list(dict.fromkeys(c["model"] for n in names for c in res_all["platforms"][n]["cases"]))
    for m in models:
        books = list(dict.fromkeys(c["book"] for n in names for c in res_all["platforms"][n]["cases"]
                                   if c["model"] == m and c["book"] != "shipped"))
        books.sort(key=lambda b: (b not in ("timing", "twins1050"), int(b) if b.isdigit() else 0))
        for b in books:
            row = []
            for nm in names:
                C = res_all["platforms"][nm]["cases"]
                l64 = _find(C, model=m, book=b, part="loop", workers=wmax, precision="f64")
                cell = []
                for prec in ("f64", "f32", "mixed"):
                    l = _find(C, model=m, book=b, part="loop", workers=wmax, precision=prec)
                    g = _find(C, model=m, book=b, part="gpu", precision=prec)
                    if l: cell.append(f"loop {prec} {_t(l)}")
                    if g: cell.append(f"GPU {prec} {_t(g)} ({_sp(l64, g) or '-'}x / {_sp(l, g) or '-'}x)")
                row.append("; ".join(cell))
            L.append(f"| {m} | {b} | " + " | ".join(row) + " |")
    return "\n".join(L) + "\n"


def headline(res_all, names, wmax):
    """Per model, at the largest book run: the main variant (mixed for MYGA and ULSG, f32 where the published set is
    empty) on the GPU and on the loop, with the GPU's speed-up over the loop in f64; f64 is the reference."""
    L = ["## Headline: the main variant at the largest book", "",
         f"Main variant: mixed where the model's published double set is not empty (MYGA, ULSG), else f32 (VA, "
         f"dv01_25bp). Cell: GPU kernel s (speed-up over the {wmax}-worker loop in f64) / loop s in the main variant; "
         f"precision test of the main variant against the platform's f64.", "",
         "| model | book | variant | " + " | ".join(names) + " |", "|---|---|---|" + "---|" * len(names)]
    models = list(dict.fromkeys(c["model"] for n in names for c in res_all["platforms"][n]["cases"]))
    for m in models:
        mv = main_variant(sched(m))
        books = list(dict.fromkeys(c["book"] for n in names for c in res_all["platforms"][n]["cases"]
                                   if c["model"] == m and c["book"] != "shipped"))
        if not books:
            continue
        b = max(books, key=lambda x: book_n(sched(m), x))
        row = []
        for nm in names:
            r = res_all["platforms"][nm]
            C = r["cases"]
            l64 = _find(C, model=m, book=b, part="loop", workers=wmax, precision="f64")
            lm = _find(C, model=m, book=b, part="loop", workers=wmax, precision=mv)
            g = _find(C, model=m, book=b, part="gpu", precision=mv)
            pt = [p for p in r.get("precision", []) if p["model"] == m and p["precision"] == mv
                  and p["against"] == "own f64"]
            cell = (f"GPU {_t(g)} ({_sp(l64, g) or '-'}x)" if g else "GPU -") + f" / loop {_t(lm)}"
            if pt:
                cell += " / prec " + ("PASS" if all(p.get("pass") for p in pt) else "FAIL")
            row.append(cell)
        L.append(f"| {m} | {b} | {mv} | " + " | ".join(row) + " |")
    return "\n".join(L) + "\n\n"


# ----------------------------------------------------------------------------------------------- time budget
def estimate(a):
    """The laptop's duration of --stage quick and --stage full, from a run's journals (any machine). Measured: data-prep
    and loop-build as they took (one build per precision run); loop runs scaled by policies from the timing book /
    twins1050, to 1 or 8 workers (--eff8) and by --laptop-core, one warm-up plus 1 (quick) or 3 (full) timed runs;
    JAX capped. Assumed for the GPU part, which cannot run here: gpu-build as long as loop-build, gpu-run as long as
    the 8-worker loop run of the same case (kernels are faster; compile and transfers are not)."""
    rows, tq, tf = [], 0.0, 0.0
    for nm in sorted(os.listdir(a.estimate)):
        j = os.path.join(a.estimate, nm, "journal.jsonl")
        if not os.path.isfile(j):
            continue
        jax = nm.startswith("jax")
        cap = a.timeout_jax if jax else a.timeout
        build, prep, rate, fixed, shipped = {}, {}, {}, {}, {}
        for ln in open(j):
            if not ln.strip():
                continue
            r = json.loads(ln)
            k = json.loads(r["_key"])
            w = float(r.get("wall_s") or 0.0)
            if k[1] == "data-prep" and r.get("ok"):
                prep[k[2]] = w
            elif k[1] == "loop-build" and r.get("ok"):
                build[(k[2], k[3])] = w
            elif k[1] == "loop-run" and r.get("ok"):
                model, book, workers, prec = k[2], k[3], int(k[4]), k[5]
                s = sched(model)
                if book == "shipped":
                    shipped[(model, prec)] = w; continue
                if book not in ("timing", "twins1050"):
                    continue
                best = float(r.get("best_s") or 0.0)
                nruns = len(r.get("runs_s") or [best]) + 1
                if workers == 1:                      # the per-core rate and the per-command start-up
                    rate[(model, prec)] = best / book_n(s, book)
                    fixed[(model, prec)] = max(0.0, w - nruns * best)
        q = f = 0.0
        for model in dict.fromkeys(m for m, _ in rate):
            s = sched(model)
            nested = "levels" in s
            mv = main_variant(s)
            q += prep.get(model, 0.0); f += prep.get(model, 0.0)
            for stage in ("quick", "full"):
                precs = ["f64", mv] if stage == "quick" else ["f64", "f32"] + (["mixed"] if mv == "mixed" else [])
                runs = 2 if stage == "quick" else 4
                books = (["twins1050"] if nested else ["timing"]) if stage == "quick" else \
                    (["twins1050", str(a.dv01_n)] if nested else ["timing", "100000", "1000000"])
                t = 0.0
                for prec in precs:
                    if (model, prec) not in rate:
                        continue
                    t += 2 * build.get((model, prec), 0.0) + shipped.get((model, prec), 0.0)   # loop + gpu build
                    for b in books:
                        ws = [8] if stage == "quick" or b not in ("timing", "twins1050") else [1, 8]
                        for wk in ws:
                            one = rate[(model, prec)] * book_n(s, b) / (1.0 if wk == 1 else a.eff8) / a.laptop_core
                            c = min(one * runs + fixed[(model, prec)], cap)
                            t += c * (2 if wk == 8 else 1)            # the 8-worker run stands in for the GPU run too
                if stage == "quick": q += t
                else: f += t
        rows.append((nm, q, f)); tq += q; tf += f
    L = ["| platform | quick (min) | full (min) |", "|---|---|---|"] + \
        [f"| {nm} | {q / 60:.1f} | {f / 60:.1f} |" for nm, q, f in rows] + \
        [f"| **all, one after another** | **{tq / 60:.0f}** | **{tf / 60:.0f}** |"]
    txt = (f"Estimated laptop durations, from the journals in {os.path.basename(os.path.normpath(a.estimate))} "
           f"(this machine). Measured here: data-prep, loop-build, and the per-core loop rate on the timing book and "
           f"twins1050 (1 worker), with each command's start-up. Scaled: by policies to each book, 8 workers at a "
           f"speed-up of {a.eff8:.1f} over 1, laptop core speed {a.laptop_core:.2f} x this machine's, one warm-up plus "
           f"1 (quick) or 3 (full) timed runs, JAX capped at {a.timeout_jax} s per command. Assumed (no GPU here): "
           f"gpu-build as long as loop-build, gpu-run as long as the 8-worker loop run of the same case.\n\n"
           + "\n".join(L) + "\n")
    print(txt)
    return txt


def main():
    global LOG
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--stage", choices=("quick", "full"), default="quick")
    ap.add_argument("--platforms", default=PLATFORMS, help=f"default {PLATFORMS}; python is an optional extra")
    ap.add_argument("--models", default="myga,ulsg,va,dv01", help="dv01 (1 bp) is scored; dv01_25bp is optional")
    ap.add_argument("--workers", default="1,8", help="loop workers (the laptop has 8 physical cores)")
    ap.add_argument("--precs", default=None, help="default: f64 and the main variant (f32 for every model now)")
    ap.add_argument("--parts", default=None, help="default loop,gpu,precision; with --cpu-only loop,check-cpu,precision")
    ap.add_argument("--cpu-only", action="store_true", help="no gpu-build / gpu-run (the cloud dry run)")
    ap.add_argument("--dv01-n", type=int, default=35000, help="the larger DV01 book of --stage full")
    ap.add_argument("--reps", type=int, default=None, help="timed runs (default: 1 quick, 3 full)")
    ap.add_argument("--timeout", type=int, default=1800, help="seconds per command")
    ap.add_argument("--timeout-jax", type=int, default=900, help="seconds per JAX run command (recorded as timeout)")
    ap.add_argument("--models-dir", default=os.path.join(REPO, "lifelib", "libraries", "uslib", "products"))
    ap.add_argument("--out", default=os.path.join(BACK, "results-laptop"))
    ap.add_argument("--fresh", action="store_true", help="ignore the journal of an earlier run in --out")
    ap.add_argument("--estimate", default=None, help="print the laptop time budget from a results folder and stop")
    ap.add_argument("--laptop-core", type=float, default=1.0, help="estimate: laptop core speed / this machine's")
    ap.add_argument("--eff8", type=float, default=6.5, help="estimate: the laptop's 8 workers' speed-up over 1")
    a = ap.parse_args()
    if a.estimate:
        open(os.path.join(a.estimate, "estimate.md"), "w").write(estimate(a))
        return
    a.reps = a.reps or (1 if a.stage == "quick" else 3)
    a.parts = a.parts or ("loop,check-cpu,precision" if a.cpu_only else "loop,gpu,precision")
    a.models_dir = os.path.abspath(a.models_dir)
    a.out = os.path.abspath(a.out)
    os.makedirs(a.out, exist_ok=True)
    LOG = open(os.path.join(a.out, "log.txt"), "a")
    try:
        from run_gpu_pilot import machine
        mach = machine()
    except Exception as e:
        mach = {"error": str(e), "cpus": os.cpu_count()}
    res_all = {"args": vars(a), "machine": mach, "platforms": {}}
    log(f"stage {a.stage}; machine: {json.dumps(mach)}")
    if not os.path.isdir(a.models_dir):
        log(f"model folder not found: {a.models_dir} (data-prep will fail; set --models-dir)")
    t_all = time.perf_counter()
    for spec in a.platforms.split(","):
        plat, name = spec.partition(":")[0], spec.replace(":", "-")
        if not os.path.isfile(os.path.join(BACK, plat, "run.sh")):
            log(f"{spec}: no backends/{plat}/run.sh: skipped")
            res_all["platforms"][name] = {"platform": plat, "skipped": "no run.sh", "cases": []}
            continue
        t0 = time.perf_counter()
        try:
            run_platform(spec, a, res_all)
        except Exception as e:
            import traceback
            log(f"{spec}: runner error {type(e).__name__}: {e}\n{traceback.format_exc()[-1500:]}")
            res_all["platforms"].setdefault(name, {"platform": plat, "cases": []})["runner_error"] = str(e)
        res_all["platforms"][name]["minutes"] = (time.perf_counter() - t0) / 60
        log(f"{spec}: done in {(time.perf_counter() - t0) / 60:.1f} min")
    res_all["minutes"] = (time.perf_counter() - t_all) / 60
    with open(os.path.join(a.out, "results.json"), "w") as f:
        json.dump(res_all, f, indent=1)
    with open(os.path.join(a.out, "summary.md"), "w") as f:
        f.write(summary(res_all, a))
    log(f"done in {res_all['minutes']:.1f} min: {a.out}/summary.md, and per platform {a.out}/<platform>/results.md")


if __name__ == "__main__":
    main()
