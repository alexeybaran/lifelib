"""One runner for the laptop benchmark (WSL2 Ubuntu, or any Linux machine): every platform's loop and GPU back end
(backends/<platform>/run.sh, the commands of BACKEND-TASK.md) and the recursive form of every platform that has one,
the incumbent included (the toolkit's harmonised code at ref 8b846804, driven with the toolkit's benchmark kit).
Every output is checked, the precision test is run, and one combined table per model is written.

    python3 backends/runner/run_platforms.py --stage quick|full [--platforms julia,rust,...,incumbent]
        [--parts recursive,loop,gpu,precision] [--models myga,ulsg,va,dv01] [--cpu-only] [--out DIR] [--fresh]
        [--timeout 300] [--no-cuts] [--kit DIR] [--kit-out DIR]
    python3 backends/runner/run_platforms.py --predict [--stage quick|full] [--cpu-only]   (minutes, then stop)

Sizing (no book is run blind). Every timed pass is predicted before it runs, from the per-policy rate of the same
(platform, model, form, precision, workers): measured in this run on the largest smaller book (at least 1,000
policies; GPU at least 50,000), else from the seed backends/runner/rates.json (made by make_rates.py from the
toolkit's 8-machine recursive medians, the cloud loop dry run and the laptop's first GPU run; laptop core = cloud
core; 8 workers = 1 worker / 5.8, the laptop's own 8-worker speed-up). A run whose predicted pass is above 30 s is
skipped and recorded as `skipped: predicted N s`. PILOT_REPS=3 where the predicted pass is under 3 s, else 1; the
warm-up stays. Timeouts (--timeout, 300 s, JAX the same) are a safety net only.

Books (single-level models MYGA, ULSG, VA; DV01 at 1 bp; dv01_25bp is not run):
  recursive  shipped (check, 1 worker); the kit's timing book (timing11200, timing9000, timing6647; DV01 twins1050) on
             1 and 8 workers (quick: 8 only); the asset step (1 worker); every recursive process runs one first and
             three warm passes (fixed in the toolkit's code: not settable without back-end changes).
  loop f64   shipped (1 worker); timing on 1 and 8 workers; 100,000 and 1,000,000 on 8 (quick: timing on 8).
             DV01: shipped; twins1050 on 1 and 8; N_big on 8.
  loop f32   shipped (1 worker) and timing (DV01 twins1050) on 8: the precision test reads both.
  GPU        f32 and f64: shipped, timing (the precision test reads its totals), 100,000, 1,000,000 (DV01: shipped,
             twins1050, N_big); quick: shipped, timing and 100,000 (DV01: shipped and twins1050).
  N_big      one number for every platform, chosen when the first DV01 loop is reached: the largest of 1,050, 5,250,
             10,500, 35,000 for which the slowest non-JAX loop f64 is predicted at most 30 s on 8 workers (kept in
             OUT/n_big.json). JAX runs it only if its own prediction is at most 30 s (the general rule).
  gpu-check-cpu (the GPU code on the CPU) runs with --cpu-only only (or when --parts names check-cpu), one pass.

Budget: --stage quick is predicted at most 20 min, --stage full at most 90 min on the laptop. If the full plan is
predicted longer, runs are cut in this order until it fits (unless --no-cuts): the 1,000,000 CPU books; the timed f32
CPU runs; the 8-worker recursive DV01. The cuts are printed and written to OUT/plan.json. The predicted total is
printed before the start, and elapsed against predicted after each platform and part.

Recursive stage. Needs the kit (toolkit branch pilot/benchmark, benchmark/kit) and its run folder (--kit-out) whose
src/ holds the ref, as setup_wsl.sh prepares them (kit phases source, machine, setup). The runner calls the kit
itself for the clean builds and native data preparation (PHASES="build prep", ONLY=<platform>) and, in full, for the
rebuild after the kit's one-formula change (PHASES=rebuild); it runs the timed cases with the kit's own command
line (`./run.sh MODEL INPUTS OUT BOOK THREADS` under the kit's measure.py, 1 worker pinned to core 3 as the kit
does, 8 workers unpinned) and the kit's own check (check_run). Only the kit's main entry of each platform is timed.
cpp and JAX have no recursive form: "not applicable".

Resume: every command's result is kept in OUT/<platform>/journal.jsonl (recursive: OUT/<platform>/recursive.jsonl,
and the kit's own steps.tsv). A rerun with the same OUT skips what is done and retries what failed. --fresh starts
over. A quick run's results are reused by the full run.

ENV set for every loop/GPU command: PILOT_REPS; PILOT_GPU_ROUTE (for "platform:route"); PILOT_MODELS,
PILOT_MODELS_DIR, PILOT_MODEL_DIR, PILOT_JAX_TOOLKIT; after data-prep PILOT_DATA, PILOT_JAX_DATA.

Machine record (OUT/machine.json): OS, kernel, CPU model and count, memory, GPU name, driver and CUDA version, each
tool chain's version line as its build reports it; no host name, user name or e-mail.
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
DV01_N = (1050, 5250, 10500, 35000)
MIN_N = {"loop": 1000, "recursive": 1000, "gpu": 50000}
CUTS = (("cpu1m", "the 1,000,000 CPU books"), ("f32cpu", "the timed f32 CPU runs"),
        ("recdv01_8w", "the 8-worker recursive DV01"))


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


def choose_nbig(rates, plats):
    """The largest DV01 book for which the slowest non-JAX loop f64 is predicted at most 30 s on 8 workers."""
    lp = [p for p in plats if p in LOOP_PLATFORMS and p != "jax"] or [p for p in LOOP_PLATFORMS if p != "jax"]
    for n in sorted(DV01_N, reverse=True):
        worst = max((rates.per_policy(p, "dv01", "loop", "f64", 8)[0] or 0.0) * n for p in lp)
        if worst <= SKIP_S:
            return n, worst
    return DV01_N[0], None


# ----------------------------------------------------------------------------------------------- the plan
def plan(a, rates, nbig):
    """Tasks per platform, in run order. A task: plat, part, kind, model, book, n, workers, prec, form, cut."""
    full = a.stage == "full"
    models = a.models.split(",")
    P = {}
    for spec in a.platforms.split(","):
        plat = spec.split(":")[0]
        T = []
        add = lambda **kw: T.append(dict(plat=plat, spec=spec, **kw))
        if "recursive" in a.parts and plat in REC_PLATFORMS:
            add(part="recursive", kind="kit-build", model=None)
            for m in models:
                if m not in KIT_MODEL:
                    continue
                kb = KIT_BOOK[m]
                add(part="recursive", kind="rec-run", model=m, book="shipped", n=0, workers=1, form="recursive")
                for w in ([1, 8] if full else [8]):
                    add(part="recursive", kind="rec-run", model=m, book=kb, n=KIT_BOOK_N[kb], workers=w,
                        form="recursive", cut="recdv01_8w" if (m == "dv01" and w == 8) else None)
            add(part="recursive", kind="asset", model="asset", workers=1)
            if full:
                add(part="recursive", kind="kit-rebuild", model=None)
        if plat in LOOP_PLATFORMS and ({"loop", "gpu", "check-cpu"} & set(a.parts)):
            for m in models:
                s = sched(m)
                nested = "levels" in s
                tb = "twins1050" if nested else "timing"
                big = [str(nbig)] if nested else ["100000", "1000000"]
                add(part="loop", kind="data-prep", model=m)
                if "loop" in a.parts:
                    for prec in a.precs:
                        add(part="loop", kind="loop-build", model=m, prec=prec)
                        runs = [("shipped", 1)]
                        if prec == "f64":
                            runs += ([(tb, 1), (tb, 8)] + [(b, 8) for b in big]) if full else [(tb, 8)]
                        else:                    # the precision test reads the timing (twins1050) totals too
                            runs += [(tb, 8)]
                        for b, w in runs:
                            cut = ("cpu1m" if b == "1000000" else "f32cpu" if (prec != "f64" and b != "shipped")
                                   else None)
                            add(part="loop", kind="loop-run", model=m, book=b, n=0 if b == "NBIG" else book_n(s, b),
                                workers=w, prec=prec,
                                form="loop", cut=cut)
                for prec in a.precs:
                    if "check-cpu" in a.parts:
                        add(part="check-cpu", kind="gpu-check-cpu", model=m, prec=prec)
                    if "gpu" in a.parts and not a.cpu_only:
                        add(part="gpu", kind="gpu-build", model=m, prec=prec)
                        books = (["shipped", tb] if nested else ["shipped", tb, "100000"]) + \
                            ((big if nested else ["1000000"]) if full else [])   # tb: the precision test's book
                        for b in books:
                            add(part="gpu", kind="gpu-run", model=m, book=b, n=0 if b == "NBIG" else book_n(s, b),
                                workers=1, prec=prec,
                                form="gpu")
                if "precision" in a.parts:
                    add(part="precision", kind="precision", model=m)
        P[spec] = T
    return P


def predict_plan(P, rates):
    """Predicted seconds per task (0 for a run predicted to be skipped), and the totals per platform and part."""
    for T in P.values():
        for t in T:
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
    book = str(t["n"]) if t["book"] == "NBIG" else t["book"]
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


def predicted_table(P, stage, cuts=(), title=None):
    parts = ["recursive", "loop", "gpu", "check-cpu", "precision"]
    used = [p for p in parts if any(t["part"] == p for T in P.values() for t in T)]
    L = ["| platform | " + " | ".join(used) + " | total |", "|---|" + "---|" * (len(used) + 1)]
    tot = {p: 0.0 for p in used}
    for spec, T in P.items():
        row = []
        for p in used:
            x = sum(t["pred_s"] for t in T if t["part"] == p and not t.get("done")) / 60.0
            tot[p] += x
            na = (p == "recursive" and spec.split(":")[0] not in REC_PLATFORMS) or \
                 (p != "recursive" and spec.split(":")[0] not in LOOP_PLATFORMS)
            row.append("n/a" if na else f"{x:.1f}")
        L.append(f"| {spec} | " + " | ".join(row) + f" | {sum(t['pred_s'] for t in T if not t.get('done')) / 60:.1f} |")
    L.append("| **all** | " + " | ".join(f"**{tot[p]:.1f}**" for p in used) +
             f" | **{sum(tot.values()):.1f}** |")
    skipped = [t for T in P.values() for t in T if t.get("skip") and not t.get("done")]
    txt = f"{title or 'Predicted minutes, stage ' + stage}:\n\n" + "\n".join(L) + "\n"
    if skipped:
        txt += "\nSkipped by prediction (pass above 30 s): " + "; ".join(
            f"{t['spec']} {t['part']} {t['model']} {t.get('book')} x{t.get('workers')} {t.get('prec', '')} "
            f"({t['skip']})" for t in skipped) + "\n"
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

    def phases(self, plat, phases, timeout):
        env = dict(os.environ, ONLY=plat, PHASES=phases, ROUNDS="1")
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
        try:
            p = subprocess.run([sys.executable, os.path.join(self.kit, "lib", "measure.py"), "--interval", "0.02",
                                "--json", mj, "--log", os.path.join(d, "run.log"), "--cwd", pd, "--", "bash", "-c",
                                cmd], capture_output=True, text=True, timeout=timeout)
            rc = p.returncode
        except subprocess.TimeoutExpired:
            return {"ok": False, "timeout": True, "error": f"timeout after {timeout} s", "wall_s": float(timeout)}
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
    def __init__(self, a, rates, nbig_file):
        self.a, self.rates, self.nbig_file = a, rates, nbig_file
        self.kit = Kit(a)
        self.shim = toolkit_shim(a.out, a.models_dir)
        self.results = {}

    def nbig(self):
        if os.path.isfile(self.nbig_file):
            return json.load(open(self.nbig_file))["n_big"]
        n, worst = choose_nbig(self.rates, [s.split(":")[0] for s in self.a.platforms.split(",")])
        json.dump({"n_big": n, "slowest_non_jax_loop_f64_8w_predicted_s": worst,
                   "chosen": datetime.datetime.utcnow().isoformat(timespec="seconds") + "Z"},
                  open(self.nbig_file, "w"))
        log(f"DV01 N_big = {n:,} (slowest non-JAX loop f64 on 8 workers predicted {worst or float('nan'):.1f} s)")
        return n

    def platform(self, spec, T):
        a = self.a
        plat, _, route = spec.partition(":")
        name = spec.replace(":", "-")
        out = os.path.join(a.out, name)
        os.makedirs(out, exist_ok=True)
        res = self.results.setdefault(name, {"platform": plat, "route": route or None, "data_prep": [], "builds": [],
                                             "cases": [], "checks_cpu": [], "precision": [], "recursive": [],
                                             "recursive_builds": [], "skipped": [], "part_minutes": {}})
        J = Journal(os.path.join(out, "journal.jsonl"), a.fresh)
        JR = Journal(os.path.join(out, "recursive.jsonl"), a.fresh)
        envs = {}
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
            if m == "dv01":
                self.nbig()                      # N_big is chosen at the start of the DV01 stage, once for all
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
                book, w, prec, form = t["book"], t["workers"], t["prec"], t["part"]
                if book == "NBIG":
                    book = str(self.nbig())
                    t["n"] = int(book)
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
        log(f"{name}: " + "; ".join(f"{p} {x['elapsed']:.1f} min elapsed / {x['predicted']:.1f} predicted"
                                    for p, x in res["part_minutes"].items()))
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
                for against, ref in (("own f64", own), ("reference f64", os.path.join(refd, sub) if refd else None)):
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


def combined(results, a, cuts, nbig):
    """One table per model: recursive 1 and 8 workers, loop f64 1 and 8 workers, GPU f32, GPU f64, each with
    seconds and policies/s at the largest book each ran; the incumbent's recursive row as the baseline (speed-up =
    incumbent recursive seconds per policy on the same workers / the cell's seconds per policy)."""
    L = ["# Laptop benchmark: combined tables", "",
         f"Stage `{a.stage}`. Seconds are the best timed pass (recursive: the kit's warm pass, the best of three in one "
         f"process; loop: best of PILOT_REPS after a warm-up; GPU: kernel time over every chunk). Each cell is the "
         f"largest book the form ran on that platform (policies shown); policies/s = policies / seconds. Speed-up = "
         f"the incumbent's recursive seconds per policy on the same number of workers (1 or 8; GPU against 8) / the "
         f"cell's. Checks: pass/FAIL of the checker (f64), or the largest relative difference (f32).", ""]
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
        L += [f"## {m}", "", "| platform | recursive 1w | recursive 8w | loop f64 1w | loop f64 8w | GPU f32 | GPU f64 |",
              "|---|---|---|---|---|---|---|"]
        for nm in (["incumbent"] if "incumbent" in names else []) + [n for n in names if n != "incumbent"]:
            r = results[nm]
            cells = []
            for kind, w, prec in (("rec", 1, None), ("rec", 8, None), ("loop", 1, "f64"), ("loop", 8, "f64"),
                                  ("gpu", None, "f32"), ("gpu", None, "f64")):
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
            L.append(f"| {nm}{' (baseline)' if nm == 'incumbent' else ''} | " + " | ".join(cells) + " |")
        L.append("")
    # recursive builds
    rb = [(nm, b) for nm, r in results.items() for b in r.get("recursive_builds", [])]
    if rb:
        L += ["## Recursive builds (the kit)", "",
              "| platform | model | clean build s | native prep s | rebuild after one-formula change s | verified | "
              "peak build MB |", "|---|---|---|---|---|---|---|"]
        for nm, b in rb:
            L.append(f"| {nm} | {b['model']} | {fmt(b.get('clean_build_s'), '{:.1f}')} | {fmt(b.get('prep_s'), '{:.1f}')}"
                     f" | {fmt(b.get('rebuild_after_touch_s'), '{:.1f}')} | "
                     f"{'' if 'rebuild_verified' not in b else ('yes' if b['rebuild_verified'] else 'NO')} | "
                     f"{fmt(b.get('clean_build_peak_mb'), '{:.0f}')} |")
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
    if nbig:
        L += [f"DV01 N_big = {nbig:,}.", ""]
    return "\n".join(L) + "\n"


def pass_fail(results):
    L = ["| platform | data-prep | loop/GPU checks pass | recursive checks pass | precision tests pass | errors |",
         "|---|---|---|---|---|---|"]
    for nm, r in results.items():
        dp = r.get("data_prep", [])
        dm = list(dict.fromkeys(x.get("model") for x in dp))
        C = [c for c in r.get("cases", []) if c.get("ok")]
        cp = sum(1 for c in C if c.get("check", {}).get("pass") or c.get("check", {}).get("float32"))
        rc = [c for c in r.get("recursive", []) if c.get("check")]
        pr = r.get("precision", [])
        errs = [c for c in r.get("cases", []) + r.get("builds", []) + dp + r.get("recursive", []) if not c.get("ok")]
        L.append(f"| {nm} | {sum(1 for x in dm if any(y.get('ok') for y in dp if y.get('model') == x))}/{len(dm)} | "
                 f"{cp}/{len(r.get('cases', []))} | {sum(1 for c in rc if c['check']['pass'])}/{len(r.get('recursive', []))}"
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
    ap.add_argument("--stage", choices=("quick", "full"), default="quick")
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
    a.precs = a.precs.split(",")
    a.models_dir, a.out = os.path.abspath(a.models_dir), os.path.abspath(a.out)
    a.kit, a.kit_out = os.path.abspath(a.kit), os.path.abspath(a.kit_out)
    rates = Rates(a.rates)
    nbig_file = os.path.join(a.out, "n_big.json")
    if a.fresh and not a.predict and os.path.isfile(nbig_file):
        os.remove(nbig_file)
    if not a.fresh and os.path.isdir(a.out):
        load_measured(rates, a.out)
    nbig = json.load(open(nbig_file))["n_big"] if os.path.isfile(nbig_file) else \
        choose_nbig(rates, [s.split(":")[0] for s in a.platforms.split(",")])[0]
    def build(aa):
        P = predict_plan(plan(aa, rates, "NBIG"), rates)
        for T in P.values():                     # N_big's runs predicted at the (predicted or chosen) N_big
            for t in T:
                if t.get("book") == "NBIG":
                    t["n"] = nbig
        return predict_plan(P, rates)
    P = build(a)
    mark_done(P, a)
    cuts = apply_cuts(P, a)
    resumed = any(t.get("done") for T in P.values() for t in T)
    txt = predicted_table(P, a.stage, cuts, title=f"Predicted minutes, stage {a.stage}" +
                          (" (what is left in this folder)" if resumed else "")) + \
        f"\nDV01 N_big: {nbig:,}{'' if os.path.isfile(nbig_file) else ' (predicted)'}\n"
    if a.stage == "full" and a.predict:          # the laptop runs quick first; full then reuses its results
        Q = build(argparse.Namespace(**dict(vars(a), stage="quick")))
        qs = {task_key(a, t)[1] for T in Q.values() for t in T}
        P2 = build(a)
        mark_done(P2, a, quick_sigs=qs)
        cuts2 = apply_cuts(P2, a)
        txt += "\n" + predicted_table(P2, a.stage, cuts2, title="Predicted minutes, stage full after stage quick "
                                       "into the same folder (builds and quick runs reused)")
    if a.predict:
        print(txt)
        return
    os.makedirs(a.out, exist_ok=True)
    LOG = open(os.path.join(a.out, "log.txt"), "a")
    mach = machine_record(a.out)
    json.dump(mach, open(os.path.join(a.out, "machine.json"), "w"), indent=1)
    json.dump({"stage": a.stage, "cuts": cuts, "n_big_predicted": nbig, "tasks": P}, open(
        os.path.join(a.out, f"plan-{a.stage}.json"), "w"), indent=1, default=str)
    log(f"stage {a.stage}; machine: {json.dumps(mach)}")
    for ln in txt.splitlines():
        log(ln)
    if not os.path.isdir(a.models_dir):
        log(f"model folder not found: {a.models_dir} (data-prep will fail; set --models-dir)")
    R = Runner(a, rates, nbig_file)
    t_all = time.perf_counter()
    for spec, T in P.items():
        plat = spec.split(":")[0]
        if plat != "incumbent" and not os.path.isfile(os.path.join(BACK, plat, "run.sh")):
            log(f"{spec}: no backends/{plat}/run.sh: skipped")
            continue
        t0 = time.perf_counter()
        try:
            R.platform(spec, T)
        except Exception as e:
            import traceback
            log(f"{spec}: runner error {type(e).__name__}: {e}\n{traceback.format_exc()[-1500:]}")
            R.results.setdefault(spec.replace(":", "-"), {"platform": plat})["runner_error"] = str(e)
        el, pr = (time.perf_counter() - t0) / 60, sum(t["pred_s"] for t in T) / 60
        R.results[spec.replace(":", "-")]["minutes"] = {"elapsed": el, "predicted": pr}
        done_el = (time.perf_counter() - t_all) / 60
        log(f"{spec}: done, {el:.1f} min elapsed against {pr:.1f} predicted (run so far {done_el:.1f} min of "
            f"{total_min(P):.1f} predicted)")
        r = R.results.get(spec.replace(":", "-"))
        if r and "cases" in r:
            open(os.path.join(a.out, spec.replace(":", "-"), "results.md"), "w").write(platform_md(spec, r))
    nb = json.load(open(nbig_file))["n_big"] if os.path.isfile(nbig_file) else None
    res_all = {"stage": a.stage, "machine": mach, "cuts": cuts, "n_big": nb, "platforms": R.results,
               "minutes": (time.perf_counter() - t_all) / 60, "predicted_minutes": total_min(P)}
    with open(os.path.join(a.out, f"results-{a.stage}.json"), "w") as f:
        json.dump(res_all, f, indent=1, default=str)
    with open(os.path.join(a.out, f"summary-{a.stage}.md"), "w") as f:
        f.write(f"# Laptop benchmark, stage {a.stage}\n\nMachine: {json.dumps(mach)}\n\n"
                f"{res_all['minutes']:.1f} min elapsed against {res_all['predicted_minutes']:.1f} predicted.\n\n"
                + txt + "\n## Pass / fail\n\n" + pass_fail(R.results) + "\n" +
                combined(R.results, a, cuts, nb).split("\n", 2)[2])
    log(f"done in {res_all['minutes']:.1f} min: {a.out}/summary-{a.stage}.md")


if __name__ == "__main__":
    main()
