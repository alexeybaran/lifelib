"""One runner for the laptop benchmark (WSL2 Ubuntu, or any Linux machine): every platform's loop and GPU back end
(backends/<platform>/run.sh, the commands of BACKEND-TASK.md) and the recursive form of every platform that has one,
the incumbent included (the toolkit's harmonised code at ref 8b846804, driven with the toolkit's benchmark kit).
Every output is checked, the precision test is run, and one combined table per model is written.

    python3 backends/runner/run_platforms.py --stage full [--platforms julia,rust,...,incumbent]
        [--parts recursive,loop,gpu,precision] [--models myga,ulsg,va,dv01] [--out DIR] [--fresh] [--timeout 300]
        [--kit DIR] [--kit-out DIR]
    python3 backends/runner/run_platforms.py --predict --stage full          (predicted minutes, then stop)
    python3 backends/runner/run_platforms.py --stage quick --cpu-only        (the cloud gate only)

The laptop runs one stage, `full`, in three phases (owner, 10 December); it reuses everything already done in OUT:
  1  builds and shipped-book checks. The recursive builds of all six platforms at once (kit phases setup, build,
     prep, one kit process per platform; wall time only as information), then per platform, serially and timed:
     data-prep, loop-build f64 and f32, gpu-build f64 and f32; the shipped book of the recursive form (1 worker, the
     kit's check), the loop f64 (1 worker) and the GPU f64 and f32. A failure shows within minutes; the rest goes on.
  2  timed CPU runs, nothing else running:
       recursive  the kit's timing book (timing11200, timing9000, timing6647; DV01 twins1050) on 1 and 8 workers;
                  the asset step (1 worker). Each recursive process runs one first and three warm passes: fixed in
                  the toolkit's code, which takes named books only (no smaller book): not settable here.
       loop f64   timing book on 1 worker, 100,000 on 8 (DV01: twins1050 on 1 and 8);
       loop f32   100,000 on 8 (DV01: twins1050 on 8);
       JAX        its 8-worker cells step down 100,000 -> 25,000 -> timing book until the predicted pass is under 3 s.
  3  GPU runs: f32 and f64 at 100,000 and 1,000,000 (DV01: twins1050, then 35,000 in f32 and 10,500 in f64); then
     the precision test of the GPU form: f32 against the platform's own f64 GPU outputs and the reference
     interpreter's f64 (single-level: shipped book; DV01: shipped and twins1050).
  Not on the laptop: gpu-check-cpu, the recursive rebuild after the one-formula change, dv01_25bp.

Sizing. Every timed pass is predicted before it runs, from the per-policy rate of the same (platform, model, form,
precision, workers): measured in this run (at least 1,000 policies; GPU at least 50,000), else the seed
backends/runner/rates.json (make_rates.py: the toolkit's 8-machine recursive medians, the cloud loop dry run, the
laptop's first GPU run; laptop core = cloud core; 8 workers = 1 worker / 5.8). A run whose predicted pass is above
30 s is skipped and recorded as `skipped: predicted N s`. PILOT_REPS=3 where the predicted pass is under 3 s, else 1;
the warm-up stays. Timeouts (--timeout, 300 s, JAX the same) are a safety net only.

Budget. The predicted minutes per platform and phase are printed before the start, and elapsed against predicted
after each platform and phase. If the plan is predicted over 90 minutes, runs are cut in this order until it fits
(unless --no-cuts): the f32 CPU runs; the 8-worker recursive DV01. Written to OUT/plan-full.json.

Recursive form. Needs the kit (toolkit branch pilot/benchmark, benchmark/kit) and its run folder (--kit-out) whose
src/ holds the ref, as setup_wsl.sh prepares them (kit phases source, machine, setup). Timed cases use the kit's own
command line (`./run.sh MODEL INPUTS OUT BOOK THREADS` under the kit's measure.py; 1 worker pinned to core 3 as the
kit does, 8 workers unpinned) and the kit's own check (check_run); only the kit's main entry of each platform. The
incumbent's build must use no profile-guided optimisation: its build step fails if a build log, its build code or
CFLAGS name -fprofile-generate or -fprofile-use, or if .gcda profiles or gcov-instrumented modules exist; the result
is recorded ("incumbent PGO: none (verified ...)"). .NET's main entry's dynamic-PGO setting is recorded as found in
its run.sh. cpp and JAX have no recursive form: "not applicable".

The cloud gate (--stage quick --cpu-only): one phase, platform after platform: the recursive builds, shipped checks,
the timing book on 8 workers and the asset step; data-prep, loop-build f64 and f32, the shipped and timing books
(the loop precision test reads both), gpu-check-cpu (one pass), the precision tests.

Resume: every command's result is kept in OUT/<platform>/journal.jsonl (recursive: OUT/<platform>/recursive.jsonl,
and the kit's own steps.tsv). A rerun with the same OUT skips what is done and retries what failed. --fresh starts
over.

ENV set for every loop/GPU command: PILOT_REPS; PILOT_GPU_ROUTE (for "platform:route"); PILOT_MODELS,
PILOT_MODELS_DIR, PILOT_MODEL_DIR, PILOT_JAX_TOOLKIT; after data-prep PILOT_DATA, PILOT_JAX_DATA.

Machine record (OUT/machine.json): OS, kernel, CPU model and count, memory, GPU name, driver and CUDA version; each
tool chain's version line is in its build results. No host name, user name or e-mail.
"""
import argparse, datetime, glob, json, math, os, shutil, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
BACK = os.path.dirname(HERE)
ROOT = os.path.dirname(BACK)
REPO = os.path.normpath(os.path.join(ROOT, "..", "..", ".."))
sys.path[:0] = [ROOT, os.path.join(ROOT, "gpu")]
import numpy as np                                     # noqa: E402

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


def run_group(cmd, env, cwd, timeout):
    """Run a command in its own process group; on timeout the whole group is killed (no orphan keeps running)."""
    import signal
    try:
        pr = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env, cwd=cwd,
                              start_new_session=True)
    except OSError as e:
        return {"ok": False, "error": f"cannot run: {e}"}
    try:
        out, err = pr.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(pr.pid, signal.SIGKILL)
        except OSError:
            pass
        pr.communicate()
        return {"ok": False, "timeout": True, "error": f"timeout after {timeout} s", "wall_s": float(timeout)}
    return subprocess.CompletedProcess(cmd, pr.returncode, out, err)


def call(plat, route, args, timeout, env_extra):
    """Run backends/<plat>/run.sh ARGS; the JSON object is the last stdout line that parses as JSON."""
    env = dict(os.environ)
    env.update(env_extra)
    if route:
        env["PILOT_GPU_ROUTE"] = route
    t0 = time.perf_counter()
    p = run_group([os.path.join(BACK, plat, "run.sh")] + [str(x) for x in args], env, os.path.join(BACK, plat),
                  timeout)
    if isinstance(p, dict):
        return p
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




def reference_shipped_only(model, out):
    """The reference interpreter's f64 shipped book alone (for a candidate without the timing book: the precision
    test compares the timing totals only where both folders have them)."""
    o = os.path.join(out, "reference-f64", f"{model}-shipped-only")
    s = sched(model)
    if not os.path.isfile(out_path(s, "shipped", o)):
        subprocess.run([sys.executable, os.path.join(BACK, "reference", "interp.py"),
                        os.path.join(BACK, "schedule", f"{model}.json"), "--book", "shipped", "--out", o],
                       check=True, capture_output=True)
    return o


def main_variant(s):
    return "f32"                      # every published double set is empty: the GPU variants are f64 and f32


# ----------------------------------------------------------------------------------------------- sizing
LOOP_PLATFORMS = ("julia", "rust", "dotnet", "codon", "mojo", "cpp", "jax")
REC_PLATFORMS = ("julia", "rust", "dotnet", "codon", "mojo", "incumbent")
ALL_PLATFORMS = "julia,rust,dotnet,codon,mojo,cpp,jax,incumbent"
KIT_REF = "8b8468042b7172aeb721f832ef6beef56ab814ac"
KIT_MODEL = {"myga": "myga", "ulsg": "unseen", "va": "va", "dv01": "dv01"}
KIT_BOOK = {"myga": "timing11200", "ulsg": "timing9000", "va": "timing6647", "dv01": "twins1050"}
KIT_BOOK_N = {"timing11200": 11200, "timing9000": 9000, "timing6647": 6647, "twins1050": 1050}
KIT_INPUTS = {"asset": "inputs", "dv01": "inputs", "myga": "myga-inputs", "unseen": "unseen-inputs", "va": "va-inputs"}
SKIP_S, REPS3_S, BUDGET_MIN = 30.0, 3.0, {"quick": 20.0, "full": 90.0}
MIN_N = {"loop": 1000, "recursive": 1000, "gpu": 50000}
CUTS = (("f32cpu", "the f32 CPU runs"), ("recdv01_8w", "the 8-worker recursive DV01"))


class Rates:
    """Per-policy seconds of one pass: measured in this run (replaces the seed), else the seed (rates.json)."""

    def __init__(self, path):
        self.R = json.load(open(path))
        self.k8 = float(self.R.get("speedup8", 5.8))
        self.meas = {}

    def sp(self, w):
        return 1.0 if int(w) <= 1 else self.k8 * int(w) / 8.0

    def measure(self, plat, model, form, prec, w, n, pass_s):
        if not n or n < MIN_N[form] or not pass_s or pass_s <= 0:
            return
        key = (plat, model, form, prec, int(w))
        if key not in self.meas or n >= self.meas[key][1]:
            self.meas[key] = (pass_s / n, n)

    def per_policy(self, plat, model, form, prec, w):
        w = int(w)
        m = self.meas.get((plat, model, form, prec, w))
        if m:
            return m[0], "measured"
        for (p, mo, f, pr, ww), (r, _) in self.meas.items():
            if (p, mo, f, pr) == (plat, model, form, prec):
                return r * self.sp(ww) / self.sp(w), f"measured on {ww} workers"
        R = self.R
        if form == "gpu":
            g = R["gpu"].get(model, {}).get(prec)
            return (g["s_per_policy"], "seed") if g else (None, "no seed")
        if form == "recursive":
            g = R["recursive"].get(plat, {}).get(model)
            return (g["s_per_policy_1w"] / self.sp(w), "seed") if g else (None, "no seed")
        g = R["loop"].get(plat, {}).get(model, {})
        g = g.get(prec) or g.get("f64")
        return (g["s_per_policy_1w"] / self.sp(w), "seed") if g else (None, "no seed")

    def pass_s(self, t):
        r, src = self.per_policy(t["plat"], t["model"], t["form"], t.get("prec", "f64"), t.get("workers", 1))
        return (None if r is None else r * t["n"]), src

    def command_s(self, t):
        """Predicted wall seconds of a task (pass x passes + start-up, or the build/prep time)."""
        R, p, m, k = self.R, t["plat"], t.get("model"), t["kind"]
        lb = R["loop_build"].get(p, {}).get(m, {})
        if k == "data-prep":
            return lb.get("data_prep_s", 5.0)
        if k in ("loop-build", "gpu-build"):           # gpu-build assumed as long as loop-build
            return lb.get(f"loop_build_{t['prec']}_s") or lb.get("loop_build_f64_s", 10.0)
        if k == "gpu-check-cpu":
            return R.get("check_cpu", {}).get(p, {}).get(m, {}).get(t["prec"], 30.0)
        if k == "precision":
            return 3.0
        if k == "kit-build":
            b = R["recursive_build"].get(p, {})
            return sum(b.get(x, {}).get("clean_build_s", 60.0) + b.get(x, {}).get("prep_s", 0.0)
                       for x in ("myga", "ulsg", "va"))
        if k == "kit-rebuild":
            b = R["recursive_build"].get(p, {})
            return sum(b.get(x, {}).get("edit_to_verified_s", 60.0) for x in ("myga", "ulsg", "va"))
        if k == "asset":
            return R["recursive"].get(p, {}).get("asset", {}).get("process_s", 1.0) + 1.0
        ps, _ = self.pass_s(t)
        if ps is None:
            return 30.0
        if k == "rec-run":
            g = R["recursive"].get(p, {}).get(m, {})
            return g.get("startup_s", 1.0) + ps * (g.get("first_over_warm", 1.0) + 3)
        reps = 3 if ps < REPS3_S else 1
        if k == "gpu-run":
            g = R["gpu"].get(m, {}).get(t["prec"], {})
            return 2.0 + g.get("compile_s", 2.0) + ps * (1 + reps)
        g = R["loop"].get(p, {}).get(m, {}).get(t["prec"]) or {}
        return g.get("startup_s", 0.5) + ps * (1 + reps)


def load_measured(rates, out):
    """Rates measured by an earlier (resumed) run in OUT: loop and GPU journals, recursive journals."""
    for j in glob.glob(os.path.join(out, "*", "journal.jsonl")) + glob.glob(os.path.join(out, "*", "recursive.jsonl")):
        plat = os.path.basename(os.path.dirname(j)).split("-")[0]
        for ln in open(j):
            try:
                r = json.loads(ln)
            except ValueError:
                continue
            if not r.get("ok") or not r.get("n"):
                continue
            if r.get("part") in ("loop", "gpu"):
                rates.measure(plat, r["model"], r["part"], r["precision"], r.get("workers", 1), r["n"], r.get("best_s"))
            elif r.get("part") == "recursive" and r.get("warm_run_s"):
                rates.measure(plat, r["model"], "recursive", "f64", r["workers"], r["n"], r["warm_run_s"])


# ----------------------------------------------------------------------------------------------- the plan
def plan(a, rates):
    """Tasks per platform. A task: plat, spec, phase, part, kind, model, book, n, workers, prec, form, cut, ladder."""
    return plan_full(a) if a.stage == "full" else plan_quick(a)


def plan_quick(a):
    """The cloud gate (--stage quick --cpu-only): builds and checks, the small books the precision test reads, one
    phase, platform after platform."""
    models = a.models.split(",")
    P = {}
    for spec in a.platforms.split(","):
        plat = spec.split(":")[0]
        T = []
        add = lambda **kw: T.append(dict(plat=plat, spec=spec, phase=1, **kw))
        if "recursive" in a.parts and plat in REC_PLATFORMS:
            add(part="recursive", kind="kit-build", model=None)
            for m in models:
                if m in KIT_MODEL:
                    kb = KIT_BOOK[m]
                    add(part="recursive", kind="rec-run", model=m, book="shipped", n=0, workers=1, form="recursive")
                    add(part="recursive", kind="rec-run", model=m, book=kb, n=KIT_BOOK_N[kb], workers=8,
                        form="recursive")
            add(part="recursive", kind="asset", model="asset", workers=1)
        if plat in LOOP_PLATFORMS and ({"loop", "gpu", "check-cpu"} & set(a.parts)):
            for m in models:
                s = sched(m)
                tb = "twins1050" if "levels" in s else "timing"
                add(part="loop", kind="data-prep", model=m)
                if "loop" in a.parts:
                    for prec in a.precs:
                        add(part="loop", kind="loop-build", model=m, prec=prec)
                        for b, w in (("shipped", 1), (tb, 8)):          # the precision test reads both
                            add(part="loop", kind="loop-run", model=m, book=b, n=book_n(s, b), workers=w, prec=prec,
                                form="loop")
                for prec in a.precs:
                    if "check-cpu" in a.parts:
                        add(part="check-cpu", kind="gpu-check-cpu", model=m, prec=prec)
                    if "gpu" in a.parts and not a.cpu_only:
                        add(part="gpu", kind="gpu-build", model=m, prec=prec)
                        for b in ("shipped", tb):
                            add(part="gpu", kind="gpu-run", model=m, book=b, n=book_n(s, b), workers=1, prec=prec,
                                form="gpu")
                if "precision" in a.parts:
                    add(part="precision", kind="precision", model=m)
        P[spec] = T
    return P


JAX_LADDER = ("100000", "25000", "timing")      # JAX on the CPU: down until the predicted pass is under 3 s


def plan_full(a):
    """The laptop run, in three phases (owner, 10 December):
    1  builds and shipped-book checks: the recursive builds of all six platforms at once (wall time only as
       information), then per platform, serially and timed: data-prep, loop-build f64 and f32, gpu-build f64 and f32;
       the shipped book of the recursive (1 worker), loop f64 (1 worker) and GPU f64 and f32 forms;
    2  timed CPU runs, nothing else running: recursive timing book (DV01 twins1050) on 1 and 8 workers and the asset
       step; loop f64 timing book on 1 worker and 100,000 on 8 (DV01 twins1050 on 1 and 8); loop f32 100,000 on 8
       (DV01 twins1050 on 8); JAX's 8-worker cells step down 100,000 -> 25,000 -> timing until under 3 s a pass;
    3  GPU runs: f32 and f64 at 100,000 and 1,000,000 (DV01: twins1050, then 35,000 in f32 and 10,500 in f64); the
       precision test of the GPU form (f32 against the platform's own f64 GPU outputs and the reference's f64)."""
    models = a.models.split(",")
    P = {}
    gpu = "gpu" in a.parts and not a.cpu_only
    for spec in a.platforms.split(","):
        plat = spec.split(":")[0]
        T = []

        def add(phase, **kw):
            T.append(dict(plat=plat, spec=spec, phase=phase, **kw))
        rec = "recursive" in a.parts and plat in REC_PLATFORMS
        loop = plat in LOOP_PLATFORMS and ({"loop", "gpu", "check-cpu"} & set(a.parts))
        if rec:
            add(1, part="recursive", kind="kit-build", model=None)
            for m in models:
                if m in KIT_MODEL:
                    add(1, part="recursive", kind="rec-run", model=m, book="shipped", n=0, workers=1,
                        form="recursive")
        if loop:
            for m in models:
                s = sched(m)
                add(1, part="loop", kind="data-prep", model=m)
                if "loop" in a.parts:
                    for prec in a.precs:
                        add(1, part="loop", kind="loop-build", model=m, prec=prec)
                    add(1, part="loop", kind="loop-run", model=m, book="shipped", n=book_n(s, "shipped"), workers=1,
                        prec="f64", form="loop")
                for prec in a.precs:
                    if "check-cpu" in a.parts:
                        add(1, part="check-cpu", kind="gpu-check-cpu", model=m, prec=prec)
                    if gpu:
                        add(1, part="gpu", kind="gpu-build", model=m, prec=prec)
                        add(1, part="gpu", kind="gpu-run", model=m, book="shipped", n=book_n(s, "shipped"), workers=1,
                            prec=prec, form="gpu")
        if rec:
            for m in models:
                if m in KIT_MODEL:
                    kb = KIT_BOOK[m]
                    for w in (1, 8):
                        add(2, part="recursive", kind="rec-run", model=m, book=kb, n=KIT_BOOK_N[kb], workers=w,
                            form="recursive", cut="recdv01_8w" if (m == "dv01" and w == 8) else None)
            add(2, part="recursive", kind="asset", model="asset", workers=1)
        if loop and "loop" in a.parts:
            for m in models:
                s = sched(m)
                nested = "levels" in s
                cells = ([("f64", "twins1050", 1), ("f64", "twins1050", 8), ("f32", "twins1050", 8)] if nested else
                         [("f64", "timing", 1), ("f64", "100000", 8), ("f32", "100000", 8)])
                for prec, b, w in cells:
                    if prec not in a.precs:
                        continue
                    lad = list(JAX_LADDER) if (plat == "jax" and b == "100000") else None
                    add(2, part="loop", kind="loop-run", model=m, book=b, n=book_n(s, b), workers=w, prec=prec,
                        form="loop", ladder=lad, cut="f32cpu" if prec == "f32" else None)
        if loop and gpu:
            for m in models:
                s = sched(m)
                nested = "levels" in s
                for prec in a.precs:
                    books = (["twins1050", "35000" if prec == "f32" else "10500"] if nested else
                             ["100000", "1000000"])
                    for b in books:
                        add(3, part="gpu", kind="gpu-run", model=m, book=b, n=book_n(s, b), workers=1, prec=prec,
                            form="gpu")
                if "precision" in a.parts:
                    add(3, part="precision", kind="precision", model=m)
        P[spec] = T
    return P


PHASES = {"full": {1: "builds and shipped-book checks", 2: "timed CPU runs (nothing else running)", 3: "GPU runs"},
          "quick": {1: "the cloud gate: builds, checks, the precision test's books"}}
CONCURRENT_BUILDS = 3.0     # assumed: the six recursive builds at once finish in max(longest, sum / 3)


def concurrent_builds(P):
    """The recursive builds run all at once: their predicted wall time is max(longest, sum / 3) (an assumption),
    shared out over the platforms in proportion to each one's own build time."""
    kb = [t for T in P.values() for t in T if t["kind"] == "kit-build"]
    tot = sum(t["pred_s"] for t in kb)
    if tot > 0:
        wall = max(max(t["pred_s"] for t in kb), tot / CONCURRENT_BUILDS)
        for t in kb:
            t["own_s"] = t["pred_s"]
            t["pred_s"] = t["pred_s"] * wall / tot
    return P


def resolve_ladder(t, rates):
    """A ladder task takes the first book whose predicted pass is under 3 s (else the last one)."""
    if not t.get("ladder"):
        return
    s = sched(t["model"])
    for b in t["ladder"]:
        t["book"], t["n"] = b, book_n(s, b)
        ps, _ = rates.pass_s(t)
        if ps is not None and ps < REPS3_S:
            return


def predict_plan(P, rates):
    """Predicted seconds per task (0 for a run predicted to be skipped)."""
    for T in P.values():
        for t in T:
            resolve_ladder(t, rates)
            t["pred_s"], t["pred_pass_s"], t["skip"] = 0.0, None, None
            if t["kind"] in ("loop-run", "gpu-run", "rec-run") and t.get("n"):
                ps, src = rates.pass_s(t)
                t["pred_pass_s"], t["pred_src"] = ps, src
                if ps is not None and ps > SKIP_S:
                    t["skip"] = f"predicted {ps:.0f} s"
                    continue
            t["pred_s"] = rates.command_s(t)
    return P


def total_min(P, cut=()):
    """Predicted minutes of the tasks still to run (a task done in an earlier run into the same OUT counts 0)."""
    return sum(t["pred_s"] for T in P.values() for t in T if t.get("cut") not in cut and not t.get("done")) / 60.0


def task_key(a, t):
    """(journal file, key) of a task, exactly as the runner writes it."""
    name = t["spec"].replace(":", "-")
    out = os.path.join(a.out, name)
    m, k = t.get("model"), t["kind"]
    if t["part"] == "recursive":
        if k in ("kit-build", "kit-rebuild"):
            return "recursive.jsonl", json.dumps([k])
        return "recursive.jsonl", json.dumps(["rec", "asset" if k == "asset" else KIT_MODEL[m], t.get("book") or "-",
                                              t.get("workers", 1)])
    if k == "data-prep":
        return "journal.jsonl", json.dumps(["data-prep", "data-prep", m, os.path.join(out, "data", m)])
    if k in ("loop-build", "gpu-build"):
        return "journal.jsonl", json.dumps(["build", k, m, t["prec"]])
    if k == "gpu-check-cpu":
        return "journal.jsonl", json.dumps(["check-cpu", "gpu-check-cpu", m, t["prec"]])
    if k in ("loop-run", "gpu-run"):
        return "journal.jsonl", json.dumps(["run"] + [str(x) for x in run_args(a, t)])
    return None, None


def run_args(a, t):
    m, prec, form = t["model"], t["prec"], t["part"]
    book = t["book"]
    tmpb = os.path.join(a.out, t["spec"].replace(":", "-"), "tmp", m)
    o = os.path.join(tmpb, f"{form}-{prec}", book) if m.startswith("dv01") else os.path.join(tmpb, f"{form}-{prec}")
    return (["loop-run", m, book, t["workers"], prec, o] if form == "loop" else ["gpu-run", m, book, prec, o])


def mark_done(P, a, quick_sigs=None):
    """Mark the tasks an earlier run into OUT completed (or, for the prediction, the tasks of a quick run)."""
    cache = {}
    for T in P.values():
        for t in T:
            jf, key = task_key(a, t)
            if quick_sigs is not None:
                t["done"] = t["kind"] != "precision" and key in quick_sigs
                continue
            if not jf:
                continue
            path = os.path.join(a.out, t["spec"].replace(":", "-"), jf)
            if path not in cache:
                cache[path] = set()
                if os.path.isfile(path):
                    for ln in open(path):
                        try:
                            r = json.loads(ln)
                        except ValueError:
                            continue
                        if r.get("ok") or r.get("timeout"):
                            cache[path].add(r["_key"])
            t["done"] = key in cache[path]


def apply_cuts(P, a):
    """Cut in the fixed order until the full plan fits the budget. Returns the cuts made."""
    made = []
    if a.stage != "full" or a.no_cuts:
        return made
    for tag, what in CUTS:
        if total_min(P, [c for c, _ in made]) <= BUDGET_MIN["full"]:
            break
        if any(t.get("cut") == tag and t["pred_s"] and not t.get("done") for T in P.values() for t in T):
            made.append((tag, what))
    for T in P.values():
        T[:] = [t for t in T if t.get("cut") not in [c for c, _ in made]]
    return made


def predicted_columns(stage):
    if stage == "full":
        return [("1 recursive builds (all at once)*", lambda t: t["phase"] == 1 and t["kind"] == "kit-build"),
                ("1 data-prep, loop builds", lambda t: t["phase"] == 1 and t["kind"] in ("data-prep", "loop-build")),
                ("1 GPU builds*", lambda t: t["phase"] == 1 and t["kind"] == "gpu-build"),
                ("1 shipped checks (GPU*)", lambda t: t["phase"] == 1 and t["kind"] in ("rec-run", "loop-run",
                                                                                         "gpu-run", "gpu-check-cpu")),
                ("2 CPU runs", lambda t: t["phase"] == 2),
                ("3 GPU runs*, precision", lambda t: t["phase"] == 3)]
    return [(p, (lambda q: lambda t: t["part"] == q)(p)) for p in ("recursive", "loop", "gpu", "check-cpu", "precision")]


def predicted_table(P, stage, cuts=(), title=None):
    cols = [(nm, f) for nm, f in predicted_columns(stage) if any(f(t) for T in P.values() for t in T)]
    L = ["| platform | " + " | ".join(nm for nm, _ in cols) + " | total |", "|---|" + "---|" * (len(cols) + 1)]
    tot = [0.0] * len(cols)
    for spec, T in P.items():
        row = []
        for k, (nm, f) in enumerate(cols):
            ts = [t for t in T if f(t)]
            x = sum(t["pred_s"] for t in ts if not t.get("done")) / 60.0
            tot[k] += x
            row.append(f"{x:.1f}" if ts else "n/a")
        L.append(f"| {spec} | " + " | ".join(row) + f" | {sum(t['pred_s'] for t in T if not t.get('done')) / 60:.1f} |")
    L.append("| **all** | " + " | ".join(f"**{x:.1f}**" for x in tot) + f" | **{sum(tot):.1f}** |")
    skipped = [t for T in P.values() for t in T if t.get("skip") and not t.get("done")]
    txt = f"{title or 'Predicted minutes, stage ' + stage}:\n\n" + "\n".join(L) + "\n"
    if stage == "full":
        txt += ("\n* assumed, nothing measured yet: the six recursive builds at once take max(longest, sum / 3); "
                "gpu-build as long as loop-build; each gpu-run 2 s plus the reference route's compile time plus its "
                "passes at the reference routes' rates (laptop, Windows); the precision test 3 s.\n")
    if skipped:
        txt += "\nSkipped by prediction (pass above 30 s): " + "; ".join(
            f"{t['spec']} {t['part']} {t['model']} {t.get('book')} x{t.get('workers')} {t.get('prec', '')} "
            f"({t['skip']})" for t in skipped) + "\n"
    lad = [t for T in P.values() for t in T if t.get("ladder")]
    if lad:
        txt += "\nJAX ladder (predicted): " + "; ".join(f"{t['model']} {t['prec']} -> {t['book']}" for t in lad) + "\n"
    if cuts:
        txt += "\nCut to fit the 90-minute budget: " + "; ".join(w for _, w in cuts) + "\n"
    return txt


# ----------------------------------------------------------------------------------------------- machine record
def machine_record(out):
    def sh(c):
        try:
            return subprocess.run(c, shell=True, capture_output=True, text=True, timeout=30).stdout.strip()
        except Exception:
            return None
    smi = "/usr/lib/wsl/lib/nvidia-smi" if os.path.exists("/usr/lib/wsl/lib/nvidia-smi") else "nvidia-smi"
    m = {"os": sh("grep PRETTY_NAME /etc/os-release | cut -d= -f2").strip('"') if os.path.exists("/etc/os-release")
         else None,
         "kernel": os.uname().release, "wsl": "microsoft" in os.uname().release.lower(),
         "cpu_model": sh("grep -m1 'model name' /proc/cpuinfo | cut -d: -f2"), "logical_cpus": os.cpu_count(),
         "threads_per_core": sh("lscpu | grep 'Thread(s) per core' | awk '{print $NF}'"),
         "memory_gb": round(int(sh("grep MemTotal /proc/meminfo | awk '{print $2}'") or 0) / 2**20, 1),
         "gpu": sh(f"{smi} --query-gpu=name,driver_version,memory.total --format=csv,noheader") or None,
         "cuda_driver": sh(f"{smi} | grep -o 'CUDA Version: [0-9.]*'") or None,
         "python3": sys.version.split()[0], "gcc": sh("gcc --version | head -1"),
         "taskset": bool(shutil.which("taskset"))}
    return m


# ----------------------------------------------------------------------------------------------- recursive (kit)
class Kit:
    def __init__(self, a):
        self.kit, self.out = a.kit, a.kit_out
        self.src = os.path.join(self.out, "src")

    def ready(self):
        if not os.path.isfile(os.path.join(self.kit, "run_all.sh")):
            return f"kit not found at {self.kit} (setup_wsl.sh clones it; or --kit DIR)"
        if not os.path.isdir(os.path.join(self.src, "pilot")):
            return f"kit source not found at {self.src} (setup_wsl.sh runs the kit's source phase; or --kit-out DIR)"
        return None

    def pgo(self, plat):
        """Profile guidance of a platform's recursive build. Incumbent (owner): no PGO; the build fails if a compile
        command in its build logs has -fprofile-generate or -fprofile-use. .NET: the main entry's JIT setting."""
        if plat == "incumbent":
            pd = os.path.join(self.src, "pilot", plat)
            logs = glob.glob(os.path.join(self.out, "builds", plat, "*", "*.log")) + \
                glob.glob(os.path.join(self.out, "setup", plat, "*.log")) + \
                glob.glob(os.path.join(pd, "_work", "build", "*.out")) + \
                glob.glob(os.path.join(pd, "_work", "build", "*.log"))
            hits, compiles, cfiles = [], 0, []
            for f in logs:
                for ln in open(f, errors="replace"):
                    if "-fprofile-generate" in ln or "-fprofile-use" in ln:
                        hits.append(os.path.basename(f) + ": " + ln.strip()[:200])
                    if (" -c " in ln or "gcc " in ln) and ("-O" in ln or "-march" in ln):
                        compiles += 1
                        cfiles.append(os.path.basename(f))
            code = [f for f in glob.glob(os.path.join(pd, "src", "*.py")) + [os.path.join(pd, "run.sh")]
                    if os.path.basename(f) != "pgo.py" and any("-fprofile" in ln and not ln.lstrip().startswith("#")
                                                               for ln in open(f, errors="replace"))]
            envf = [k for k in ("CFLAGS", "LDFLAGS", "PILOT_MODEL_CFLAGS") if "-fprofile" in os.environ.get(k, "")]
            gcda, gcov = 0, 0
            for d, _, files in os.walk(pd):
                for f in files:
                    if f.endswith(".gcda"):
                        gcda += 1
                    elif f.endswith(".so") and "_work" in d:
                        try:
                            gcov += b"__gcov_" in open(os.path.join(d, f), "rb").read()
                        except OSError:
                            pass
            bad = hits or code or envf or gcda or gcov
            txt = ("incumbent PGO: none (verified from compile log: " + (
                f"{compiles} compile command lines ({', '.join(sorted(set(cfiles)))}), none with -fprofile-generate "
                f"or -fprofile-use" if compiles else "no compile command line has -fprofile-generate or -fprofile-use")
                + "; the model builds print no compile commands, so also: no -fprofile in the build code (src/pgo.py "
                f"not run) or in CFLAGS, {gcda} .gcda profile files, {gcov} built modules with gcov instrumentation)")
            if bad:
                txt = (f"incumbent PGO: FOUND ({(hits or code or envf or [''])[0]}; {gcda} .gcda files, {gcov} "
                       f"instrumented modules): the incumbent's build step is failed")
            return {"fail": bool(bad), "text": txt, "compile_lines": compiles, "hits": hits[:5], "code": code,
                    "env": envf, "gcda_files": gcda, "gcov_modules": gcov}
        if plat == "dotnet":
            src = open(os.path.join(self.src, "pilot", plat, "run.sh"), errors="replace").read()
            import re
            mm = re.search(r'VARIANT="\$\{PILOT_VARIANT:-([\w-]+)\}"', src)
            v = mm.group(1) if mm else "?"
            return {"text": f".NET recursive: the kit's main entry, PILOT_VARIANT={v} (run.sh default): "
                            f"{'the JIT dynamic PGO on' if v == 'tuned-pgo' else 'the JIT dynamic PGO off'}; "
                            f"no build-time PGO"}
        return {"text": "recursive: the kit's main entry"}

    def phases(self, plat, phases, timeout, concurrent=False):
        env = dict(os.environ, ONLY=plat, PHASES=phases, ROUNDS="1")
        if concurrent:
            env["WAIT_MAX"] = "0"
        t0 = time.perf_counter()
        try:
            p = subprocess.run(["bash", os.path.join(self.kit, "run_all.sh"), KIT_REF, self.out], env=env,
                               capture_output=True, text=True, timeout=timeout)
            rc, err = p.returncode, (p.stdout + p.stderr)[-1500:]
        except subprocess.TimeoutExpired:
            rc, err = None, f"timeout after {timeout} s"
        return rc, time.perf_counter() - t0, err

    def steps(self, plat):
        """The kit's steps.tsv rows of a platform: {step: (exit, seconds, log)} (the last row of each step)."""
        d = {}
        f = os.path.join(self.out, "steps.tsv")
        if os.path.isfile(f):
            for ln in open(f).read().splitlines()[1:]:
                x = ln.split("\t")
                if len(x) >= 6 and x[1] == plat:
                    d[(x[2], x[5])] = (int(x[3]), float(x[4]), x[5])
        return d

    def builds(self, plat, model):
        """Clean build, native prep, rebuild after the one-formula change and its verified run, from the kit."""
        km = KIT_MODEL[model]
        r = {}
        st = self.steps(plat)
        for (step, logp), (rc, sec, _) in st.items():
            if step == f"build_{km}":
                r["clean_build_s"], r["clean_build_ok"] = sec, rc == 0
            elif step == f"prep_{km}":
                r["prep_s"], r["prep_ok"] = sec, rc == 0
            elif step in ("incremental", "verify") and f"/{km}/" in logp:
                r[f"{'rebuild_after_touch' if step == 'incremental' else 'verify'}_s"] = sec
                r[f"{step}_ok"] = rc == 0
        d = os.path.join(self.out, "builds", plat, km)
        for nm, key in (("clean", "clean_build_peak_mb"), ("incremental", "rebuild_peak_mb")):
            j = os.path.join(d, f"{nm}.measure.json")
            if os.path.isfile(j):
                r[key] = json.load(open(j)).get("maxrss_largest_child_mb")
        v = os.path.join(d, "verify_check.txt")
        if os.path.isfile(v):
            r["rebuild_verified"] = "check_rc=0" in open(v).read()
        return r

    def run(self, plat, kmodel, book, w, d, timeout):
        """One timed case as the kit's run_case does it; returns the kit's timing file, the check and peak memory."""
        shutil.rmtree(d, ignore_errors=True)
        os.makedirs(d)
        pd = os.path.join(self.src, "pilot", plat)
        inp = os.path.join(self.src, "pilot-package", KIT_INPUTS[kmodel])
        o = os.path.join(d, "out")
        args = f"{inp} {o}" if kmodel == "asset" else f"{inp} {o} {book} {w}"
        pin = "taskset -c 3 " if (w == 1 and shutil.which("taskset")) else ""
        cmd = f"{pin}./run.sh {kmodel} {args}"
        mj = os.path.join(d, "run.measure.json")
        t0 = time.perf_counter()
        p = run_group([sys.executable, os.path.join(self.kit, "lib", "measure.py"), "--interval", "0.02", "--json",
                       mj, "--log", os.path.join(d, "run.log"), "--cwd", pd, "--", "bash", "-c", cmd], None, None,
                      timeout)
        if isinstance(p, dict):
            return p
        rc = p.returncode
        r = {"command": cmd.replace(self.src, "SRC"), "wall_s": time.perf_counter() - t0, "exit": rc}
        if os.path.isfile(mj):
            m = json.load(open(mj))
            r["peak_rss_mb_measured"] = m.get("maxrss_largest_child_mb")
            r["exit"] = m.get("returncode", rc)
        tj = sorted(glob.glob(os.path.join(o, "timing_*.json")))
        if tj:
            t = json.load(open(tj[0]))
            r.update({k: t.get(k) for k in ("load_inputs_s", "first_run_s", "warm_run_s", "process_s",
                                            "peak_rss_mb", "variant", "workers_kind")})
        ck = subprocess.run(["bash", "-c", 'source "$1"; shift; check_run "$@"', "_",
                             os.path.join(self.kit, "lib", "platforms.sh"), kmodel, book if book else "-", o],
                            capture_output=True, text=True, env=dict(os.environ, SRC=self.src))
        r["check"] = {"pass": ck.returncode == 0, "lines": (ck.stdout + ck.stderr).strip().splitlines()[-6:]}
        r["ok"] = r["exit"] == 0
        if not r["ok"]:
            r["error"] = f"exit {r['exit']}: " + open(os.path.join(d, "run.log"), errors="replace").read()[-800:]
        for f in glob.glob(os.path.join(o, "*.bin")):
            os.remove(f)
        return r


# ----------------------------------------------------------------------------------------------- running
class Runner:
    def __init__(self, a, rates):
        self.a, self.rates = a, rates
        self.kit = Kit(a)
        self.shim = toolkit_shim(a.out, a.models_dir)
        self.results, self.ctx = {}, {}

    def context(self, spec):
        """Per-platform state kept across the phases: results, journals, environments."""
        name = spec.replace(":", "-")
        if name not in self.ctx:
            plat, _, route = spec.partition(":")
            out = os.path.join(self.a.out, name)
            os.makedirs(out, exist_ok=True)
            self.results[name] = {"platform": plat, "route": route or None, "data_prep": [], "builds": [],
                                  "cases": [], "checks_cpu": [], "precision": [], "recursive": [],
                                  "recursive_builds": [], "skipped": [], "part_minutes": {}, "phase_minutes": {}}
            self.ctx[name] = {"J": Journal(os.path.join(out, "journal.jsonl"), self.a.fresh),
                              "JR": Journal(os.path.join(out, "recursive.jsonl"), self.a.fresh), "envs": {}}
        return self.results[name], self.ctx[name]

    def kit_builds(self, specs):
        """The recursive builds of every platform at once (owner: wall time only as information): one kit process
        per platform (kit phases setup, build, prep; its models one after another), WAIT_MAX=0."""
        import concurrent.futures as cf
        todo = []
        for spec in specs:
            _, c = self.context(spec)
            if c["JR"].get(json.dumps(["kit-build"])) is None:
                todo.append(spec)
        if not todo or self.kit.ready():
            return
        log(f"recursive builds, all at once: {', '.join(todo)}")
        t0 = time.perf_counter()
        with cf.ThreadPoolExecutor(len(todo)) as ex:
            futs = {ex.submit(self.kit.phases, sp.split(":")[0], "setup build prep", 3600, True): sp for sp in todo}
            for f in cf.as_completed(futs):
                sp = futs[f]
                rc, sec, err = f.result()
                r = {"kind": "kit-build", "ok": rc == 0, "wall_s": sec, "concurrent": True,
                     "error": None if rc == 0 else err}
                self.context(sp)[1]["JR"].put(json.dumps(["kit-build"]), r)
                log(f"{sp} recursive builds: {'ok' if rc == 0 else 'ERROR'} after {sec:.0f} s (concurrent)")
        log(f"recursive builds, all at once: {(time.perf_counter() - t0) / 60:.1f} min wall")

    def platform(self, spec, T):
        a = self.a
        plat, _, route = spec.partition(":")
        name = spec.replace(":", "-")
        out = os.path.join(a.out, name)
        res, c = self.context(spec)
        J, JR, envs = c["J"], c["JR"], c["envs"]
        part_t0, cur_part = time.perf_counter(), None
        t_plat = part_t0

        def part_done(p):                # elapsed per part, summed over the models (parts alternate per model)
            if p is None:
                return
            x = res["part_minutes"].setdefault(p, {"elapsed": 0.0,
                                                   "predicted": sum(t["pred_s"] for t in T if t["part"] == p) / 60})
            x["elapsed"] += (time.perf_counter() - part_t0) / 60

        def env_of(m):
            if m not in envs:
                envs[m] = {"PILOT_MODELS": a.models_dir, "PILOT_MODELS_DIR": a.models_dir,
                           "PILOT_MODEL_DIR": os.path.join(a.models_dir, PRODUCTS[m]), "PILOT_JAX_TOOLKIT": self.shim}
            return envs[m]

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

        kit_err = self.kit.ready() if any(t["part"] == "recursive" for t in T) else None
        for t in T:
            if t["part"] != cur_part:
                part_done(cur_part)
                cur_part, part_t0 = t["part"], time.perf_counter()
            m, k = t.get("model"), t["kind"]
            # ------------------------------------------------ recursive
            if t["part"] == "recursive":
                if kit_err:
                    if k == "kit-build":
                        log(f"{name} recursive: not run: {kit_err}")
                        res["recursive_error"] = kit_err
                    continue
                if k in ("kit-build", "kit-rebuild"):
                    ph = "setup build prep" if k == "kit-build" else "rebuild"   # setup: skipped if done
                    key = json.dumps([k])
                    r = JR.get(key)
                    if r is None:
                        rc, sec, err = self.kit.phases(plat, ph, timeout=int(max(1800, 4 * t["pred_s"])))
                        r = {"kind": k, "ok": rc == 0, "wall_s": sec, "error": None if rc == 0 else err}
                        JR.put(key, r)
                    if k == "kit-build":
                        res["pgo"] = self.kit.pgo(plat)
                        log(f"{name} {res['pgo']['text']}")
                        if res["pgo"].get("fail"):
                            r = dict(r, ok=False, error=res["pgo"]["text"])
                            res["recursive_error"] = res["pgo"]["text"]
                    for mm in ("myga", "ulsg", "va"):
                        b = self.kit.builds(plat, mm)
                        b.update({"model": mm})
                        res["recursive_builds"] = [x for x in res["recursive_builds"] if x["model"] != mm] + [b]
                    log(f"{name} recursive {k} ({ph}): {'ok' if r.get('ok') else 'ERROR ' + str(r.get('error'))[-300:]}"
                        f", {r.get('wall_s', 0):.0f} s; " + "; ".join(
                            f"{b['model']} clean {fmt(b.get('clean_build_s'), '{:.1f}')} s"
                            + (f", rebuild {fmt(b.get('rebuild_after_touch_s'), '{:.1f}')} s"
                               f" ({'verified' if b.get('rebuild_verified') else 'not verified'})"
                               if 'rebuild_after_touch_s' in b else "") for b in res["recursive_builds"]))
                    continue
                kmodel = "asset" if k == "asset" else KIT_MODEL[m]
                book, w = t.get("book"), t.get("workers", 1)
                key = json.dumps(["rec", kmodel, book or "-", w])
                r = JR.get(key)
                if r is None:
                    ps, _ = self.rates.pass_s(t) if t.get("n") else (None, None)
                    if ps is not None and ps > SKIP_S:
                        res["skipped"].append({**{x: t.get(x) for x in ("part", "model", "book", "workers")},
                                               "skipped": f"predicted {ps:.0f} s"})
                        log(f"{name} recursive {m} {book} x{w}: skipped: predicted {ps:.0f} s")
                        continue
                    lab = f"{kmodel}" + (f"_{book}_{w}" if book else "")
                    r = self.kit.run(plat, kmodel, book, w, os.path.join(a.kit_out, "laptop", plat, lab), a.timeout)
                    r.update({"part": "recursive", "model": m, "book": book, "workers": w, "n": t.get("n") or 0,
                              "predicted_pass_s": ps})
                    JR.put(key, r)
                else:
                    r = dict(r); r["resumed"] = True
                if r.get("ok") and r.get("warm_run_s") and r.get("n"):
                    self.rates.measure(plat, m, "recursive", "f64", w, r["n"], r["warm_run_s"])
                res["recursive"].append(r)
                log(f"{name} recursive {kmodel}{' ' + book if book else ''} x{w}: " + (
                    f"first {fmt(r.get('first_run_s'))} s, warm {fmt(r.get('warm_run_s'))} s, peak "
                    f"{fmt(r.get('peak_rss_mb'), '{:.0f}')} MB, check {'pass' if r['check']['pass'] else 'FAIL'}"
                    if r.get("ok") else ("TIMEOUT" if r.get("timeout") else "ERROR " + str(r.get("error"))[-300:]))
                    + (" (resumed)" if r.get("resumed") else ""))
                continue
            # ------------------------------------------------ loop, gpu, checks, precision
            s = sched(m)
            nested = "levels" in s
            env = env_of(m)
            dd = os.path.join(out, "data", m)
            tmpb = os.path.join(out, "tmp", m)
            if k == "data-prep":
                _, r = do(["data-prep", m, dd], "data-prep", env, {"model": m})
                res["data_prep"].append(r)
                log(f"{name} {m} data-prep: " + (f"ok, {r.get('prepare_s') or r.get('wall_s', 0):.3f} s" if r.get("ok")
                                                 else "ERROR " + str(r.get("error"))[:300]))
                if r.get("ok"):
                    env.update({"PILOT_DATA": dd, "PILOT_JAX_DATA": dd})
                continue
            if k in ("loop-build", "gpu-build"):
                _, r = do([k, m, t["prec"]], "build", env, {"model": m, "precision": t["prec"]})
                res["builds"].append(r)
                t["_ok"] = bool(r.get("ok"))
                log(f"{name} {m} {k} {t['prec']}: {'ok' if r.get('ok') else 'ERROR ' + str(r.get('error'))[:300]}")
                if r.get("ok") and k == "loop-build" and "PILOT_DATA" not in env:   # data layer built by loop-build
                    _, r = do(["data-prep", m, dd], "data-prep", env, {"model": m, "after": "loop-build"})
                    res["data_prep"].append(r)
                    log(f"{name} {m} data-prep after loop-build: " + ("ok" if r.get("ok") else
                                                                      "ERROR " + str(r.get("error"))[:300]))
                    if r.get("ok"):
                        env.update({"PILOT_DATA": dd, "PILOT_JAX_DATA": dd})
                continue
            if k == "gpu-check-cpu":
                _, r = do(["gpu-check-cpu", m, t["prec"]], "check-cpu", dict(env, PILOT_REPS="1"),
                          {"model": m, "precision": t["prec"]})
                res["checks_cpu"].append(r)
                bad = [c for c in (r.get("checks") or []) if c.get("ok") is False]
                log(f"{name} {m} gpu-check-cpu {t['prec']}: " + ("ok" if r.get("ok") and not bad else
                    "NOT OK " + str(r.get("error") or [c.get("what") for c in bad])[:300]))
                if nested and r.get("ok"):
                    for dv in device_order_cpu(plat, m, t["prec"], s):
                        dv.update({"model": m, "precision": t["prec"]})
                        res.setdefault("device_order_cpu", []).append(dv)
                continue
            if k in ("loop-run", "gpu-run"):
                build_ok = any(x.get("ok") for x in res["builds"] if x.get("model") == m and
                               x.get("precision") == t["prec"] and x.get("command", k.replace("run", "build")) ==
                               k.replace("run", "build"))
                if not build_ok:
                    continue
                resolve_ladder(t, self.rates)            # JAX's 8-worker cells: with the rates measured so far
                book, w, prec, form = t["book"], t["workers"], t["prec"], t["part"]
                ps, src = self.rates.pass_s(dict(t, n=t["n"]))
                o = os.path.join(tmpb, f"{form}-{prec}", book) if nested else os.path.join(tmpb, f"{form}-{prec}")
                args = (["loop-run", m, book, w, prec, o] if k == "loop-run" else ["gpu-run", m, book, prec, o])
                key = json.dumps(["run"] + [str(x) for x in args])
                if J.get(key) is None and ps is not None and ps > SKIP_S:
                    res["skipped"].append({"part": form, "model": m, "book": book, "workers": w, "precision": prec,
                                           "skipped": f"predicted {ps:.0f} s"})
                    log(f"{name} {m} {form} {book} x{w} {prec}: skipped: predicted {ps:.0f} s ({src})")
                    continue
                reps = 3 if (ps is None or ps < REPS3_S) else 1
                if ps is None:
                    reps = 1
                k2, r = do(args, "run", dict(env, PILOT_REPS=str(reps)),
                           {"part": form, "model": m, "book": book, "workers": w, "precision": prec, "n": t["n"],
                            "predicted_pass_s": ps, "predicted_from": src, "reps": reps})
                if r.get("ok") and "check" not in r:
                    r["check"] = verify_dv01(s, book, o, prec) if nested else verify(s, refs_of(m), book, o, prec)
                    J.put(k2, r)
                if r.get("ok"):
                    self.rates.measure(plat, m, form, prec, w, t["n"], r.get("best_s"))
                res["cases"].append(r)
                log(f"{name} {m} {form} {book} x{w} {prec}: " + _line(r, gpu=form == "gpu") +
                    (f" [predicted {ps:.2f} s, {src}]" if ps is not None and not r.get("resumed") else ""))
                continue
            if k == "precision":
                precision_tests(name, m, s, a, tmpb, res)
                done = [x for x in T[:T.index(t) + 1]]
                log(f"{name} after {m}: {(time.perf_counter() - t_plat) / 60:.1f} min elapsed, "
                    f"{sum(x['pred_s'] for x in done) / 60:.1f} predicted to here, "
                    f"{sum(x['pred_s'] for x in T) / 60:.1f} for the platform")
        part_done(cur_part)
        with open(os.path.join(out, "results.json"), "w") as f:
            json.dump(res, f, indent=1)
        return res


_REFS = {}


def refs_of(m):
    if m not in _REFS:
        _REFS[m] = Refs(sched(m))
    return _REFS[m]


def precision_tests(name, model, s, a, tmpb, res):
    nested = "levels" in s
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
            for prec in [p for p in a.precs if p != "f64"]:
                cand = os.path.join(tmpb, f"{part}-{prec}", sub)
                if not os.path.isfile(os.path.join(cand, "liability_pv.bin") if nested else
                                      out_path(s, "shipped", cand)):
                    continue
                rref, oref = (os.path.join(refd, sub) if refd else None), own
                if not nested and not os.path.isfile(out_path(s, "timing", cand)):
                    rref = reference_shipped_only(model, a.out)    # the test then compares the shipped book only
                    if os.path.isfile(out_path(s, "timing", own)):
                        oref = None                                # (own f64 has the timing book, f32 has not)
                for against, ref in (("own f64", oref), ("reference f64", rref)):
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


# ----------------------------------------------------------------------------------------------- combined tables
def _pps(n, s):
    return f"{n / s:,.0f}" if (n and s) else ""


def combined(results, a, cuts):
    """One table per model: recursive 1 and 8 workers, loop f64 1 and 8 workers, loop f32 8 workers, GPU f32, GPU
    f64, each with seconds and policies/s at the largest book each ran; the incumbent's recursive row as the baseline
    (speed-up = incumbent recursive seconds per policy on the same workers / the cell's seconds per policy)."""
    L = ["# Laptop benchmark: combined tables", "",
         f"Stage `{a.stage}`. Seconds are the best timed pass (recursive: the kit's warm pass, the best of three in one "
         f"process; loop: best of PILOT_REPS after a warm-up; GPU: kernel time over every chunk). Each cell is the "
         f"largest book the form ran on that platform (policies shown); policies/s = policies / seconds. Speed-up "
         f"(x) = the incumbent's recursive seconds per policy on the same number of workers (1 or 8; GPU against 8) / "
         f"the cell's. A GPU speed-up over the CPU loop compares per-policy rates: the GPU's at its largest book with "
         f"the loop's at 100,000 (DV01: twins1050), the largest CPU book. Checks: pass/FAIL of the checker (f64), the "
         f"largest relative difference (f32), or n/a (a book without a reference).", ""]
    if cuts:
        L += ["Cut to fit the 90-minute budget: " + "; ".join(w for _, w in cuts) + ".", ""]
    names = list(results)
    inc = results.get("incumbent", {})

    def rec_cell(r, m, w):
        xs = [c for c in r.get("recursive", []) if c.get("model") == m and c.get("workers") == w and c.get("n")
              and c.get("ok")]
        return xs[-1] if xs else None

    def best_case(r, m, part, prec, w=None):
        xs = [c for c in r.get("cases", []) if c.get("model") == m and c.get("part") == part and
              c.get("precision") == prec and c.get("book") != "shipped" and c.get("ok") and c.get("best_s")
              and (w is None or c.get("workers") == w)]
        return max(xs, key=lambda c: c.get("n") or 0) if xs else None

    for m in a.models.split(","):
        base = {w: rec_cell(inc, m, w) for w in (1, 8)}
        L += [f"## {m}", "", "| platform | recursive 1w | recursive 8w | loop f64 1w | loop f64 8w | loop f32 8w | "
              "GPU f32 | GPU f64 | GPU f32 / loop f64 8w |", "|---|---|---|---|---|---|---|---|---|"]
        for nm in (["incumbent"] if "incumbent" in names else []) + [n for n in names if n != "incumbent"]:
            r = results[nm]
            cells = []
            for kind, w, prec in (("rec", 1, None), ("rec", 8, None), ("loop", 1, "f64"), ("loop", 8, "f64"),
                                  ("loop", 8, "f32"), ("gpu", None, "f32"), ("gpu", None, "f64")):
                if kind == "rec":
                    if r["platform"] not in REC_PLATFORMS:
                        cells.append("n/a"); continue
                    c = rec_cell(r, m, w)
                    s_, n_ = (c.get("warm_run_s"), c.get("n")) if c else (None, None)
                    chk = ("pass" if c["check"]["pass"] else "FAIL") if c else ""
                else:
                    if r["platform"] not in LOOP_PLATFORMS:
                        cells.append("n/a"); continue
                    c = best_case(r, m, kind, prec, w)
                    s_, n_ = (c.get("best_s"), c.get("n")) if c else (None, None)
                    chk = _ok(c) if c else ""
                if not c:
                    sk = [x for x in r.get("skipped", []) if x.get("model") == m and x.get("part") ==
                          ("recursive" if kind == "rec" else kind) and (w is None or x.get("workers") == w)
                          and (prec is None or x.get("precision") == prec)]
                    cells.append(f"skipped ({sk[0]['skipped']})" if sk else "-")
                    continue
                bw = w or 8
                b = base.get(bw)
                spd = ""
                if b and b.get("warm_run_s") and b.get("n") and n_ and s_ and not (nm == "incumbent" and kind == "rec"):
                    spd = f", x{(b['warm_run_s'] / b['n']) / (s_ / n_):.1f}"
                cells.append(f"{s_:.3f} s @ {n_:,} ({_pps(n_, s_)}/s{spd}; {chk})")
            g, l8 = best_case(r, m, "gpu", "f32"), best_case(r, m, "loop", "f64", 8)
            cells.append(f"x{(l8['best_s'] / l8['n']) / (g['best_s'] / g['n']):.1f}" if (g and l8) else "")
            L.append(f"| {nm}{' (baseline)' if nm == 'incumbent' else ''} | " + " | ".join(cells) + " |")
        L.append("")
    fits = []
    for nm, r in results.items():
        for m in a.models.split(","):
            for prec in ("f32", "f64"):
                xs = sorted([c for c in r.get("cases", []) if c.get("part") == "gpu" and c.get("model") == m and
                             c.get("precision") == prec and c.get("ok") and c.get("best_s") and (c.get("n") or 0) >= 10000],
                            key=lambda c: c["n"])
                if len(xs) >= 2 and xs[-1]["n"] > xs[0]["n"]:
                    slope = (xs[-1]["best_s"] - xs[0]["best_s"]) / (xs[-1]["n"] - xs[0]["n"])
                    fixed = xs[0]["best_s"] - slope * xs[0]["n"]
                    fits.append((nm, m, prec, xs[0]["n"], xs[-1]["n"], fixed, slope, fixed + slope * 10000))
    if fits:
        L += ["## GPU: fixed cost and per-policy cost", "",
              "A line through the kernel times at the two largest-apart books: time = fixed + slope x policies.", "",
              "| platform | model | precision | books | fixed s | slope s per policy | policies/s (slope) | "
              "implied s for 10,000 |", "|---|---|---|---|---|---|---|---|"]
        for nm, m, prec, n0, n1, fixed, slope, t10 in fits:
            L.append(f"| {nm} | {m} | {prec} | {n0:,} and {n1:,} | {fixed:.4f} | {slope:.3e} | "
                     f"{(1 / slope if slope > 0 else float('nan')):,.0f} | {t10:.4f} |")
        L.append("")
    pg = [(nm, r["pgo"]["text"]) for nm, r in results.items() if r.get("pgo")]
    if pg:
        L += ["## Profile guidance of the recursive builds", ""] + [f"- {nm}: {t}" for nm, t in pg] + [""]
    # recursive builds
    rb = [(nm, b) for nm, r in results.items() for b in r.get("recursive_builds", [])]
    if rb:
        L += ["## Recursive builds (the kit; information only: on the laptop the six platforms build at once)", "",
              "| platform | model | clean build s | native prep s | peak build MB |", "|---|---|---|---|---|"]
        for nm, b in rb:
            L.append(f"| {nm} | {b['model']} | {fmt(b.get('clean_build_s'), '{:.1f}')} | {fmt(b.get('prep_s'), '{:.1f}')}"
                     f" | {fmt(b.get('clean_build_peak_mb'), '{:.0f}')} |")
        L.append("")
    rr = [(nm, c) for nm, r in results.items() for c in r.get("recursive", [])]
    if rr:
        L += ["## Recursive runs (first and warm pass, peak memory, check)", "",
              "| platform | model | book | workers | first s | warm s | process s | peak MB | check |",
              "|---|---|---|---|---|---|---|---|---|"]
        for nm, c in rr:
            L.append(f"| {nm} | {c.get('model')} | {c.get('book') or ''} | {c.get('workers')} | "
                     f"{fmt(c.get('first_run_s'))} | {fmt(c.get('warm_run_s'))} | {fmt(c.get('process_s'))} | "
                     f"{fmt(c.get('peak_rss_mb'), '{:.0f}')} | "
                     f"{('pass' if c['check']['pass'] else 'FAIL') if c.get('check') else ('timeout' if c.get('timeout') else 'error')} |")
        L.append("")
    sk = [(nm, x) for nm, r in results.items() for x in r.get("skipped", [])]
    if sk:
        L += ["## Skipped by prediction (pass above 30 s)", ""] + [
            f"- {nm} {x.get('part')} {x.get('model')} {x.get('book')} x{x.get('workers')} {x.get('precision', '')}: "
            f"{x['skipped']}" for nm, x in sk] + [""]
    return "\n".join(L) + "\n"


def pass_fail(results):
    L = ["| platform | data-prep | loop/GPU checks pass | gpu-check-cpu ok | recursive checks pass | precision tests pass "
         "| errors |", "|---|---|---|---|---|---|---|"]
    for nm, r in results.items():
        dp = r.get("data_prep", [])
        dm = list(dict.fromkeys(x.get("model") for x in dp))
        okm = {x.get("model") for x in dp if x.get("ok")}
        C = [c for c in r.get("cases", []) if c.get("ok")]
        cp = sum(1 for c in C if c.get("check", {}).get("pass") or c.get("check", {}).get("float32")
                 or c.get("check", {}).get("pass") is None)
        cc = r.get("checks_cpu", [])
        ccok = sum(1 for c in cc if c.get("ok") and not any(x.get("ok") is False for x in (c.get("checks") or [])))
        rc = [c for c in r.get("recursive", []) if c.get("check")]
        pr = r.get("precision", [])
        errs = [c for c in r.get("cases", []) + r.get("builds", []) + r.get("recursive", []) if not c.get("ok")] + \
            [x for x in dp if not x.get("ok") and x.get("model") not in okm]      # a data-prep retried with success
        L.append(f"| {nm} | {len(okm)}/{len(dm)} | {cp}/{len(r.get('cases', []))} | "
                 f"{f'{ccok}/{len(cc)}' if cc else '-'} | "
                 f"{sum(1 for c in rc if c['check']['pass'])}/{len(r.get('recursive', []))}"
                 f" | {sum(1 for p in pr if p.get('pass'))}/{len(pr)} | {len(errs)} |")
    return "\n".join(L) + "\n"


def platform_md(nm, r):
    L = [f"# {nm}", ""]
    if r.get("recursive_error"):
        L += [f"Recursive part not run: {r['recursive_error']}", ""]
    L += ["## Loop and GPU runs", "", "| model | form | book | policies | workers | precision | best s | reps | "
          "predicted pass s | check |", "|---|---|---|---|---|---|---|---|---|---|"]
    for c in r.get("cases", []):
        L.append(f"| {c.get('model')} | {c.get('part')} | {c.get('book')} | {c.get('n') or c.get('policies') or ''} | "
                 f"{c.get('workers', '')} | {c.get('precision')} | {_t(c)} | {c.get('reps', '')} | "
                 f"{fmt(c.get('predicted_pass_s'), '{:.2f}')} | {_ok(c)} |")
    if r.get("precision"):
        L += ["", "## Precision tests", "", "| model | form | book | variant | against | worst ratio | result |",
              "|---|---|---|---|---|---|---|"]
        for pc in r["precision"]:
            w = _worst(pc)
            L.append(f"| {pc['model']} | {pc['part']} | {pc['book']} | {pc['precision']} | {pc['against']} | "
                     f"{'' if w is None else f'{w:.3f}'} | {'PASS' if pc.get('pass') else 'FAIL'} |")
    if r.get("checks_cpu"):
        L += ["", "## gpu-check-cpu", ""] + [f"- {c.get('model')} {c.get('precision')}: "
                                             f"{'ok' if c.get('ok') else 'NOT OK'} "
                                             f"{json.dumps(c.get('checks') or c.get('error'))[:400]}"
                                             for c in r["checks_cpu"]]
    if r.get("device_order_cpu"):
        L += ["", "## DV01 device-order totals (gpu-check-cpu)", ""] + [
            f"- {d['model']} {d['precision']} {d['book']}: {d['total_dv01_t0_rel']:.1e} "
            f"({'PASS' if d['pass'] else 'FAIL'})" for d in r["device_order_cpu"]]
    errs = [c for c in r.get("cases", []) + r.get("builds", []) + r.get("data_prep", []) + r.get("recursive", [])
            if not c.get("ok")]
    if errs:
        L += ["", "## Errors and timeouts", ""] + [
            f"- {e.get('command', e.get('kind', e.get('part')))} {e.get('model', '')} {e.get('book', '') or ''} "
            f"{e.get('precision', '')}: {str(e.get('error'))[:400]}" for e in errs]
    tc = [c.get("toolchain") for c in r.get("builds", []) if c.get("toolchain")]
    if tc:
        L += ["", f"Tool chain (as its build reports it): {str(tc[0])[:400]}"]
    return "\n".join(L) + "\n"


# ----------------------------------------------------------------------------------------------- main
def main():
    global LOG
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--stage", choices=("quick", "full"), default="full")
    ap.add_argument("--platforms", default=ALL_PLATFORMS)
    ap.add_argument("--models", default="myga,ulsg,va,dv01", help="dv01 is DV01 at 1 bp (dv01_25bp is not run)")
    ap.add_argument("--precs", default="f64,f32")
    ap.add_argument("--parts", default=None, help="default recursive,loop,gpu,precision; with --cpu-only "
                                                  "recursive,loop,check-cpu,precision")
    ap.add_argument("--cpu-only", action="store_true", help="no gpu-build / gpu-run (the cloud gate)")
    ap.add_argument("--timeout", type=int, default=300, help="seconds per command (safety net; JAX the same)")
    ap.add_argument("--no-cuts", action="store_true", help="run the full plan even if predicted over 90 min")
    ap.add_argument("--predict", action="store_true", help="print the predicted minutes and stop")
    ap.add_argument("--rates", default=os.path.join(HERE, "rates.json"))
    ap.add_argument("--models-dir", default=os.path.join(REPO, "lifelib", "libraries", "uslib", "products"))
    ap.add_argument("--kit", default=os.path.join(os.path.dirname(REPO), "toolkit-kit", "benchmark", "kit"))
    ap.add_argument("--kit-out", default=os.path.join(os.path.dirname(REPO), "toolkit-recursive"))
    ap.add_argument("--out", default=os.path.join(BACK, "results-laptop"))
    ap.add_argument("--fresh", action="store_true", help="ignore the journals of an earlier run in --out")
    a = ap.parse_args()
    a.parts = (a.parts or ("recursive,loop,check-cpu,precision" if a.cpu_only else
                           "recursive,loop,gpu,precision")).split(",")
    if a.stage == "quick" and not a.cpu_only:
        ap.error("--stage quick is the cloud gate only: use it with --cpu-only (the laptop runs --stage full)")
    a.precs = a.precs.split(",")
    a.models_dir, a.out = os.path.abspath(a.models_dir), os.path.abspath(a.out)
    a.kit, a.kit_out = os.path.abspath(a.kit), os.path.abspath(a.kit_out)
    rates = Rates(a.rates)
    if not a.fresh and os.path.isdir(a.out):
        load_measured(rates, a.out)
    P = concurrent_builds(predict_plan(plan(a, rates), rates))
    mark_done(P, a)
    cuts = apply_cuts(P, a)
    resumed = any(t.get("done") for T in P.values() for t in T)
    txt = predicted_table(P, a.stage, cuts, title=f"Predicted minutes, stage {a.stage}" +
                          (" (what is left in this folder)" if resumed else ""))
    if a.predict:
        print(txt)
        return
    os.makedirs(a.out, exist_ok=True)
    LOG = open(os.path.join(a.out, "log.txt"), "a")
    mach = machine_record(a.out)
    json.dump(mach, open(os.path.join(a.out, "machine.json"), "w"), indent=1)
    json.dump({"stage": a.stage, "cuts": cuts, "tasks": P}, open(
        os.path.join(a.out, f"plan-{a.stage}.json"), "w"), indent=1, default=str)
    log(f"stage {a.stage}; machine: {json.dumps(mach)}")
    for ln in txt.splitlines():
        log(ln)
    if not os.path.isdir(a.models_dir):
        log(f"model folder not found: {a.models_dir} (data-prep will fail; set --models-dir)")
    R = Runner(a, rates)
    t_all = time.perf_counter()
    specs = []
    for spec in P:
        plat = spec.split(":")[0]
        if plat != "incumbent" and not os.path.isfile(os.path.join(BACK, plat, "run.sh")):
            log(f"{spec}: no backends/{plat}/run.sh: skipped")
        else:
            specs.append(spec)
    for ph in sorted({t["phase"] for T in P.values() for t in T}):
        tp = time.perf_counter()
        pp = sum(t["pred_s"] for sp in specs for t in P[sp] if t["phase"] == ph and not t.get("done")) / 60
        log(f"== phase {ph}: {PHASES[a.stage][ph]}; predicted {pp:.1f} min")
        if ph == 1:
            R.kit_builds([sp for sp in specs if any(t["kind"] == "kit-build" for t in P[sp])])
        for spec in specs:
            T = [t for t in P[spec] if t["phase"] == ph]
            if not T:
                continue
            name = spec.replace(":", "-")
            t0 = time.perf_counter()
            try:
                R.platform(spec, T)
            except Exception as e:
                import traceback
                log(f"{spec}: runner error {type(e).__name__}: {e}\n{traceback.format_exc()[-1500:]}")
                R.context(spec)[0]["runner_error"] = str(e)
            el = (time.perf_counter() - t0) / 60
            pr = sum(t["pred_s"] for t in T if not t.get("done")) / 60
            R.results[name]["phase_minutes"][str(ph)] = {"elapsed": el, "predicted": pr}
            log(f"{spec} phase {ph}: {el:.1f} min elapsed against {pr:.1f} predicted; run so far "
                f"{(time.perf_counter() - t_all) / 60:.1f} min of {total_min(P):.1f} predicted")
            open(os.path.join(a.out, name, "results.md"), "w").write(platform_md(spec, R.results[name]))
        log(f"== phase {ph} done: {(time.perf_counter() - tp) / 60:.1f} min elapsed against {pp:.1f} predicted")
    res_all = {"stage": a.stage, "machine": mach, "cuts": cuts, "platforms": R.results,
               "minutes": (time.perf_counter() - t_all) / 60, "predicted_minutes": total_min(P)}
    with open(os.path.join(a.out, f"results-{a.stage}.json"), "w") as f:
        json.dump(res_all, f, indent=1, default=str)
    with open(os.path.join(a.out, f"summary-{a.stage}.md"), "w") as f:
        f.write(f"# Laptop benchmark, stage {a.stage}\n\nMachine: {json.dumps(mach)}\n\n"
                f"{res_all['minutes']:.1f} min elapsed against {res_all['predicted_minutes']:.1f} predicted.\n\n"
                + txt + "\n## Pass / fail\n\n" + pass_fail(R.results) + "\n" +
                combined(R.results, a, cuts).split("\n", 2)[2])
    log(f"done in {res_all['minutes']:.1f} min: {a.out}/summary-{a.stage}.md")


if __name__ == "__main__":
    main()
