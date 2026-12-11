"""One runner for the laptop benchmark (WSL2 Ubuntu, or any Linux machine): every platform's loop and GPU back end
(backends/<platform>/run.sh, the commands of BACKEND-TASK.md) and the recursive form of every platform that has one,
the incumbent included (the toolkit's harmonised code at ref cac62ffa, driven with the toolkit's benchmark kit).
Every output is checked, the precision test is run, and one combined table per model is written.

    python3 backends/runner/run_platforms.py --stage full [--platforms julia,rust,...,incumbent]
        [--parts recursive,loop,gpu,precision] [--models myga,ulsg,va,dv01] [--out DIR] [--fresh] [--timeout 300]
        [--kit DIR] [--kit-out DIR]
    python3 backends/runner/run_platforms.py --predict --stage full          (predicted minutes, then stop)
    python3 backends/runner/run_platforms.py --stage quick --cpu-only        (the cloud gate only)

Clean start (coordinator): phase 1 first removes each loop/GPU back end's build and cache outputs (CLEAN_PATHS) and
that platform's journal, data and outputs in OUT, unless all its builds finished in OUT already (a resumed run);
clean.json records what was removed. Every build is stamped with the schedule file's hash and the back-end commit
(OUT/<platform>/stamps.json); a run is refused if its build's stamp differs or is missing. A run that reports
building something is flagged "implicit build".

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
       JAX        its 8-worker cells step down 100,000 -> 25,000 -> timing book until the predicted pass is under 3 s;
       16 workers loop f64 at 100,000 (DV01 twins1050), information: 8 workers read against 16 logical CPUs;
       asset      seven implementations (six through the kit's asset entry, cpp through backends/cpp/asset; JAX not
                  implemented): 3 separate processes, each a first run and the entry's warm runs, 1 worker, not
                  pinned; first (median of 3), warm minimum and median over every warm run, 10th-90th percentile,
                  per-process medians; flagged if the process medians differ by more than 5% or a process drifts.
  3  GPU runs: f32 and f64 at 100,000 and 1,000,000 (DV01: twins1050, then 35,000 in f32 and 10,500 in f64); then
     the precision test of the GPU form: f32 against the platform's own f64 GPU outputs and the reference
     interpreter's f64 (single-level: shipped book; DV01: shipped and twins1050).
  Labelled extras (end of phase 3, not in the main tables): .NET PILOT_HOIST=1 and JAX PILOT_JAX_MEMO_ALL=1 on MYGA
  and DV01, loop f64 1 worker and GPU f32: built with the switch, run, rebuilt without it.
  MYGA's loop-build f64 and gpu-build f32 are run a second time at once, nothing changed ("rebuild, no change":
  one sample per platform and form).
  Drift: the calibration command (cpp, MYGA, timing book, 1 worker, f64) at the start of phase 2, after each
  platform and at its end; in phase 3 its GPU twins (cpp, MYGA, 100,000, f32 and f64; f64 added on the laptop, fix
  8). A calibration more than 5% off the first of its series is repeated once after 60 s; both are recorded.
  Mojo's GPU form with contraction on (PILOT_GPU_CONTRACT=fast, ULSG 1,000,000 f64 and f32) is a labelled extra:
  the cost of the contraction-off setting (laptop fix 7).
  Not on the laptop: gpu-check-cpu, the recursive rebuild after the one-formula change, dv01_25bp.

Diagnostics (diagnostics.py): runs.jsonl, one record per command (also skipped and failed): what, how (command
line, PILOT_* environment), start and end, exit code, the back end's JSON line, the last 40 lines of stderr, every
timed pass, the warm-up, start-up (wall minus the passes), user and system CPU and peak resident memory of the
process tree (wait4), the machine state over the command (samples.csv at 1 Hz: load, free memory, CPU frequency
and temperature where exposed, GPU utilisation, memory, temperature, power, SM clock, throttle reasons from one
`nvidia-smi -lms 1000`), flags (disturbed: 1-minute load above 1.0 before it, or another GPU process). Build logs
in OUT/<platform>/logs. At the end: agreement.md (outputs against the reference, loop against GPU, platform
against platform, recursive against loop, the asset step), DIAGNOSTICS.md (the anomalies with their evidence),
environment.json, drift.json. Home paths become ~, the host name "laptop".

Sizing. Every timed pass is predicted before it runs, from the per-policy rate of the same (platform, model, form,
precision, workers): measured in this run (at least 1,000 policies; GPU at least 50,000), else the seed
backends/runner/rates.json (make_rates.py: the toolkit's 8-machine recursive medians, the cloud loop dry run, the
laptop's first GPU run; laptop core = cloud core; 8 workers = 1 worker / 5.8). A run whose predicted pass is above
30 s is skipped and recorded as `skipped: predicted N s`. PILOT_REPS=3 where the predicted pass is under 3 s, else 1;
the warm-up stays. Timeouts (--timeout, 300 s, JAX the same) are a safety net only.

Budget. The predicted minutes per platform and phase are printed before the start, and elapsed against predicted
after each platform and phase. If the plan is predicted over --budget (120) minutes, runs are cut in this order until
it fits (unless --no-cuts): the f32 CPU runs; the 8-worker recursive DV01. Written to OUT/plan-full.json.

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
import argparse, calendar, datetime, glob, json, math, os, re, shutil, statistics, subprocess, sys, threading, time

HERE = os.path.dirname(os.path.abspath(__file__))
BACK = os.path.dirname(HERE)
ROOT = os.path.dirname(BACK)
REPO = os.path.normpath(os.path.join(ROOT, "..", "..", ".."))
sys.path[:0] = [ROOT, os.path.join(ROOT, "gpu")]
import numpy as np                                     # noqa: E402
import diagnostics as D                                # noqa: E402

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

    def totals_tol(self, N):
        """The tolerance of each total of a book of N built by repeating the shipped policies: the per-policy
        tolerance (abs 1e-6 + rel 1e-10) carried through the repeats, sum over p of count_p x (1e-6 + 1e-10 |ref_p|)
        (laptop fix 1: a shipped value within its own tolerance, repeated ~4,350 times, failed the total's)."""
        P = self.shipped.shape[0]
        cnt = np.bincount(np.arange(N) % P, minlength=P).astype(np.float64)
        return np.tensordot(cnt, 1e-6 + 1e-10 * np.abs(self.shipped), axes=(0, 0))


def check(a, ref, tol=None):
    """Per value: |a - ref| <= tol (default abs 1e-6 + rel 1e-10 of ref), or bit-equal."""
    a, ref = np.asarray(a, dtype=np.float64), np.asarray(ref)
    if a.size != ref.size:
        return {"pass": False, "error": f"{a.size} values for {ref.size}"}
    a = a.reshape(ref.shape)
    err = np.abs(a - ref)
    lim = (1e-6 + 1e-10 * np.abs(ref)) if tol is None else tol
    ok = (err <= lim) | (a == ref)
    rel = err / np.where(ref == 0, 1.0, np.abs(ref))
    sig = np.abs(ref) >= 1e-3 * max(1.0, float(np.abs(ref).max()))
    c = {"values": int(a.size), "within_tolerance": int(ok.sum()), "bit_equal": int((a == ref).sum()),
         "pass": bool(ok.all()), "max_abs_diff": float(np.nanmax(err)), "max_rel_diff": float(np.nanmax(rel)),
         "max_rel_diff_significant": float(np.nanmax(rel[sig])) if sig.any() else 0.0,
         "max_err_over_tolerance": float(np.nanmax(err / np.where(lim > 0, lim, 1.0)))}
    if tol is not None:
        c["tolerance"] = "per-policy tolerance carried through the repeats (sum of count_p x (1e-6 + 1e-10 |ref_p|))"
    return c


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
    N = book_n(s, b)
    if b == "shipped":
        c = check(np.fromfile(p, "<f8"), refs.shipped)
    elif b == "timing" or N == s["inputs"]["timing_policies"]:
        c = check(np.fromfile(p, "<f8"), refs.totals(N))          # the timing book's own reference: unchanged
    else:
        c = check(np.fromfile(p, "<f8"), refs.totals(N), tol=refs.totals_tol(N))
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
_HOME = os.path.expanduser("~").rstrip("/")


def jkey(key):
    """A journal key with the home folder written as ~ (laptop: the committed journals carry no home path, and a
    journal written either way still resumes)."""
    return key.replace(_HOME + "/", "~/") if _HOME and _HOME != "/" else key


class Journal:
    """The results of the commands of one platform, kept on disk so that an interrupted run can resume.
    A record with "forgotten" set (runner --forget) makes its command run again."""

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
                self.done[jkey(r["_key"])] = r
        self.f = open(path, "a")

    def get(self, key):
        r = self.done.get(jkey(key))
        return r if r is not None and (r.get("ok") or r.get("timeout")) and not r.get("forgotten") else None

    def put(self, key, r):
        key = jkey(key)
        r["_key"] = key
        self.done[key] = r
        self.f.write(json.dumps(r) + "\n"); self.f.flush()


def run_group(cmd, env, cwd, timeout, log_path=None):
    """Run a command in its own process group; on timeout the whole group is killed (no orphan keeps running).
    Returns a CompletedProcess with .rusage (user and system CPU seconds and peak resident memory of the process
    tree, from wait4), .start/.end (UTC) and, if log_path is given, the full stdout and stderr written there."""
    start = D.now_iso()
    try:
        pr = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env, cwd=cwd,
                              start_new_session=True, errors="replace")
    except OSError as e:
        return {"ok": False, "error": f"cannot run: {e}", "start": start, "end": D.now_iso()}
    buf = {"out": [], "err": []}
    ths = [threading.Thread(target=lambda k, f: buf[k].append(f.read()), args=(k, f), daemon=True)
           for k, f in (("out", pr.stdout), ("err", pr.stderr))]
    for th in ths:
        th.start()
    timer = threading.Timer(timeout, lambda: _killpg(pr.pid))
    timer.start()
    _, status, ru = os.wait4(pr.pid, 0)
    timed_out = not timer.is_alive()
    timer.cancel()
    pr.returncode = os.waitstatus_to_exitcode(status)
    for th in ths:
        th.join(10)
    out, err = "".join(buf["out"]), "".join(buf["err"])
    if log_path:
        os.makedirs(os.path.dirname(log_path), exist_ok=True)
        with open(log_path, "w") as f:
            f.write(D.scrub(f"$ {' '.join(map(str, cmd))}\n--- stdout\n{out}\n--- stderr\n{err}\n"))
    rus = {"user_s": round(ru.ru_utime, 3), "sys_s": round(ru.ru_stime, 3), "peak_rss_mb": round(ru.ru_maxrss / 1024, 1),
           "peak_rss_note": "largest resident set of any process of the tree (wait4)"}
    if timed_out:
        return {"ok": False, "timeout": True, "error": f"timeout after {timeout} s", "wall_s": float(timeout),
                "start": start, "end": D.now_iso(), "rusage": rus, "stderr_tail40": "\n".join(err.splitlines()[-40:])}
    cp = subprocess.CompletedProcess(cmd, pr.returncode, out, err)
    cp.rusage, cp.start, cp.end = rus, start, D.now_iso()
    return cp


def _killpg(pid):
    import signal
    try:
        os.killpg(pid, signal.SIGKILL)
    except OSError:
        pass


def call(plat, route, args, timeout, env_extra, log_path=None):
    """Run backends/<plat>/run.sh ARGS; the JSON object is the last stdout line that parses as JSON."""
    env = dict(os.environ)
    env.update(env_extra)
    if route:
        env["PILOT_GPU_ROUTE"] = route
    t0 = time.perf_counter()
    cmd = [os.path.join(BACK, plat, "run.sh")] + [str(x) for x in args]
    p = run_group(cmd, env, os.path.join(BACK, plat), timeout, log_path)
    if isinstance(p, dict):
        p["command_line"] = " ".join(cmd)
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
    r.update({"start": p.start, "end": p.end, "exit_code": p.returncode, "rusage": p.rusage,
              "stderr_tail40": "\n".join(p.stderr.splitlines()[-40:]), "command_line": " ".join(cmd)})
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
KIT_REF = "cac62ffaca21f09b3815764fb4bd4c7c3d3231f7"   # eval/harmonised with the 25-repeat asset drivers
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
        if k in ("loop-build", "gpu-build"):    # gpu-build assumed as long as loop-build; the sampled no-change
            #                                     rebuild as long again (it was, in the cloud test)
            b = lb.get(f"loop_build_{t['prec']}_s") or lb.get("loop_build_f64_s", 10.0)
            return b * (2 if (m, k, t["prec"]) in REBUILD_SAMPLE else 1)
        if k == "gpu-check-cpu":
            return R.get("check_cpu", {}).get(p, {}).get(m, {}).get(t["prec"], 30.0)
        if k == "precision":
            return 3.0
        if k == "asset3":
            if p == "jax":
                return 0.0
            ps = R["recursive"].get(p, {}).get("asset", {}).get("process_s", 1.0)
            return 3 * (ps + 25 * 0.08 + 1.0) + (20.0 if p == "cpp" else 0.0)
        if k == "placement":
            return 2 * self.command_s(dict(t, kind="loop-run"))
        if k == "extra":
            bld = lb.get(f"loop_build_{t['prec']}_s") or lb.get("loop_build_f64_s", 10.0)
            ps, _ = self.pass_s(t)
            return 2 * bld + 2.0 + (ps or 1.0) * 4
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
        if "asset" in a.parts and (plat in REC_PLATFORMS or plat in ("cpp", "jax")):
            add(part="asset", kind="asset3", model="asset", workers=1, form="asset")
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
        if "extras" in a.parts and "loop" in a.parts:
            for x in extra_cells(plat, models, gpu=False):
                add(part="extra", kind="extra", **x)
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
                    if "f32" in a.precs and "levels" not in s:      # the loop f32 precision test reads the shipped
                        add(1, part="loop", kind="loop-run", model=m, book="shipped",       # book (laptop fix 2b)
                            n=book_n(s, "shipped"), workers=1, prec="f32", form="loop")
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
        if "asset" in a.parts and (plat in REC_PLATFORMS or plat in ("cpp", "jax")):
            add(2, part="asset", kind="asset3", model="asset", workers=1, form="asset")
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
                b = "twins1050" if nested else "100000"      # information: 8 workers read against 16 logical CPUs
                add(2, part="loop", kind="loop-run", model=m, book=b, n=book_n(s, b), workers=16, prec="f64",
                    form="loop", ladder=list(JAX_LADDER) if (plat == "jax" and b == "100000") else None, info="16w")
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
        if "extras" in a.parts:
            for x in extra_cells(plat, models, gpu=gpu):
                add(3, part="extra", kind="extra", **x)
        if plat in PLACEMENT_ALT and "loop" in a.parts and "myga" in models:
            add(2, part="loop", kind="placement", model="myga", prec="f64", book="100000", n=100000, workers=8,
                form="loop", ladder=list(JAX_LADDER) if plat == "jax" else None)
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
                last = {}
                if os.path.isfile(path):
                    for ln in open(path):
                        try:
                            r = json.loads(ln)
                        except ValueError:
                            continue
                        last[jkey(r["_key"])] = r          # the latest record of a key counts (--forget)
                cache[path] = {k for k, r in last.items()
                               if (r.get("ok") or r.get("timeout")) and not r.get("forgotten")}
            t["done"] = jkey(key) in cache[path]


def apply_cuts(P, a):
    """Cut in the fixed order until the full plan fits the budget. Returns the cuts made."""
    made = []
    if a.stage != "full" or a.no_cuts:
        return made
    for tag, what in CUTS:
        if total_min(P, [c for c, _ in made]) <= a.budget:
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
    return [(p, (lambda q: lambda t: t["part"] == q)(p)) for p in ("recursive", "asset", "loop", "gpu", "check-cpu",
                                                                  "precision", "extra", "calibration")]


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
        txt += "\nCut to fit the budget: " + "; ".join(w for _, w in cuts) + "\n"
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
KIT_FAST_BUILD_S = 5.0    # a recursive clean build this short is flagged (the cloud's took 24-150 s; a failed
                          # import exits in 1-2 s)
KIT_LOG_TAIL = 25         # lines of a failed kit step's log in the record and the log


class Kit:
    def __init__(self, a):
        self.kit, self.out = a.kit, a.kit_out
        self.src = os.path.join(self.out, "src")
        self.pybin = os.path.join(a.toolkit_python, "bin")

    def env(self, **kw):
        """The environment of every kit command: the toolkit Python environment's bin folder first on PATH, so the
        bare python3 of the kit and of the platforms' run.sh (Mojo: tools/frontend2.py, spec_from_results.py,
        prep.py) is Python 3.13 with numpy and pandas, as the cloud's python3. The bin folder of the environment,
        not a link to its python (a link has no pyvenv.cfg beside it and loses the environment's packages)."""
        e = dict(os.environ, **kw)
        if os.path.isfile(os.path.join(self.pybin, "python3")):
            e["PATH"] = self.pybin + os.pathsep + e.get("PATH", "")
            e["VIRTUAL_ENV"] = os.path.dirname(self.pybin)
        return e

    def python_info(self, plat):
        """python3 as a platform's run.sh finds it under the kit's environment (in its folder): path, version,
        numpy and pandas versions; and whether run.sh changes PATH itself."""
        pd = os.path.join(self.src, "pilot", plat)
        code = ("import sys, json\nr = {'python3': sys.executable, 'version': sys.version.split()[0]}\n"
                "for m in ('numpy', 'pandas'):\n    try:\n        r[m] = __import__(m).__version__\n"
                "    except Exception as x:\n        r[m] = 'missing: ' + type(x).__name__\nprint(json.dumps(r))")
        try:
            p = subprocess.run(["bash", "-c", 'printf "%s\\n" "$(command -v python3)"; python3 -c "$1"', "_", code],
                               capture_output=True, text=True, env=self.env(), timeout=60,
                               cwd=pd if os.path.isdir(pd) else None)
            ln = p.stdout.strip().splitlines()
            r = json.loads(ln[-1]) if p.returncode == 0 and ln else {"error": (p.stdout + p.stderr)[-300:]}
            r["resolved"] = ln[0] if ln else None
        except Exception as x:
            r = {"error": f"{type(x).__name__}: {x}"}
        rs = os.path.join(pd, "run.sh")
        r["run_sh_sets_path"] = os.path.isfile(rs) and any(
            re.search(r"(^|[\s;])(export\s+)?PATH=", ln) and not ln.lstrip().startswith("#")
            for ln in open(rs, errors="replace"))
        r["toolkit_python_first"] = os.path.isfile(os.path.join(self.pybin, "python3"))
        return r

    def status(self, plat, since=None):
        """A platform's recursive set-up, builds and native preps from the kit's per-step exit codes (steps.tsv,
        the last row of each step): run_all.sh itself exits 0 whatever fails ("never stops"), so its exit code says
        nothing. A failed step carries the last lines of its log; a clean build under KIT_FAST_BUILD_S is flagged;
        a row older than `since` (epoch seconds) was made by an earlier run in the same kit folder (the kit skips a
        step that succeeded before)."""
        rows, f = {}, os.path.join(self.out, "steps.tsv")
        if os.path.isfile(f):
            for ln in open(f).read().splitlines()[1:]:
                x = ln.split("\t")
                if len(x) >= 6 and x[1] == plat and (x[2] == "setup_main" or x[2].startswith(("build_", "prep_"))):
                    rows[x[2]] = x
        steps, failed, fast = [], [], []
        need = ["setup_main"] + [f"build_{m}" for m in ("myga", "unseen", "va")]
        for nm in need + sorted(k for k in rows if k.startswith("prep_")):
            x = rows.get(nm)
            if x is None:
                st = {"step": nm, "ok": False, "exit": None, "error": "no row in the kit's steps.tsv (not run)"}
            else:
                try:
                    t = calendar.timegm(time.strptime(x[0], "%Y-%m-%dT%H:%M:%SZ"))
                except ValueError:
                    t = None
                st = {"step": nm, "ok": x[3] == "0", "exit": int(x[3]), "seconds": float(x[4]), "log": x[5],
                      "time": x[0], "earlier_run": bool(since and t and t < since - 5)}
                if not st["ok"]:
                    try:
                        st["log_tail"] = open(os.path.join(self.out, x[5]), errors="replace").read().splitlines()[
                            -KIT_LOG_TAIL:]
                    except OSError as e:
                        st["log_tail"] = [f"log not readable: {e}"]
                if nm.startswith("build_") and st["ok"] and st["seconds"] < KIT_FAST_BUILD_S:
                    st["fast"] = True
                    fast.append(f"{nm} {st['seconds']:.1f} s")
            steps.append(st)
            if not st["ok"]:
                failed.append(st)
        return {"ok": not failed, "steps": steps, "failed": [x["step"] for x in failed],
                "fast_builds": fast, "failed_detail": failed}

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
        env = self.env(ONLY=plat, PHASES=phases, ROUNDS="1")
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
                mj = json.load(open(j))
                r[key] = mj.get("maxrss_largest_child_mb")
                if nm == "clean" and mj.get("user_s") is not None:
                    r["clean_build_user_s"], r["clean_build_sys_s"] = mj.get("user_s"), mj.get("sys_s")
        v = os.path.join(d, "verify_check.txt")
        if os.path.isfile(v):
            r["rebuild_verified"] = "check_rc=0" in open(v).read()
        return r

    def run(self, plat, kmodel, book, w, d, timeout, pin=True, keep=None):
        """One timed case as the kit's run_case does it (1 worker pinned to core 3 unless pin=False); returns the
        kit's timing file, the check, CPU and memory of the process tree. keep: a folder to copy the outputs to."""
        shutil.rmtree(d, ignore_errors=True)
        os.makedirs(d)
        pd = os.path.join(self.src, "pilot", plat)
        inp = os.path.join(self.src, "pilot-package", KIT_INPUTS[kmodel])
        o = os.path.join(d, "out")
        args = f"{inp} {o}" if kmodel == "asset" else f"{inp} {o} {book} {w}"
        pinned = pin and w == 1 and bool(shutil.which("taskset"))
        cmd = f"{'taskset -c 3 ' if pinned else ''}./run.sh {kmodel} {args}"
        mj = os.path.join(d, "run.measure.json")
        t0 = time.perf_counter()
        p = run_group([sys.executable, os.path.join(self.kit, "lib", "measure.py"), "--interval", "0.02", "--json",
                       mj, "--log", os.path.join(d, "run.log"), "--cwd", pd, "--", "bash", "-c", cmd], self.env(),
                      None, timeout)
        if isinstance(p, dict):
            return p
        rc = p.returncode
        r = {"command": cmd.replace(self.src, "SRC"), "wall_s": time.perf_counter() - t0, "exit": rc,
             "exit_code": rc, "start": p.start, "end": p.end, "rusage": p.rusage, "pinned": pinned,
             "placement": "core 3 (taskset), as the kit" if pinned else "left to the operating system"}
        if os.path.isfile(mj):
            m = json.load(open(mj))
            r["peak_rss_mb_measured"] = m.get("maxrss_largest_child_mb")
            r["exit"] = r["exit_code"] = m.get("returncode", rc)
            r["rusage"] = dict(p.rusage, user_s=m.get("user_s", p.rusage["user_s"]),
                               sys_s=m.get("sys_s", p.rusage["sys_s"]))
        try:
            r["stderr_tail40"] = "\n".join(open(os.path.join(d, "run.log"), errors="replace").read().splitlines()[-40:])
        except OSError:
            pass
        tj = sorted(glob.glob(os.path.join(o, "timing_*.json")))
        if tj:
            t = json.load(open(tj[0]))
            r["timing_raw"] = t
            r.update({k: t.get(k) for k in ("load_inputs_s", "first_run_s", "warm_run_s", "process_s",
                                            "peak_rss_mb", "variant", "workers_kind", "warm_median_s", "warm_runs_s")})
        ck = subprocess.run(["bash", "-c", 'source "$1"; shift; check_run "$@"', "_",
                             os.path.join(self.kit, "lib", "platforms.sh"), kmodel, book if book else "-", o],
                            capture_output=True, text=True, env=self.env(SRC=self.src))
        r["check"] = {"pass": ck.returncode == 0, "lines": (ck.stdout + ck.stderr).strip().splitlines()[-8:]}
        r["ok"] = r["exit"] == 0
        if not r["ok"]:
            r["error"] = f"exit {r['exit']}: " + open(os.path.join(d, "run.log"), errors="replace").read()[-800:]
        if keep:
            os.makedirs(keep, exist_ok=True)
            for f in glob.glob(os.path.join(o, "*")):
                if os.path.isfile(f):
                    shutil.copy(f, keep)
        for f in glob.glob(os.path.join(o, "*.bin")):
            os.remove(f)
        return r


# ----------------------------------------------------------------------------------------------- running
class Runner:
    def __init__(self, a, rates, sampler=None):
        self.a, self.rates = a, rates
        self.kit = Kit(a)
        self.shim = toolkit_shim(a.out, a.models_dir)
        self.results, self.ctx = {}, {}
        self.runlog = D.RunLog(a.out)
        self.sampler = sampler
        self.commits = assembled_commits()
        self.commits.update({p: f"toolkit eval/harmonised {KIT_REF[:8]}" for p in ("incumbent",)})
        self.drift_path = os.path.join(a.out, "drift.json")
        self.drift = json.load(open(self.drift_path)) if os.path.isfile(self.drift_path) else {}

    # ------------------------------------------------------------------ build stamps
    def _stamps(self, spec):
        f = os.path.join(self.a.out, spec.replace(":", "-"), "stamps.json")
        return f, (json.load(open(f)) if os.path.isfile(f) else {})

    def stamp_now(self, spec, m):
        return {"schedule_sha256": sha_file(os.path.join(BACK, "schedule", f"{m}.json")),
                "commit": self.commits.get(spec.split(":")[0])}

    def stamp_put(self, spec, k, m, prec):
        f, S = self._stamps(spec)
        S[f"{k} {m} {prec}"] = dict(self.stamp_now(spec, m), time=D.now_iso())
        json.dump(S, open(f, "w"), indent=1)

    def stamp_ok(self, spec, k, m, prec):
        """A run uses a build only if the build was made here from the same schedule file and back-end commit."""
        _, S = self._stamps(spec)
        st = S.get(f"{k} {m} {prec}")
        if st is None:
            return False, f"no stamp for {k} {m} {prec} in this folder (built elsewhere or not at all)"
        now = self.stamp_now(spec, m)
        diff = [f"{x} {st.get(x)} -> {now[x]}" for x in now if st.get(x) != now[x]]
        return (not diff), ("build stamp differs: " + "; ".join(diff)) if diff else ""

    # ------------------------------------------------------------------ drift calibration
    def calibrate(self, label, gpu=False, prec="f32"):
        """The fixed calibration command (cpp, MYGA): loop f64 timing book on 1 worker, or GPU at 100,000 in f32 or
        (laptop fix 8) f64. Returns the best seconds, or None."""
        spec = "cpp"
        out = os.path.join(self.a.out, "calibration")
        env = self.env_of(spec, "myga")
        args = (["gpu-run", "myga", "100000", prec, os.path.join(out, "gpu" if prec == "f32" else "gpu-f64")] if gpu else
                ["loop-run", "myga", "timing", 1, "f64", os.path.join(out, "loop")])
        t = {"part": "gpu" if gpu else "loop", "form": "gpu" if gpu else "loop", "model": "myga",
             "book": args[2], "n": book_n(sched("myga"), args[2]), "workers": 1, "prec": args[-2], "kind": "calibration"}
        pre = self.pre(t["part"])
        r = call(spec, None, args, self.a.timeout, dict(env, PILOT_REPS="3"))
        self.post(self.ctx_of(spec, t, kind="calibration", calibration=label), r, dict(env, PILOT_REPS="3"), pre)
        key = f"gpu cpp myga 100000 {prec}" if gpu else "cpu cpp myga timing x1 f64"
        self.drift.setdefault(key, []).append({"when": label, "time": D.now_iso(), "ok": bool(r.get("ok")),
                                               "best_s": r.get("best_s"), "flags": r.get("flags")})
        json.dump(self.drift, open(self.drift_path, "w"), indent=1)
        S = [x["best_s"] for x in self.drift[key] if isinstance(x.get("best_s"), (int, float))]
        log(f"calibration {key} ({label}): " + (f"{r['best_s']:.4f} s" if r.get("ok") else "ERROR " +
                                                str(r.get("error"))[:200]) +
            (f"; series {min(S):.4f} to {max(S):.4f} s ({(max(S) - min(S)) / min(S) * 100:.1f}%)" if len(S) > 1 else ""))
        return (r.get("best_s") if r.get("ok") else None), (S[0] if S else None)

    # ------------------------------------------------------------------ asset step
    def asset(self, spec, t, res):
        """The asset step: 3 separate processes, each a first run and the entry's warm runs (25 at cac62ffa), 1
        worker, placement left to the operating system. Six platforms through the kit, cpp through its asset_step."""
        a = self.a
        plat = spec.split(":")[0]
        name = spec.replace(":", "-")
        J = self.context(spec)[1]["JR"]
        keep = os.path.join(a.out, name, "asset-out")
        procs, build = [], None
        inp = os.path.join(self.kit.src, "pilot-package", "inputs")
        if plat in REC_PLATFORMS:
            if self.kit.ready():
                res["asset_summary"] = {"status": D.nm(self.kit.ready())}
                return
            for i in range(3):
                key = json.dumps(["asset", i])
                r = J.get(key)
                if r is None:
                    pre = self.pre("asset")
                    r = self.kit.run(plat, "asset", None, 1, os.path.join(a.kit_out, "laptop", plat, f"asset_{i}"),
                                     a.timeout, pin=False, keep=keep if i == 0 else None)
                    r.update({"part": "asset", "model": "asset", "process": i})
                    W = r.get("warm_runs_s") if isinstance(r.get("warm_runs_s"), list) else \
                        ([r["warm_run_s"]] if r.get("warm_run_s") else [])
                    r["runs_s"], r["warmup_s"], r["best_s"] = W, r.get("first_run_s"), r.get("warm_run_s")
                    self.post(self.ctx_of(spec, t, form="asset", kind="run", process=i), r, {}, pre, None,
                              r.get("command"))
                    J.put(key, r)
                procs.append(r)
        elif plat == "cpp":
            ad = os.path.join(BACK, "cpp", "asset")
            if not os.path.isfile(os.path.join(ad, "build.sh")):
                res["asset_summary"] = {"status": D.nm(f"no backends/cpp/asset in the assembled cpp "
                                                       f"({self.commits.get('cpp')}); it arrives with the next assemble")}
                return
            inp = os.path.normpath(os.path.join(ROOT, "..", "round2", "pilot-inputs"))   # build.sh's default (its
            #                                                                             checker is there)
            key = json.dumps(["asset-build"])
            build = J.get(key)
            if build is None:
                pre = self.pre("asset")
                t0 = time.perf_counter()
                lp = os.path.join(a.out, name, "logs", "asset-build.log")
                p = run_group(["bash", os.path.join(ad, "build.sh"), inp, os.path.join(a.out, name, "asset-build-out")],
                              None, ad, a.timeout, lp)
                build = p if isinstance(p, dict) else {
                    "ok": p.returncode == 0, "exit_code": p.returncode, "start": p.start, "end": p.end,
                    "rusage": p.rusage, "stderr_tail40": "\n".join(p.stderr.splitlines()[-40:])}
                build.update({"wall_s": time.perf_counter() - t0, "log": os.path.relpath(lp, a.out),
                              "note": "build.sh compiles, runs once and checks: its wall time includes one run",
                              "flags_used": next((ln.split("=", 1)[1].strip().strip('"') for ln in
                                                  open(os.path.join(ad, "build.sh")) if ln.startswith("FLAGS=")), None)})
                self.post(self.ctx_of(spec, t, form="asset", kind="build"), build, {}, pre)
                J.put(key, build)
            for i in range(3):
                key = json.dumps(["asset", i])
                r = J.get(key)
                if r is None:
                    o = os.path.join(a.out, name, "asset-run", str(i))
                    shutil.rmtree(o, ignore_errors=True)
                    os.makedirs(o)
                    pre = self.pre("asset")
                    t0 = time.perf_counter()
                    p = run_group([os.path.join(ad, "asset_step"), inp, o], None, ad, a.timeout)
                    r = p if isinstance(p, dict) else {"ok": p.returncode == 0, "exit_code": p.returncode,
                                                       "start": p.start, "end": p.end, "rusage": p.rusage,
                                                       "stderr_tail40": "\n".join(p.stderr.splitlines()[-40:])}
                    r.update({"wall_s": time.perf_counter() - t0, "part": "asset", "model": "asset", "process": i,
                              "placement": "left to the operating system", "pinned": False})
                    tj = os.path.join(o, "timing_asset.json")
                    if os.path.isfile(tj):
                        tt = json.load(open(tj))
                        r["timing_raw"] = tt
                        r.update({k: tt.get(k) for k in ("load_inputs_s", "first_run_s", "warm_run_s", "process_s",
                                                         "peak_rss_mb", "warm_median_s", "warm_runs_s")})
                    ck = subprocess.run([sys.executable, os.path.join(inp, "check_outputs.py"), "asset", o, inp],
                                        capture_output=True, text=True)
                    r["check"] = {"pass": ck.returncode == 0, "lines": (ck.stdout + ck.stderr).strip().splitlines()[-8:]}
                    W = r.get("warm_runs_s") if isinstance(r.get("warm_runs_s"), list) else \
                        ([r["warm_run_s"]] if r.get("warm_run_s") else [])
                    r["runs_s"], r["warmup_s"], r["best_s"] = W, r.get("first_run_s"), r.get("warm_run_s")
                    if i == 0:
                        os.makedirs(keep, exist_ok=True)
                        for f in glob.glob(os.path.join(o, "*")):
                            shutil.copy(f, keep)
                    self.post(self.ctx_of(spec, t, form="asset", kind="run", process=i), r, {}, pre)
                    J.put(key, r)
                procs.append(r)
        else:
            res["asset_summary"] = {"status": "not implemented"}
            return
        res["asset"] = procs
        res["asset_build"] = build
        res["asset_summary"] = asset_summary(procs, build)
        sm = res["asset_summary"]
        log(f"{name} asset: first {fmt(sm.get('first_median_s'), '{:.4f}')} s, warm min "
            f"{fmt(sm.get('warm_min_s'), '{:.4f}')} / median {fmt(sm.get('warm_median_s'), '{:.4f}')} s over "
            f"{sm.get('warm_runs')} warm runs, checks {sm.get('checks')}" + (f"; flags {sm['flags']}" if sm.get("flags")
                                                                              else ""))

    # ------------------------------------------------------------------ worker placement
    def placement(self, spec, t, res, do):
        """MYGA 100,000 f64 on 8 workers with the back end's default placement and with the alternative (one worker
        per physical core, or its opposite); the faster is used for this platform's 8- and 16-worker loop cells."""
        a = self.a
        plat = spec.split(":")[0]
        name = spec.replace(":", "-")
        c = self.context(spec)[1]
        resolve_ladder(t, self.rates)
        m, b, w = t["model"], t["book"], t["workers"]
        env = self.env_of(spec, m)
        if not self.stamp_ok(spec, "loop-build", m, "f64")[0]:
            res["placement"] = {"status": D.nm("no valid MYGA f64 loop build")}
            return
        alt = PLACEMENT_ALT[plat]
        lab = " ".join(f"{k}={v}" for k, v in alt.items())
        out = {}
        for which, e in (("default", {}), ("alternative", alt)):
            o = os.path.join(a.out, name, "tmp", m, f"placement-{which}")
            ps, _ = self.rates.pass_s(dict(t, part="loop", prec="f64"))
            reps = 3 if (ps is None or ps < REPS3_S) else 1
            _, r = do(["loop-run", m, b, w, "f64", o], "placement-run", dict(env, PILOT_REPS=str(reps), **e),
                      {"part": "loop", "model": m, "book": b, "workers": w, "precision": "f64", "n": t["n"],
                       "extra": f"placement {which}" + (f" ({lab})" if e else ""), "reps": reps}, t, pred=ps,
                      tag=which)
            out[which] = r.get("best_s") if r.get("ok") else None
        d, x = out["default"], out["alternative"]
        choice = "alternative" if (isinstance(x, (int, float)) and (d is None or x < d)) else "default"
        c["placement_env"] = alt if choice == "alternative" else {}
        res["placement"] = {"book": b, "workers": w, "default_s": d, "alternative_s": x, "alternative": lab,
                            "chosen": choice, "chosen_env": c["placement_env"]}
        log(f"{name} placement, MYGA {b} x{w} f64: default {fmt(d, '{:.4f}')} s, {lab} {fmt(x, '{:.4f}')} s; "
            f"using the {choice} for the 8- and 16-worker loop cells")

    # ------------------------------------------------------------------ labelled extras
    def extra(self, spec, t, res, do):
        """A labelled extra (not in the main tables): build with the switch, run, then rebuild the default."""
        a = self.a
        m, form, prec, book, w = t["model"], t["form"], t["prec"], t["book"], t["workers"]
        lab = " ".join(f"{k}={v}" for k, v in t["env"].items())
        env = self.env_of(spec, m)
        envx = dict(env, **t["env"])
        s = sched(m)
        nested = "levels" in s
        bk = "loop-build" if form == "loop" else "gpu-build"
        if t.get("run_only"):            # the switch acts at run time only: no extra build, no restore
            rb = {"ok": True}
        else:
            _, rb = do([bk, m, prec], "extra-build", envx, {"model": m, "precision": prec, "extra": lab}, t,
                   logname=f"extra-{bk}-{m}-{prec}", tag=lab)
        if rb.get("ok"):
            o = os.path.join(a.out, spec.replace(":", "-"), "tmp", m, f"extra-{form}-{prec}")
            o = os.path.join(o, book) if nested else o
            args = (["loop-run", m, book, w, prec, o] if form == "loop" else ["gpu-run", m, book, prec, o])
            ps, _ = self.rates.pass_s(t)
            reps = 3 if (ps is None or ps < REPS3_S) else 1
            k2, r = do(args, "extra-run", dict(envx, PILOT_REPS=str(reps)),
                       {"part": form, "model": m, "book": book, "workers": w, "precision": prec, "n": t["n"],
                        "extra": lab, "reps": reps}, t, pred=ps, tag=lab)
            if r.get("ok") and "check" not in r:
                r["check"] = verify_dv01(s, book, o, prec) if nested else verify(s, refs_of(m), book, o, prec)
            res.setdefault("extras", []).append(r)
            log(f"{spec} extra {lab}: {m} {form} {book} x{w} {prec}: " + _line(r, gpu=form == "gpu"))
        else:
            res.setdefault("extras", []).append(dict(rb, model=m, part=form, book=book, workers=w, precision=prec,
                                                     extra=lab))
        if not t.get("run_only"):
            do([bk, m, prec], "extra-restore", env, {"model": m, "precision": prec, "extra": "restore"}, t,
               logname=f"extra-restore-{bk}-{m}-{prec}", tag=lab)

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
        t0, since = time.perf_counter(), time.time()
        with cf.ThreadPoolExecutor(len(todo)) as ex:
            futs = {ex.submit(self.kit.phases, sp.split(":")[0], "setup build prep", 3600, True): sp for sp in todo}
            for f in cf.as_completed(futs):
                sp = futs[f]
                rc, sec, err = f.result()
                r = self.kit_result("kit-build", sp.split(":")[0], rc, sec, err, since)
                r["concurrent"] = True
                self.context(sp)[1]["JR"].put(json.dumps(["kit-build"]), r)
                self.log_kit(sp, r, "recursive builds", "(concurrent)")
        log(f"recursive builds, all at once: {(time.perf_counter() - t0) / 60:.1f} min wall")

    def kit_result(self, kind, plat, rc, sec, err, since):
        """The record of a kit call: ok only if run_all.sh finished in time AND every step it owns exited 0 in the
        kit's steps.tsv (kit-build: setup_main, build_*, prep_*; kit-rebuild: incremental, verify)."""
        r = {"kind": kind, "wall_s": sec, "kit_exit": rc, "kit_output_tail": err[-600:] if err else None}
        if kind == "kit-build":
            st = self.kit.status(plat, since)
            r.update(steps=st["steps"], failed_steps=st["failed"], fast_builds=st["fast_builds"])
            ok = st["ok"]
            errs = [f"{x['step']} exit {x['exit']}" + (f" ({x['error']})" if x.get("error") else "") +
                    (": " + " | ".join(x.get("log_tail", [])[-6:]) if x.get("log_tail") else "")
                    for x in st["failed_detail"]]
        else:
            rows = [(k, v) for k, v in self.kit.steps(plat).items() if k[0] in ("incremental", "verify")]
            bad = [f"{k[0]} {v[2]} exit {v[0]}" for k, v in rows if v[0] != 0]
            ok, errs = bool(rows) and not bad, bad or ([] if rows else ["no incremental/verify row in steps.tsv"])
        if rc is None:
            ok, errs = False, [f"kit run_all.sh: {err}"] + errs
        r["ok"], r["error"] = ok, None if ok else "; ".join(errs)
        return r

    def log_kit(self, sp, r, what, note=""):
        log(f"{sp} {what}: {'ok' if r['ok'] else 'FAILED'} after {r['wall_s']:.0f} s {note}".rstrip()
            + (f"; failed steps: {', '.join(r.get('failed_steps') or [])}" if r.get("failed_steps") else ""))
        for x in r.get("steps") or []:
            if not x["ok"]:
                log(f"  {sp} {x['step']}: exit {x.get('exit')}" + (f", {x['seconds']:.1f} s, log {x['log']}"
                                                                    if x.get("log") else f": {x.get('error')}"))
                for ln in x.get("log_tail") or []:
                    log(f"  | {D.scrub(ln)}")
        if r.get("fast_builds"):
            log(f"  {sp} WARNING: clean build(s) finished in under {KIT_FAST_BUILD_S:.0f} s (exit 0, but check they "
                f"built anything): {', '.join(r['fast_builds'])}")
        if any(x.get("earlier_run") for x in r.get("steps") or []):
            log(f"  {sp} note: steps from an earlier run in the kit folder (the kit skips a step that succeeded): " +
                ", ".join(x["step"] for x in r["steps"] if x.get("earlier_run")))

    # ------------------------------------------------------------------ bookkeeping
    def ctx_of(self, spec, t, **kw):
        plat = spec.split(":")[0]
        c = {"platform": plat, "route": spec.partition(":")[2] or None, "commit": self.commits.get(plat),
             "form": t.get("form") or t.get("part"), "model": t.get("model"), "book": t.get("book"),
             "policies": t.get("n"), "workers": t.get("workers"), "precision": t.get("prec"),
             "phase": t.get("phase"), "kind": t.get("kind")}
        c.update(kw)
        return c

    def pre(self, form):
        """Machine state before a command: the 1-minute load, and other GPU processes before a GPU command."""
        st = {"load1_before": D.load1(), "t0": time.time()}
        if form == "gpu" and not self.a.cpu_only:
            st["other_gpu_processes"] = D.other_gpu_processes()
            st["gpu_mem_baseline_mb"] = self.sampler.baseline_gpu_mem() if self.sampler else None
        return st

    def post(self, ctx, r, env, pre, pred=None, cmd=None):
        """Write the command's runs.jsonl record; derive GPU memory and power from the sampler where needed."""
        sample = dict(self.sampler.summary(pre["t0"], time.time())) if self.sampler else \
            {"note": D.nm("no sampler")}
        sample["load1_before"] = pre.get("load1_before")
        flags = []
        if isinstance(pre.get("load1_before"), (int, float)) and pre["load1_before"] > 1.0:
            flags.append("disturbed")
        if pre.get("other_gpu_processes"):
            flags.append("disturbed")
            sample["other_gpu_processes"] = pre["other_gpu_processes"]
        if ctx.get("form") == "gpu" and sample.get("gpu_mem_mb"):
            base = pre.get("gpu_mem_baseline_mb")
            if base is not None:
                r["peak_gpu_mb_sampler"] = round(sample["gpu_mem_mb"]["max"] - base, 1)
                r["peak_gpu_mb_sampler_note"] = "the sampler's maximum over the command minus the baseline before it"
            if sample.get("gpu_power_w"):
                r["gpu_power_mean_w"] = sample["gpu_power_w"]["mean"]
        if ctx.get("kind") in ("run", "extra-run") and ctx.get("form") in ("loop", "gpu"):
            import re as _re
            keys = [k for k in r if _re.search(r"(^|_)(built|rebuilt|build_s|rebuild)", k)]
            lines = [ln for ln in (r.get("stderr_tail40") or "").splitlines()
                     if _re.search(r"\b(Compiling|Building|Built target|rebuilding|Rebuilding)\b", ln)]
            if keys or lines:
                flags.append("implicit build")
                r["implicit_build_evidence"] = (keys + lines)[:5]
        r["flags"] = sorted(set(flags))
        r["machine"] = sample
        self.runlog.write(D.run_record(ctx, r, cmd or r.get("command_line"), env, pred, r["flags"], sample))

    def skipped(self, spec, t, res, why):
        res["skipped"].append({"part": t.get("part"), "model": t.get("model"), "book": t.get("book"),
                               "workers": t.get("workers"), "precision": t.get("prec"), "skipped": why})
        self.runlog.write(dict(self.ctx_of(spec, t), status="skipped", skip_reason=why))

    def platform(self, spec, T):
        a = self.a
        plat, _, route = spec.partition(":")
        name = spec.replace(":", "-")
        out = os.path.join(a.out, name)
        res, c = self.context(spec)
        J, JR = c["J"], c["JR"]
        part_t0, cur_part = time.perf_counter(), None
        t_plat = part_t0

        def part_done(p):                # elapsed per part, summed over the models (parts alternate per model)
            if p is None:
                return
            x = res["part_minutes"].setdefault(p, {"elapsed": 0.0,
                                                   "predicted": sum(t["pred_s"] for t in T if t["part"] == p) / 60})
            x["elapsed"] += (time.perf_counter() - part_t0) / 60

        def do(args, kind, env, extra, t, timeout=None, pred=None, logname=None, tag=None):
            key = json.dumps([kind] + [str(x) for x in args] + ([tag] if tag else []))
            r = J.get(key)
            if r is not None:
                r = dict(r); r["resumed"] = True
                return key, r
            pre = self.pre(t.get("part"))
            lp = os.path.join(out, "logs", logname + ".log") if logname else None
            t_start = time.time()
            r = call(plat, route, args, timeout or a.timeout, env, log_path=lp)
            r.update(extra)
            if kind in ("build", "rebuild", "extra-build"):
                r["artefacts"] = D.build_artefacts(os.path.join(BACK, plat), t_start)
                r["log"] = os.path.relpath(lp, a.out) if lp else None
            self.post(self.ctx_of(spec, t, kind=kind, extra=extra.get("extra")), r,
                      dict(env, **({"PILOT_GPU_ROUTE": route} if route else {})), pre, pred)
            J.put(key, r)
            return key, r

        kit_err = self.kit.ready() if any(t["part"] == "recursive" for t in T) else None
        for t in T:
            if t["part"] != cur_part:
                part_done(cur_part)
                cur_part, part_t0 = t["part"], time.perf_counter()
            m, k = t.get("model"), t["kind"]
            if k == "asset3":
                self.asset(spec, t, res)
                continue
            if k == "extra":
                self.extra(spec, t, res, do)
                continue
            if k == "placement":
                self.placement(spec, t, res, do)
                continue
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
                        since = time.time()
                        rc, sec, err = self.kit.phases(plat, ph, timeout=int(max(1800, 4 * t["pred_s"])))
                        r = self.kit_result(k, plat, rc, sec, err, since)
                        JR.put(key, r)
                        self.log_kit(name, r, f"recursive {k}")
                    if not r.get("ok"):
                        res["recursive_error"] = r.get("error")
                    if k == "kit-build":
                        res["pgo"] = self.kit.pgo(plat)
                        log(f"{name} {res['pgo']['text']}")
                        if res["pgo"].get("fail"):
                            r = dict(r, ok=False, error=res["pgo"]["text"])
                            res["recursive_error"] = res["pgo"]["text"]
                    new_builds = not any(x.get("clean_build_s") for x in res["recursive_builds"])
                    for mm in ("myga", "ulsg", "va"):
                        b = self.kit.builds(plat, mm)
                        b.update({"model": mm, "concurrent": bool(r.get("concurrent"))})
                        res["recursive_builds"] = [x for x in res["recursive_builds"] if x["model"] != mm] + [b]
                        km = KIT_MODEL[mm]
                        own = [x for x in r.get("steps") or [] if x["step"] in (f"build_{km}", f"prep_{km}",
                                                                                 "setup_main")]
                        bad = [x for x in own if not x["ok"]]
                        b["ok"] = bool(b.get("clean_build_ok")) and not bad
                        b["fast_build"] = any(x.get("fast") for x in own)
                        if bad:
                            b["error"] = "; ".join(f"{x['step']} exit {x.get('exit')}" for x in bad)
                            b["log_tail"] = next((x["log_tail"] for x in bad if x.get("log_tail")), None)
                        if new_builds and not r.get("resumed"):
                            self.runlog.write(dict(self.ctx_of(spec, t, form="recursive", model=mm,
                                                               kind="recursive-build"), status="ok" if b[
                                "ok"] else "failed", error=b.get("error"), log_tail=b.get("log_tail"),
                                fast_build=b["fast_build"], wall_s=b.get("clean_build_s"),
                                peak_rss_mb=b.get("clean_build_peak_mb"), prep_s=b.get("prep_s"),
                                user_s=b.get("clean_build_user_s"), sys_s=b.get("clean_build_sys_s"),
                                note="built by the kit, all six platforms at once (wall time: information only)",
                                log=f"kit: builds/{plat}/{KIT_MODEL[mm]}/clean.log"))
                    kd = os.path.join(self.kit.out, "builds", plat)
                    if os.path.isdir(kd):
                        for f in glob.glob(os.path.join(kd, "*", "*.log")):
                            dst = os.path.join(out, "logs", "kit", os.path.relpath(f, kd))
                            os.makedirs(os.path.dirname(dst), exist_ok=True)
                            open(dst, "w").write(D.scrub(open(f, errors="replace").read()))
                    log(f"{name} recursive {k} ({ph}): {'ok' if r.get('ok') else 'ERROR ' + str(r.get('error'))[-300:]}"
                        f", {r.get('wall_s', 0):.0f} s; " + "; ".join(
                            f"{b['model']} clean {fmt(b.get('clean_build_s'), '{:.1f}')} s" for b in res["recursive_builds"]))
                    continue
                kmodel = "asset" if k == "asset" else KIT_MODEL[m]
                book, w = t.get("book"), t.get("workers", 1)
                key = json.dumps(["rec", kmodel, book or "-", w])
                r = JR.get(key)
                if r is None:
                    ps, _ = self.rates.pass_s(t) if t.get("n") else (None, None)
                    if ps is not None and ps > SKIP_S:
                        self.skipped(spec, t, res, f"predicted {ps:.0f} s")
                        log(f"{name} recursive {m} {book} x{w}: skipped: predicted {ps:.0f} s")
                        continue
                    lab = f"{kmodel}" + (f"_{book}_{w}" if book else "")
                    pre = self.pre("recursive")
                    keep = os.path.join(out, "recursive-out", m) if book == "shipped" else None
                    r = self.kit.run(plat, kmodel, book, w, os.path.join(a.kit_out, "laptop", plat, lab), a.timeout,
                                     keep=keep)
                    r.update({"part": "recursive", "model": m, "book": book, "workers": w, "n": t.get("n") or 0,
                              "predicted_pass_s": ps})
                    W = r.get("warm_runs_s") if isinstance(r.get("warm_runs_s"), list) else \
                        ([r["warm_run_s"]] if r.get("warm_run_s") else [])
                    r["runs_s"], r["warmup_s"], r["best_s"] = W, r.get("first_run_s"), r.get("warm_run_s")
                    if r.get("process_s") and r.get("first_run_s") and r.get("warm_run_s"):
                        nw = len(W) if len(W) > 1 else 3
                        r["startup_s"] = r["process_s"] - r["first_run_s"] - (sum(W) if len(W) > 1 else
                                                                               3 * r["warm_run_s"])
                        r["startup_note"] = ("process_s minus the first and every warm pass" if len(W) > 1 else
                                             f"process_s minus the first pass and {nw} x the best warm pass "
                                             "(the kit reports the best warm pass only)")
                    self.post(self.ctx_of(spec, t, form="recursive", kind="run"), r, {}, pre, ps, r.get("command"))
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
            env = self.env_of(spec, m)
            dd = os.path.join(out, "data", m)
            tmpb = os.path.join(out, "tmp", m)
            if k == "data-prep":
                _, r = do(["data-prep", m, dd], "data-prep", env, {"model": m}, t, logname=f"data-prep-{m}")
                if r.get("ok") and "output_mb" not in r:
                    r["output_mb"] = D.du_mb(dd)
                res["data_prep"].append(r)
                log(f"{name} {m} data-prep: " + (f"ok, {r.get('prepare_s') or r.get('wall_s', 0):.3f} s" if r.get("ok")
                                                 else "ERROR " + str(r.get("error"))[:300]))
                if r.get("ok"):
                    env.update({"PILOT_DATA": dd, "PILOT_JAX_DATA": dd})
                continue
            if k in ("loop-build", "gpu-build"):
                _, r = do([k, m, t["prec"]], "build", env, {"model": m, "precision": t["prec"]}, t,
                          logname=f"{k}-{m}-{t['prec']}")
                res["builds"].append(r)
                t["_ok"] = bool(r.get("ok"))
                if r.get("ok") and not r.get("resumed"):
                    self.stamp_put(spec, k, m, t["prec"])
                log(f"{name} {m} {k} {t['prec']}: {'ok' if r.get('ok') else 'ERROR ' + str(r.get('error'))[:300]}")
                if r.get("ok") and (m, k, t["prec"]) in REBUILD_SAMPLE:   # once more, nothing changed (one
                    #                                                          sample per platform and form)
                    _, r2 = do([k, m, t["prec"]], "rebuild", env, {"model": m, "precision": t["prec"],
                                                                     "rebuild_no_change": True}, t,
                               logname=f"{k}-{m}-{t['prec']}-again")
                    r["rebuild_no_change_s"] = r2.get("wall_s") if r2.get("ok") else None
                    res["rebuilds"] = res.get("rebuilds", []) + [r2]
                if r.get("ok") and k == "loop-build" and "PILOT_DATA" not in env:   # data layer built by loop-build
                    _, r = do(["data-prep", m, dd], "data-prep", env, {"model": m, "after": "loop-build"}, t,
                              logname=f"data-prep-{m}-after-build")
                    if r.get("ok") and "output_mb" not in r:
                        r["output_mb"] = D.du_mb(dd)
                    res["data_prep"].append(r)
                    log(f"{name} {m} data-prep after loop-build: " + ("ok" if r.get("ok") else
                                                                      "ERROR " + str(r.get("error"))[:300]))
                    if r.get("ok"):
                        env.update({"PILOT_DATA": dd, "PILOT_JAX_DATA": dd})
                continue
            if k == "gpu-check-cpu":
                _, r = do(["gpu-check-cpu", m, t["prec"]], "check-cpu", dict(env, PILOT_REPS="1"),
                          {"model": m, "precision": t["prec"]}, t, logname=f"gpu-check-cpu-{m}-{t['prec']}")
                res["checks_cpu"].append(r)
                bad = [c for c in (r.get("checks") or []) if c.get("ok") is False and not D.bit_check(c)]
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
                    self.skipped(spec, t, res, "its build failed")
                    continue
                resolve_ladder(t, self.rates)            # JAX's 8-worker cells: with the rates measured so far
                book, w, prec, form = t["book"], t["workers"], t["prec"], t["part"]
                okst, why = self.stamp_ok(spec, k.replace("run", "build"), m, prec)
                if not okst:
                    self.skipped(spec, t, res, f"refused: {why}")
                    log(f"{name} {m} {form} {book} x{w} {prec}: refused: {why}")
                    continue
                ps, src = self.rates.pass_s(dict(t, n=t["n"]))
                o = os.path.join(tmpb, f"{form}-{prec}", book) if nested else os.path.join(tmpb, f"{form}-{prec}")
                args = (["loop-run", m, book, w, prec, o] if k == "loop-run" else ["gpu-run", m, book, prec, o])
                key = json.dumps(["run"] + [str(x) for x in args])
                if J.get(key) is None and ps is not None and ps > SKIP_S:
                    self.skipped(spec, t, res, f"predicted {ps:.0f} s")
                    log(f"{name} {m} {form} {book} x{w} {prec}: skipped: predicted {ps:.0f} s ({src})")
                    continue
                reps = 3 if (ps is None or ps < REPS3_S) else 1
                if ps is None:
                    reps = 1
                penv = c.get("placement_env", {}) if (form == "loop" and w >= 8) else {}
                k2, r = do(args, "run", dict(env, PILOT_REPS=str(reps), **penv),
                           {"part": form, "model": m, "book": book, "workers": w, "precision": prec, "n": t["n"],
                            "predicted_pass_s": ps, "predicted_from": src, "reps": reps, "info": t.get("info")}, t,
                           pred=ps)
                if r.get("ok") and "check" not in r:
                    r["check"] = verify_dv01(s, book, o, prec) if nested else verify(s, refs_of(m), book, o, prec)
                    J.put(k2, r)
                if r.get("ok") and not t.get("info"):
                    self.rates.measure(plat, m, form, prec, w, t["n"], r.get("best_s"))
                res["cases"].append(r)
                log(f"{name} {m} {form} {book} x{w} {prec}: " + _line(r, gpu=form == "gpu") +
                    (f" [predicted {ps:.2f} s, {src}]" if ps is not None and not r.get("resumed") else "") +
                    (f" flags {r.get('flags')}" if r.get("flags") else ""))
                continue
            if k == "precision":
                precision_tests(name, m, s, a, tmpb, res)
                done = [x for x in T[:T.index(t) + 1]]
                log(f"{name} after {m}: {(time.perf_counter() - t_plat) / 60:.1f} min elapsed, "
                    f"{sum(x['pred_s'] for x in done) / 60:.1f} predicted to here, "
                    f"{sum(x['pred_s'] for x in T) / 60:.1f} for the platform")
        part_done(cur_part)
        if not getattr(self.a, "no_report", False):       # a partial rerun leaves the run's results.json alone
            with open(os.path.join(out, "results.json"), "w") as f:
                f.write(D.scrub(json.dumps(res, indent=1, default=str)))
        return res

    def env_of(self, spec, m):
        envs = self.context(spec)[1]["envs"]
        if m not in envs:
            a = self.a
            envs[m] = {"PILOT_MODELS": a.models_dir, "PILOT_MODELS_DIR": a.models_dir,
                       "PILOT_MODEL_DIR": os.path.join(a.models_dir, PRODUCTS[m]), "PILOT_JAX_TOOLKIT": self.shim}
            dd = os.path.join(a.out, spec.replace(":", "-"), "data", m)
            if os.path.isdir(dd) and os.listdir(dd):
                envs[m].update({"PILOT_DATA": dd, "PILOT_JAX_DATA": dd})
        return envs[m]


# Labelled extras (not in the main tables): (platform, switch, cells (model, form, prec, book, workers)).
MEMO_CELLS = [("myga", "loop", "f64", "timing", 1), ("dv01", "loop", "f64", "twins1050", 1),
              ("myga", "gpu", "f32", "100000", 1), ("dv01", "gpu", "f32", "twins1050", 1)]
EXTRAS = [("dotnet", {"PILOT_HOIST": "1"}, MEMO_CELLS, False), ("jax", {"PILOT_JAX_MEMO_ALL": "1"}, MEMO_CELLS, False),
          ("rust", {"RB_GPU_MATHS": "libm"}, [c for c in MEMO_CELLS if c[1] == "gpu"], False)]
# The GPU book's horizon order turned off (unsorted), per platform (final ids, coordinator). JAX's switch also acts on
# the CPU loop form, so for JAX it is set for the GPU run only (the build is left as it is).
GPU_ORDER_OFF = {"julia": {"PILOT_SORT": "0"}, "rust": {"RB_GPU_SORT": "0"}, "dotnet": {"PILOT_GPU_SORT": "0"},
                 "codon": {"PILOT_GPU_SORT": "0"}, "mojo": {"PILOT_GPU_SORT": "0"},
                 "cpp": {"PILOT_GPU_UNSORTED": "1"}, "jax": {"PILOT_JAX_SORT": "0"}}
EXTRAS += [(p, env, [("myga", "gpu", "f32", "1000000", 1)], p == "jax") for p, env in GPU_ORDER_OFF.items()]
# Mojo's GPU form with contraction on, the old behaviour (laptop fix 7): the cost of its contraction-off setting
EXTRAS += [("mojo", {"PILOT_GPU_CONTRACT": "fast"}, [("ulsg", "gpu", "f64", "1000000", 1),
                                                      ("ulsg", "gpu", "f32", "1000000", 1)], False)]
# Worker placement (one worker per physical core), the alternative to each back end's default, from its run.sh or
# REPORT: Julia and Mojo pin by default (PILOT_PIN=0 turns it off), Codon does not (PILOT_BIND_CORES=1 turns it on),
# JAX confines to W cores (PILOT_JAX_CPU_PIN=none removes it), C/C++: OMP_PLACES=cores, OMP_PROC_BIND=spread.
PLACEMENT_ALT = {"julia": {"PILOT_PIN": "0"}, "mojo": {"PILOT_PIN": "0"}, "codon": {"PILOT_BIND_CORES": "1"},
                 "cpp": {"OMP_PLACES": "cores", "OMP_PROC_BIND": "spread"}, "jax": {"PILOT_JAX_CPU_PIN": "none"}}


def extra_cells(plat, models, gpu):
    out = []
    for p, env, cells, run_only in EXTRAS:
        if p != plat:
            continue
        for m, form, prec, b, w in cells:
            if m in models and (gpu or form == "loop"):
                out.append(dict(model=m, form=form, prec=prec, book=b, n=book_n(sched(m), b), workers=w, env=env,
                                run_only=run_only))
    return out
CLEAN_PATHS = {p: ["build"] for p in LOOP_PLATFORMS}     # each back end's build and cache outputs (JAX's XLA cache
CLEAN_PATHS["dotnet"] += ["gen/Gen/bin", "gen/Gen/obj"]  # is under build/; Julia's depot holds registry packages
CLEAN_PATHS["cpp"] += ["asset/asset_step"]               # only, no pilot code)
CLEAN_PATHS["jax"] += ["__pycache__"]


def sha_file(p):
    import hashlib
    try:
        return hashlib.sha256(open(p, "rb").read()).hexdigest()[:16]
    except OSError:
        return None


def clean_start(a, P, specs):
    """Phase 1 starts from clean build folders (coordinator): for each loop/GPU platform whose builds are not all
    done in this folder, remove its build and cache outputs and this folder's journal, data and outputs of it, and
    record what was removed. A platform whose builds all finished here (a resumed run) is kept as it is: its
    builds' stamps are checked before every run instead."""
    removed = {}
    for spec in specs:
        plat = spec.split(":")[0]
        if plat not in LOOP_PLATFORMS:
            continue
        builds = [t for t in P[spec] if t["kind"] in ("loop-build", "gpu-build")]
        if not builds or all(t.get("done") for t in builds):      # no builds planned (a partial rerun): keep all
            continue
        name = spec.replace(":", "-")
        L = []
        if getattr(a, "no_report", False):
            # a partial rerun (laptop fixes): a clean build of the models rebuilt, from the back end's own build
            # folder of that model where it has one (else the whole build folder); the journal, stamps, data and
            # the other outputs stay
            for m in sorted({t["model"] for t in builds if not t.get("done")}):
                per = os.path.join(BACK, plat, "build", m)
                paths = [per] if os.path.isdir(per) else [os.path.join(BACK, plat, r) for r in CLEAN_PATHS.get(plat, [])]
                for pth in paths:
                    if os.path.lexists(pth):
                        L.append({"path": os.path.relpath(pth, os.path.dirname(BACK)), "mb": D.du_mb(pth)
                                  if os.path.isdir(pth) else round(os.path.getsize(pth) / 2**20, 2)})
                        shutil.rmtree(pth, ignore_errors=True) if os.path.isdir(pth) else os.remove(pth)
            removed[spec] = L
            continue
        for rel in CLEAN_PATHS.get(plat, []):
            pth = os.path.join(BACK, plat, rel)
            if os.path.lexists(pth):
                L.append({"path": f"backends/{plat}/{rel}", "mb": D.du_mb(pth) if os.path.isdir(pth) else
                          round(os.path.getsize(pth) / 2**20, 2)})
                shutil.rmtree(pth, ignore_errors=True) if os.path.isdir(pth) else os.remove(pth)
        od = os.path.join(a.out, name)
        for rel in ("journal.jsonl", "stamps.json"):
            f = os.path.join(od, rel)
            if os.path.isfile(f):
                os.replace(f, f + f".{int(time.time())}.cleaned")
                L.append({"path": f"{name}/{rel} (set aside)"})
        for rel in ("data", "tmp"):
            f = os.path.join(od, rel)
            if os.path.isdir(f):
                shutil.rmtree(f, ignore_errors=True)
                L.append({"path": f"{name}/{rel}"})
        removed[spec] = L
        for t in P[spec]:
            if t["part"] != "recursive":
                t["done"] = False
    return removed


# No usage telemetry from any tool chain (owner); set for every command the runner starts (see setup_wsl.sh).
TELEMETRY_OPTOUTS = {"MODULAR_TELEMETRY_ENABLED": "0", "MODULAR_CRASH_REPORTING_ENABLED": "0",
                     "DOTNET_CLI_TELEMETRY_OPTOUT": "1", "DOTNET_NOLOGO": "1", "PIP_DISABLE_PIP_VERSION_CHECK": "1"}

def make_dv01_inputs(a):
    """models/dv01/inputs/ is made, not kept in git (.gitignore): every back end's data-prep reads it (schedule
    dv01.json inputs.dir), and only some made it at build time (Codon); .NET's data-prep fails without it. So the
    runner makes it once, before any back end, with models/dv01/make_inputs.py (standard library only; copies
    round2/pilot-inputs/dv01 and adds the run-time items; deterministic), and records what it made."""
    import hashlib
    mk = os.path.join(ROOT, "models", "dv01", "make_inputs.py")
    d = os.path.join(ROOT, "models", "dv01", "inputs")
    existed = os.path.isfile(os.path.join(d, "data.json"))
    t0 = time.perf_counter()
    p = subprocess.run([sys.executable, mk], capture_output=True, text=True, timeout=300)
    files = sorted(os.path.relpath(os.path.join(r, x), d) for r, _, fs in os.walk(d) for x in fs) if \
        os.path.isdir(d) else []
    h = hashlib.sha256()
    for x in files:
        h.update(x.encode())
        h.update(open(os.path.join(d, x), "rb").read())
    r = {"command": "python3 models/dv01/make_inputs.py", "exit": p.returncode, "ok": p.returncode == 0 and
         os.path.isfile(os.path.join(d, "data.json")), "seconds": round(time.perf_counter() - t0, 3),
         "existed_before": existed, "files": len(files), "sha256_of_files": h.hexdigest(),
         "output": D.scrub((p.stdout + p.stderr).strip()[-600:])}
    log("DV01 inputs (models/dv01/inputs, not in git): " + (
        f"made, {len(files)} files, sha256 {r['sha256_of_files'][:12]}" + (" (the folder existed before: remade)"
                                                                           if existed else "")
        if r["ok"] else f"FAILED, exit {p.returncode}: {r['output']}"))
    return r


REBUILD_SAMPLE = {("myga", "loop-build", "f64"), ("myga", "gpu-build", "f32")}   # the no-change rebuild (owner)


def assembled_commits():
    """platform -> commit, from backends/ASSEMBLED.md."""
    c = {}
    f = os.path.join(BACK, "ASSEMBLED.md")
    if os.path.isfile(f):
        for ln in open(f):
            x = [y.strip() for y in ln.strip().strip("|").split("|")]
            if len(x) == 3 and x[0] not in ("platform", "---"):
                c[x[0]] = x[2]
    return c


def _pct(v, q):
    v = sorted(v)
    if not v:
        return None
    k = (len(v) - 1) * q
    f = math.floor(k)
    return v[f] + (v[min(f + 1, len(v) - 1)] - v[f]) * (k - f)


def asset_summary(procs, build):
    """First run (median of the processes), warm minimum and median over every warm run, 10th to 90th percentile,
    per-process medians; flags: process medians more than 5% apart, warm times drifting within a process."""
    ok = [p for p in procs if p.get("ok")]
    firsts = [p["first_run_s"] for p in ok if isinstance(p.get("first_run_s"), (int, float))]
    W = [list(p.get("runs_s") or []) for p in ok]
    allw = [x for w in W for x in w if isinstance(x, (int, float))]
    med = [statistics.median(w) for w in W if w]
    flags = []
    if len(med) >= 2 and (max(med) - min(med)) / min(med) > 0.05:
        flags.append(f"process medians {', '.join(f'{x:.4f}' for x in med)} differ by more than 5%")
    for i, w in enumerate(W):
        if len(w) >= 10:
            f5, l5 = statistics.mean(w[:5]), statistics.mean(w[-5:])
            if abs(l5 - f5) / f5 > 0.05:
                flags.append(f"process {i}: first five warm runs {f5:.4f} s against last five {l5:.4f} s")
    if ok and all(len(w) <= 1 for w in W):
        note = "the entry reports its best warm run only: minimum and median are over the processes' best runs"
    else:
        note = None
    checks = []
    for p in ok:
        c = p.get("check") or {}
        checks.append("pass" if c.get("pass") else "FAIL")
    lines = (ok[0].get("check") or {}).get("lines", []) if ok else []
    peak = [((p.get("rusage") or {}).get("peak_rss_mb") or p.get("peak_rss_mb")) for p in ok]
    st = []
    for p in ok:
        w = p.get("runs_s") or []
        if p.get("process_s") and p.get("first_run_s") and len(w) > 1:
            st.append(p["process_s"] - p["first_run_s"] - sum(w))
    return {"processes": len(procs), "ok": len(ok), "first_median_s": statistics.median(firsts) if firsts else None,
            "warm_runs": len(allw), "warm_min_s": min(allw) if allw else None,
            "warm_median_s": statistics.median(allw) if allw else None,
            "warm_p10_s": _pct(allw, 0.1), "warm_p90_s": _pct(allw, 0.9), "process_medians_s": med,
            "checks": "/".join(checks) or "-", "check_lines": lines, "flags": flags, "note": note,
            "run_peak_rss_mb": max([x for x in peak if x] or [0]) or None,
            "startup_s": statistics.median(st) if st else None,
            "startup_note": None if st else "not measured: needs every warm run (the entry reports the best only)",
            "build_s": (build or {}).get("wall_s"), "build_peak_rss_mb": ((build or {}).get("rusage") or {}).get(
                "peak_rss_mb"), "build_note": (build or {}).get("note") or "built in the kit's set-up (not timed "
                                                                            "separately)",
            "flags_used": (build or {}).get("flags_used"),
            "placement": "left to the operating system (not pinned)"}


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
        L += ["Cut to fit the budget: " + "; ".join(w for _, w in cuts) + ".", ""]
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
                    mem = [c.get("peak_device_mb", c.get("peak_gpu_mb_sampler")) for c in (xs[0], xs[-1])]
                    mpp = ((mem[1] - mem[0]) / (xs[-1]["n"] - xs[0]["n"]) * 1000
                           if all(isinstance(x, (int, float)) for x in mem) else None)
                    fits.append((nm, m, prec, xs[0]["n"], xs[-1]["n"], fixed, slope, fixed + slope * 10000, mpp,
                                 xs[-1].get("warp_lane_use")))
    if fits:
        L += ["## GPU: fixed cost and per-policy cost", "",
              "A line through the kernel times at the two largest-apart books: time = fixed + slope x policies.", "",
              "Device memory per 1,000 policies is derived the same way from the two books' peak device memory "
              "(the back end's peak_device_mb, else the sampler's).", "",
              "| platform | model | precision | books | fixed s | slope s per policy | policies/s (slope) | "
              "implied s for 10,000 | device MB per 1,000 policies (derived) | warp lane use (largest book) |",
              "|---|---|---|---|---|---|---|---|---|---|"]
        for nm, m, prec, n0, n1, fixed, slope, t10, mpp, wl in fits:
            L.append(f"| {nm} | {m} | {prec} | {n0:,} and {n1:,} | {fixed:.4f} | {slope:.3e} | "
                     f"{(1 / slope if slope > 0 else float('nan')):,.0f} | {t10:.4f} | "
                     f"{_v(mpp, '{:.3f}', 'no device memory figure')} | {_v(wl, '{:.3f}')} |")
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


def _v(x, f="{:.3f}", why="not reported"):
    if isinstance(x, bool):
        return "yes" if x else "no"
    if isinstance(x, (int, float)):
        return f.format(x)
    if isinstance(x, str) and x:
        return x
    return D.nm(why)


def latest(runs, kinds):
    """The last record of each command (a resumed or retried command keeps its newest record)."""
    d = {}
    for r in runs:
        if r.get("kind") not in kinds:
            continue
        k = (r.get("platform"), r.get("kind"), r.get("form"), r.get("model"), r.get("book"), r.get("workers"),
             r.get("precision"), r.get("extra"), r.get("process"), r.get("calibration"))
        d[k] = r
    return list(d.values())


def runs_tables(runs):
    """Every timed command with its metrics; builds; data preparation."""
    R = [r for r in latest(runs, ("run",)) if r.get("form") != "asset"]
    L = ["## Every timed command", "",
         "best: the best timed pass; spread: (slowest - fastest) / fastest over the timed passes; start-up: wall minus "
         "the warm-up (first) pass and every timed pass; CPU eff.: user CPU / wall / workers; peak RSS: the largest "
         "resident set of any process of the tree (wait4; recursive: the kit's measure); GPU MB: the back end's "
         "peak_device_mb, else the sampler's maximum minus the baseline (marked s); power: mean GPU power over the "
         "command (sampler). Flags: disturbed (1-minute load above 1.0 before it, or another GPU process).", "",
         "| platform | form | model | book | policies | workers | prec | status | best s | passes | spread | warm-up s "
         "| start-up s | user s | sys s | CPU eff. | peak RSS MB | GPU MB | GPU W | transfer s | report s | chunk | "
         "launches | warp lane use | book order | predicted s | flags |", "|" + "---|" * 27]
    for r in sorted(R, key=lambda r: (str(r.get("platform")), str(r.get("form")), str(r.get("model")),
                                      r.get("policies") or 0, r.get("workers") or 0, str(r.get("precision")))):
        raw = r.get("raw") or {}
        P = [x for x in (r.get("passes_s") or []) if isinstance(x, (int, float)) and x > 0]
        spread = f"{(max(P) - min(P)) / min(P) * 100:.1f}%" if len(P) >= 2 else D.nm("one pass")
        gm = raw.get("peak_device_mb")
        gms = raw.get("peak_gpu_mb_sampler")
        gpu_mb = _v(gm, "{:.0f}") if gm is not None else (f"{gms:.0f} s" if isinstance(gms, (int, float)) else
                                                          ("n/a" if r.get("form") != "gpu" else D.nm("no sampler")))
        L.append("| " + " | ".join([
            str(r.get("platform")), str(r.get("form")), str(r.get("model")), str(r.get("book")),
            f"{r.get('policies') or ''}", str(r.get("workers") or ""), str(r.get("precision") or ""),
            str(r.get("status")), _v(raw.get("best_s") or raw.get("warm_run_s"), "{:.4f}"), str(len(P)), spread,
            _v(r.get("warmup_or_first_s"), "{:.3f}"), _v(r.get("startup_s"), "{:.2f}", "no passes"),
            _v(r.get("user_s"), "{:.2f}"), _v(r.get("sys_s"), "{:.2f}"), _v(r.get("cpu_efficiency"), "{:.2f}"),
            _v(r.get("peak_rss_mb"), "{:.0f}"), gpu_mb,
            _v(raw.get("gpu_power_mean_w"), "{:.0f}", "no GPU power") if r.get("form") == "gpu" else "n/a",
            _v(raw.get("transfer_s"), "{:.4f}") if r.get("form") == "gpu" else "n/a",
            _v(raw.get("report_s"), "{:.4f}"), _v(raw.get("chunk"), "{}"), _v(raw.get("launches"), "{}"),
            _v(raw.get("warp_lane_use"), "{:.3f}") if r.get("form") == "gpu" else "n/a",
            _v(raw.get("book_order") or raw.get("device_order"), "{}"),
            _v(r.get("predicted_pass_s"), "{:.3f}", "no prediction"), ",".join(r.get("flags") or []) or "-"]) + " |")
    B = latest(runs, ("build", "rebuild", "recursive-build", "extra-build"))
    L += ["", "## Builds", "",
          "generate s and compile s as the back end reports them (generate_s, build_s); rebuild: the same build "
          "command once more with nothing changed; generated source and artefacts: files under the back end's folder "
          "written by the build (tool-chain folders not counted). Recursive builds ran all at once (information only).",
          "", "| platform | kind | model | prec | status | wall s | generate s | compile s | rebuild, no change s | "
          "peak RSS MB | CPU s | generated lines | artefacts MB | pgo | pgo train s | log |", "|" + "---|" * 16]
    again = {(r.get("platform"), r.get("model"), r.get("precision"), (r.get("raw") or {}).get("command")):
             r.get("wall_s") for r in B if r.get("kind") == "rebuild"}
    for r in B:
        if r.get("kind") == "rebuild":
            continue
        raw = r.get("raw") or {}
        art = raw.get("artefacts") or {}
        cpu = (r.get("user_s") or 0) + (r.get("sys_s") or 0) if r.get("user_s") is not None else None
        L.append("| " + " | ".join([
            str(r.get("platform")), str(raw.get("command") or r.get("kind")) + (f" ({r.get('extra')})" if
                                                                                 r.get("extra") else ""),
            str(r.get("model")), str(r.get("precision") or ""), str(r.get("status")), _v(r.get("wall_s"), "{:.2f}"),
            _v(raw.get("generate_s"), "{:.2f}"), _v(raw.get("build_s"), "{:.2f}"),
            _v(again.get((r.get("platform"), r.get("model"), r.get("precision"), raw.get("command"))), "{:.2f}",
               "recursive builds are not repeated" if r.get("kind") == "recursive-build" else "not run"),
            _v(r.get("peak_rss_mb"), "{:.0f}"), _v(cpu, "{:.1f}", "kit build: not measured"),
            _v(art.get("generated_source_lines"), "{}", "recursive: not measured"),
            _v(art.get("artefact_mb"), "{:.1f}", "recursive: not measured"), _v(raw.get("pgo"), "{}"),
            _v(raw.get("pgo_train_s"), "{:.2f}"), str(r.get("log") or raw.get("log") or "-")]) + " |")
    DP = latest(runs, ("data-prep",))
    if DP:
        L += ["", "## Data preparation", "", "| platform | model | status | wall s | prepare s | output MB | peak RSS MB |",
              "|---|---|---|---|---|---|---|"]
        for r in DP:
            raw = r.get("raw") or {}
            L.append(f"| {r.get('platform')} | {r.get('model')} | {r.get('status')} | {_v(r.get('wall_s'), '{:.2f}')} | "
                     f"{_v(raw.get('prepare_s'), '{:.3f}')} | {_v(raw.get('output_mb'), '{:.1f}', 'not kept')} | "
                     f"{_v(r.get('peak_rss_mb'), '{:.0f}')} |")
    return "\n".join(L) + "\n"


def asset_table(results):
    L = ["## Asset step", "",
         "1 worker, 3 separate processes per platform, each a first run and the entry's warm runs (25 at cac62ffa); "
         "placement left to the operating system (not pinned). first: median over the processes; warm minimum, "
         "median and 10th-90th percentile over every warm run; the processes' medians side by side. The asset step "
         "has no loop-converted or GPU form (not applicable).", "",
         "| platform | first s | warm min s | warm median s | p10-p90 s | process medians s | warm runs | checks | "
         "check (first process) | run peak MB | start-up s | build s | build peak MB | flags used | loop / GPU form |"
         " anomalies |", "|" + "---|" * 16]
    for nm_, r in results.items():
        a = r.get("asset_summary")
        if not a:
            continue
        if "status" in a:
            L.append(f"| {nm_} | {a['status']} |" + " |" * 14 + " not applicable | |")
            continue
        cl = []
        for x in a.get("check_lines", []):
            mm = re.match(r"(\S+?)(?:\.bin)?: (\d+) of (\d+) within tolerance.*?; (\d+) bit-equal", x)
            if mm:
                cl.append(f"{mm.group(1)} {mm.group(2)}/{mm.group(3)} in tol., {mm.group(4)} bit-equal")
            elif x.startswith("asset_solve"):
                cl.append("solve " + ("bit-equal" if "bit-equal True" in x else x.split(":", 1)[-1].strip()[:60]))
        lines = "; ".join(cl)
        L.append("| " + " | ".join([
            nm_, _v(a.get("first_median_s"), "{:.4f}"), _v(a.get("warm_min_s"), "{:.4f}"),
            _v(a.get("warm_median_s"), "{:.4f}"),
            f"{a['warm_p10_s']:.4f}-{a['warm_p90_s']:.4f}" if a.get("warm_p10_s") is not None else D.nm("no warm runs"),
            ", ".join(f"{x:.4f}" for x in a.get("process_medians_s") or []) or "-", str(a.get("warm_runs")),
            str(a.get("checks")), D.scrub(lines)[:300] or "-", _v(a.get("run_peak_rss_mb"), "{:.0f}"),
            _v(a.get("startup_s"), "{:.3f}", (a.get("startup_note") or "").replace("not measured: ", "")),
            _v(a.get("build_s"), "{:.1f}", a.get("build_note") or ""), _v(a.get("build_peak_rss_mb"), "{:.0f}",
                                                                          "built in the kit's set-up"),
            _v(a.get("flags_used"), "{}", "the kit's build"), "not applicable",
            "; ".join(a.get("flags") or []) or (a.get("note") or "-")]) + " |")
    return "\n".join(L) + "\n"


def extra_tables(results, drift):
    L = []
    E = [(nm_, x) for nm_, r in results.items() for x in r.get("extras", [])]
    if E:
        L += ["## Labelled extras (not in the main tables)", "",
              "The same cell with a back end's switch on, built with it and rebuilt without it afterwards.", "",
              "| platform | switch | model | form | book | workers | prec | best s | policies/s | check |",
              "|---|---|---|---|---|---|---|---|---|---|"]
        for nm_, x in E:
            L.append(f"| {nm_} | {x.get('extra')} | {x.get('model')} | {x.get('part')} | {x.get('book')} | "
                     f"{x.get('workers')} | {x.get('precision')} | {_t(x)} | "
                     f"{_pps(x.get('n'), x.get('best_s')) if x.get('ok') else '-'} | {_ok(x)} |")
        L.append("")
    if drift:
        L += ["## Drift (calibration commands)", "", "| calibration | when | best s | change against the first |",
              "|---|---|---|---|"]
        for k, S in drift.items():
            f0 = next((x["best_s"] for x in S if isinstance(x.get("best_s"), (int, float))), None)
            for x in S:
                b = x.get("best_s")
                L.append(f"| {k} | {x['when']} | {_v(b, '{:.4f}', 'failed')} | "
                         f"{f'{(b - f0) / f0 * 100:+.1f}%' if (f0 and isinstance(b, (int, float))) else '-'} |")
        L.append("")
    PL = [(nm_, r["placement"]) for nm_, r in results.items() if r.get("placement")]
    if PL:
        L += ["## Worker placement (start of phase 2)", "",
              "MYGA 100,000 f64 on 8 workers with the back end's default placement and with the alternative; the "
              "faster is used for that platform's 8- and 16-worker loop cells. Task size: as the back end reports it "
              "(no task-size switch was named, so none was tried). .NET and Rust have no placement switch.", "",
              "| platform | default s | alternative | alternative s | used | task size reported |",
              "|---|---|---|---|---|---|"]
        for nm_, x in PL:
            if "status" in x:
                L.append(f"| {nm_} | {x['status']} | | | | |")
                continue
            c8 = next((c for c in results[nm_].get("cases", []) if c.get("model") == "myga" and c.get("workers") == 8
                       and c.get("precision") == "f64" and c.get("part") == "loop" and c.get("ok")), {})
            task = c8.get("task_policies", c8.get("task", c8.get("chunk")))
            L.append(f"| {nm_} | {_v(x.get('default_s'), '{:.4f}', 'failed')} | {x.get('alternative')} | "
                     f"{_v(x.get('alternative_s'), '{:.4f}', 'failed')} | {x.get('chosen')} | "
                     f"{_v(task, '{}', 'not reported')} |")
        L.append("")
    W = []
    for nm_, r in results.items():
        for m in dict.fromkeys(c.get("model") for c in r.get("cases", [])):
            C = [c for c in r.get("cases", []) if c.get("model") == m and c.get("part") == "loop" and
                 c.get("precision") == "f64" and c.get("ok") and c.get("book") != "shipped"]
            by = {}
            for c in C:
                by.setdefault(c.get("workers"), c)
            if len(by) >= 2:
                rate = {w: c["n"] / c["best_s"] for w, c in by.items() if c.get("best_s")}
                W.append((nm_, m, rate, by))
    if W:
        L += ["## Workers: loop f64 per-policy rates on 1, 8 and 16 workers", "",
              "Policies/s at the largest book each ran (1 worker: the timing book; 8 and 16: 100,000, DV01 "
              "twins1050). 16 workers is information: the laptop has 8 cores and 16 logical processors.", "",
              "| platform | model | 1 worker | 8 workers | 16 workers | 8 / 1 | 16 / 8 |", "|---|---|---|---|---|---|---|"]
        for nm_, m, rate, by in W:
            g = lambda w: f"{rate[w]:,.0f}" if w in rate else "-"
            L.append(f"| {nm_} | {m} | {g(1)} | {g(8)} | {g(16)} | "
                     f"{f'{rate[8] / rate[1]:.2f}x' if (1 in rate and 8 in rate) else '-'} | "
                     f"{f'{rate[16] / rate[8]:.2f}x' if (8 in rate and 16 in rate) else '-'} |")
        L.append("")
    PR = [(nm_, pc) for nm_, r in results.items() for pc in r.get("precision", [])]
    if PR:
        L += ["## Precision tests, every test", "", "| platform | model | form | book | variant | against | test | value "
              "| limit | ratio | result |", "|---|---|---|---|---|---|---|---|---|---|---|"]
        for nm_, pc in PR:
            for t, v in (pc.get("tests") or {}).items():
                if not isinstance(v, dict):
                    continue
                w = v.get("worst")
                if w is None:
                    w = next((v[k] for k in v if k.startswith("worst")), None)
                lim = v.get("limit")
                try:
                    ratio = f"{float(w) / lim:.3f}" if lim else "-"
                except (TypeError, ValueError):
                    ratio = "-"
                L.append(f"| {nm_} | {pc['model']} | {pc['part']} | {pc['book']} | {pc['precision']} | {pc['against']} "
                         f"| {t} | {w if w is not None else '-'} | {lim if lim is not None else '-'} | {ratio} | "
                         f"{'PASS' if v.get('pass') else 'FAIL'} |")
        L.append("")
    return "\n".join(L) + "\n"


def setup_table(out):
    f = os.path.join(out, "setup.json")
    if not os.path.isfile(f):
        return "## Set-up\n\n" + D.nm("no setup.json (setup_wsl.sh writes it)") + "\n"
    S = json.load(open(f))
    L = ["## Set-up (setup_wsl.sh)", "", "| part | platform | wall s | disk MB | result |", "|---|---|---|---|---|"]
    for x in S.get("parts", []):
        L.append(f"| {x.get('part')} | {x.get('platform')} | {_v(x.get('wall_s'), '{:.0f}')} | "
                 f"{_v(x.get('disk_mb'), '{:.0f}')} | {x.get('result')} |")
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
        ccok = sum(1 for c in cc if c.get("ok") and not any(x.get("ok") is False and not D.bit_check(x)
                                                            for x in (c.get("checks") or [])))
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
        L += [f"Recursive part: {r['recursive_error']}", ""]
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
    ap.add_argument("--no-cuts", action="store_true", help="run the full plan whatever its predicted length")
    ap.add_argument("--budget", type=float, default=120.0,
                    help="minutes; above it the cut order applies (f32 CPU runs, then the 8-worker recursive DV01)")
    ap.add_argument("--predict", action="store_true", help="print the predicted minutes and stop")
    ap.add_argument("--rates", default=os.path.join(HERE, "rates.json"))
    ap.add_argument("--models-dir", default=os.path.join(REPO, "lifelib", "libraries", "uslib", "products"))
    ap.add_argument("--kit", default=os.path.join(os.path.dirname(REPO), "toolkit-kit", "benchmark", "kit"))
    ap.add_argument("--kit-out", default=os.path.join(os.path.dirname(REPO), "toolkit-recursive"))
    ap.add_argument("--toolkit-python", default=os.path.join(os.path.dirname(REPO), "toolkit-python"),
                    help="the Python environment (setup_wsl.sh makes it) whose bin folder the runner puts first on "
                         "PATH for every kit command")
    ap.add_argument("--out", default=os.path.join(BACK, "results-laptop"))
    ap.add_argument("--fresh", action="store_true", help="ignore the journals of an earlier run in --out")
    ap.add_argument("--recheck", action="store_true", help="re-judge the saved outputs in --out, take in the "
                    "journals' newer records, and write the reports again; runs no back end")
    ap.add_argument("--forget", default=None, metavar="REGEX", help="mark the journal records (of --platforms) whose "
                    "key matches REGEX as forgotten, so that the next run runs them again; runs nothing")
    ap.add_argument("--why", default="laptop fix", help="the reason recorded with --forget")
    ap.add_argument("--only", default=None, metavar="REGEX", help="keep only the tasks whose 'kind model book xW "
                    "prec' matches REGEX (precision tasks kept when --parts has precision); use with --no-report")
    ap.add_argument("--no-report", action="store_true", help="run the commands (resuming as usual) but write no "
                    "results-*.json, summary, DIAGNOSTICS, agreement or per-platform results.md: for partial reruns, "
                    "followed by --recheck")
    ap.add_argument("--calibrate", default=None, metavar="LABEL", help="with --no-report: run the drift calibration "
                    "as a full run does (start of the phase, after each platform, end) and record it in "
                    "drift-LABEL.json, beside the run's own drift.json (laptop fix 8: the phase 3 rerun)")
    a = ap.parse_args()
    a.parts = (a.parts or ("recursive,loop,check-cpu,precision,asset,extras" if a.cpu_only else
                           "recursive,loop,gpu,precision,asset,extras")).split(",")
    if a.recheck or a.forget:
        a.precs = a.precs.split(",")
        a.out = os.path.abspath(a.out)
        return forget(a, a.forget, a.why) if a.forget else recheck(a)
    if a.stage == "quick" and not a.cpu_only:
        ap.error("--stage quick is the cloud gate only: use it with --cpu-only (the laptop runs --stage full)")
    a.precs = a.precs.split(",")
    os.environ.update(TELEMETRY_OPTOUTS)          # inherited by every back end, the kit and its commands
    a.models_dir, a.out = os.path.abspath(a.models_dir), os.path.abspath(a.out)
    a.kit, a.kit_out = os.path.abspath(a.kit), os.path.abspath(a.kit_out)
    a.toolkit_python = os.path.abspath(a.toolkit_python)
    rates = Rates(a.rates)
    if not a.fresh and os.path.isdir(a.out):
        load_measured(rates, a.out)
    P0 = plan(a, rates)
    if a.only:                        # a partial rerun: only the tasks named (and the precision tests asked for)
        rx = re.compile(a.only)

        def named(t):
            return rx.search(f"{t['kind']} {t.get('model')} {t.get('book')} x{t.get('workers')} {t.get('prec')}")
        for sp, T in P0.items():           # with the data-prep and builds the named runs need (resumed if done)
            need = {(t.get("model"), t.get("prec"), t["kind"].replace("-run", "-build")) for t in T if named(t)}
            P0[sp] = [t for t in T if t["kind"] == "precision" or named(t) or
                      (t["kind"] == "data-prep" and t.get("model") in {x[0] for x in need}) or
                      (t.get("model"), t.get("prec"), t["kind"]) in need]
    P = concurrent_builds(predict_plan(P0, rates))
    # a partial rerun adds no drift calibration, unless --calibrate asks for it (recorded apart from the run's own)
    cal = [] if (a.no_report and not a.calibrate) else calibration_plan(a, P, rates)
    if cal:
        P["(calibration)"] = cal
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
    # a partial rerun (--no-report) keeps the run's own records: its machine, environment, plan and clean records go
    # to reruns/<time>/
    meta = os.path.join(a.out, "reruns", time.strftime("%Y%m%dT%H%M%S")) if a.no_report else a.out
    os.makedirs(meta, exist_ok=True)
    mach = machine_record(a.out)
    json.dump(D.scrub_obj(mach), open(os.path.join(meta, "machine.json"), "w"), indent=1)
    env_rec = D.environment(a.out, BACK, a.rates)
    env_rec["telemetry_opt_outs"] = TELEMETRY_OPTOUTS
    env_rec["telemetry_notes"] = ("Mojo/MAX called telemetry.modular.com without its opt-outs (cloud check), not with "
                                  "them. No telemetry switch exists for Julia's Pkg (it sends its version, platform, "
                                  "CI flags and interactive flag as headers to the package server, at set-up only), "
                                  "for pip or uv (their user agent to PyPI) or for cargo/rustup, JAX, Codon, gcc.")
    kit = Kit(a)
    rec_plats = sorted({sp.split(":")[0] for sp, T in P.items() if any(t["kind"] == "kit-build" for t in T)})
    env_rec["recursive_python3"] = D.scrub_obj({
        "note": "python3 as each platform's run.sh finds it with the kit's environment (the runner puts the toolkit "
                "Python environment's bin folder first on PATH for every kit command)",
        "toolkit_python": a.toolkit_python if os.path.isdir(a.toolkit_python) else D.nm(
            f"not found: {a.toolkit_python} (the kit's commands use python3 from PATH)"),
        "platforms": {p: kit.python_info(p) for p in rec_plats}})
    for p, x in env_rec["recursive_python3"]["platforms"].items():
        miss = [m for m in ("numpy", "pandas") if str(x.get(m, "missing")).startswith("missing")]
        if x.get("error") or miss:
            log(f"WARNING {p}: recursive python3 {x.get('python3')} {x.get('version')}: "
                + (x.get("error") or f"{', '.join(miss)} missing"))
    env_rec["dv01_inputs"] = make_dv01_inputs(a) if "dv01" in a.models.split(",") else None
    json.dump(env_rec, open(os.path.join(meta, "environment.json"), "w"), indent=1)
    json.dump(D.scrub_obj({"stage": a.stage, "cuts": cuts, "tasks": P}), open(
        os.path.join(meta, f"plan-{a.stage}.json"), "w"), indent=1, default=str)
    log(f"stage {a.stage}; machine: {json.dumps(mach)}")
    for ln in txt.splitlines():
        log(ln)
    if not os.path.isdir(a.models_dir):
        log(f"model folder not found: {a.models_dir} (data-prep will fail; set --models-dir)")
    sampler = D.Sampler(a.out, gpu=not a.cpu_only)
    R = Runner(a, rates, sampler)
    if a.no_report and a.calibrate:
        R.drift_path = os.path.join(a.out, f"drift-{re.sub(r'[^A-Za-z0-9_.-]', '-', a.calibrate)}.json")
        R.drift = json.load(open(R.drift_path)) if os.path.isfile(R.drift_path) else {}
    t_all = time.perf_counter()
    specs = []
    for spec in P:
        plat = spec.split(":")[0]
        if spec.startswith("("):
            continue
        if plat != "incumbent" and not os.path.isfile(os.path.join(BACK, plat, "run.sh")):
            log(f"{spec}: no backends/{plat}/run.sh: skipped")
        else:
            specs.append(spec)
    cleaned = clean_start(a, P, specs)
    for spec, L in cleaned.items():
        log(f"{spec}: clean start: removed " + (", ".join(f"{x['path']}" + (f" ({x['mb']} MB)" if x.get("mb") else "")
                                                       for x in L) or "nothing (no build outputs)"))
        R.runlog.write({"platform": spec.split(":")[0], "kind": "clean", "status": "ok", "removed": L,
                        "start": D.now_iso()})
    json.dump(D.scrub_obj(cleaned), open(os.path.join(meta, "clean.json"), "w"), indent=1)
    cal_specs = {t["phase"]: t for t in cal}

    def calibrate(ph, label):
        """The phase's calibration: CPU (loop f64), or GPU in f32 and f64 (laptop fix 8). One more than 5% off the
        first of its series is repeated once after 60 s, before the next platform; both are recorded."""
        t = cal_specs.get(ph)
        if not t:
            return
        for prec in (("f32", "f64") if t["gpu"] else ("f64",)):
            if not calibration_ready(a, t["gpu"], prec):
                log(f"calibration {label} {prec}: cpp's MYGA {'GPU' if t['gpu'] else 'loop'} {prec} build not ready")
                continue
            try:
                b, f0 = R.calibrate(label, gpu=t["gpu"], prec=prec)
                if b and f0 and abs(b - f0) / f0 > CAL_REPEAT_OFF:
                    log(f"calibration {label} {prec}: {(b - f0) / f0 * 100:+.1f}% against the first: waiting "
                        f"{CAL_REPEAT_WAIT_S} s and repeating once")
                    time.sleep(CAL_REPEAT_WAIT_S)
                    R.calibrate(f"{label}, repeated after {CAL_REPEAT_WAIT_S} s", gpu=t["gpu"], prec=prec)
            except Exception as e:
                log(f"calibration {label} {prec}: runner error {e}")
    try:
        for ph in sorted({t["phase"] for sp in specs for t in P[sp]}):
            tp = time.perf_counter()
            pp = sum(t["pred_s"] for sp in specs + ["(calibration)"] for t in P.get(sp, [])
                     if t["phase"] == ph and not t.get("done")) / 60
            log(f"== phase {ph}: {PHASES[a.stage][ph]}; predicted {pp:.1f} min")
            if ph == 1:
                R.kit_builds([sp for sp in specs if any(t["kind"] == "kit-build" for t in P[sp])])
            calibrate(ph, f"phase {ph} start")
            for spec in specs:
                T = sorted([t for t in P[spec] if t["phase"] == ph], key=lambda t: t["kind"] != "placement")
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
                if not a.no_report:
                    open(os.path.join(a.out, name, "results.md"), "w").write(D.scrub(platform_md(spec, R.results[name])))
                calibrate(ph, f"after {spec}")
            calibrate(ph, f"phase {ph} end")
            log(f"== phase {ph} done: {(time.perf_counter() - tp) / 60:.1f} min elapsed against {pp:.1f} predicted")
    finally:
        sampler.close()
    if a.no_report:
        log(f"done in {(time.perf_counter() - t_all) / 60:.1f} min (--no-report: reports not written; run --recheck)")
        return
    cross = dv01_cross(a.out, R.results)                  # sets the f64 cells' verdicts first (laptop fix 6)
    res_all = {"stage": a.stage, "machine": mach, "cuts": cuts, "platforms": R.results,
               "minutes": (time.perf_counter() - t_all) / 60, "predicted_minutes": total_min(P)}
    with open(os.path.join(a.out, f"results-{a.stage}.json"), "w") as f:
        f.write(D.scrub(json.dumps(res_all, indent=1, default=str)))
    runs = D.RunLog.read(a.out)
    models = a.models.split(",")
    try:
        agr = D.agreement(a.out, list(R.results), models, sched, Refs)
    except Exception as e:
        agr = f"# Output agreement\n\nnot made: {type(e).__name__}: {e}\n"
    open(os.path.join(a.out, "agreement.md"), "w").write(D.scrub(agr))
    gate = os.path.join(ROOT, "results", "backends", "gate-quick-cpu")
    open(os.path.join(a.out, "DIAGNOSTICS.md"), "w").write(D.diagnostics_md(a.out, runs, R.drift, R.results, gate))
    with open(os.path.join(a.out, f"summary-{a.stage}.md"), "w") as f:
        f.write(D.scrub(
            f"# Laptop benchmark, stage {a.stage}\n\nMachine: {json.dumps(mach)} (full record: environment.json)\n\n"
            f"{res_all['minutes']:.1f} min elapsed against {res_all['predicted_minutes']:.1f} predicted. Anomalies: "
            f"DIAGNOSTICS.md; output agreement: agreement.md; every command: runs.jsonl; machine state at 1 Hz: "
            f"samples.csv.\n\n" + txt + "\n## Pass / fail\n\n" + pass_fail(R.results) + "\n" +
            combined(R.results, a, cuts).split("\n", 2)[2] + "\n" + cross + "\n" + asset_table(R.results) + "\n" +
            extra_tables(R.results, R.drift) + "\n" + runs_tables(runs) + "\n" + setup_table(a.out)))
    log(f"done in {res_all['minutes']:.1f} min: {a.out}/summary-{a.stage}.md, DIAGNOSTICS.md, agreement.md")


def recheck(a):
    """Re-judge a finished run from its saved outputs, running no back end (laptop fixes 1 and 2): every single-level
    loop/GPU cell's check (verify), and the precision tests (precision_check.py on the saved folders). The journals
    get the new verdicts (the old one kept as check_before_recheck), then results-<stage>.json, summary-<stage>.md,
    DIAGNOSTICS.md and agreement.md are written again; the summary keeps the run's own header (timing, plan)."""
    rp = os.path.join(a.out, f"results-{a.stage}.json")
    res_all = json.load(open(rp))
    changed = []
    for name, res in res_all["platforms"].items():
        jp = os.path.join(a.out, name, "journal.jsonl")
        J = Journal(jp, False) if os.path.isfile(jp) else None
        jr = os.path.join(a.out, name, "recursive.jsonl")
        JR = Journal(jr, False) if os.path.isfile(jr) else None
        # take in the journals' newer records (partial reruns with --no-report): a rerun replaces the record of
        # the same command (the replaced one kept in replaced_by_rerun), a command not in the results is added
        LISTS = (("run", "cases", J), ("build", "builds", J), ("data-prep", "data_prep", J), ("rebuild", "rebuilds", J),
                 ("extra-run", "extras", J), ("rec", "recursive", JR))
        for kind, lst, JJ in LISTS:
            if JJ is None:
                continue
            L = res.setdefault(lst, [])
            have = {jkey(r["_key"]): i for i, r in enumerate(L) if isinstance(r, dict) and r.get("_key")}
            for k, r in JJ.done.items():
                if json.loads(k)[0] != kind or r.get("forgotten"):
                    continue
                if k in have:
                    old = L[have[k]]
                    if old.get("start") != r.get("start"):
                        res.setdefault("replaced_by_rerun", []).append(old)
                        L[have[k]] = dict(r)
                        changed.append(f"{name} {lst}: rerun record taken in: {k}")
                else:
                    L.append(dict(r))
                    changed.append(f"{name} {lst}: new record taken in: {k}")
        if JR is not None and "kit-build" in str(list(JR.done)):
            kb = JR.done.get(json.dumps(["kit-build"]))
            if kb is not None and not kb.get("forgotten"):
                res["kit_build"] = kb
        for lst, sub in (("cases", ""), ("extras", "extra-")):
            for r in res.get(lst, []):
                m = r.get("model")
                if not r.get("ok") or m not in KIT_MODEL or "levels" in sched(m) or r.get("part") not in ("loop", "gpu"):
                    continue
                s, prec, book = sched(m), r.get("precision", "f64"), str(r.get("book"))
                o = os.path.join(a.out, name, "tmp", m, f"{sub}{r['part']}-{prec}")
                if not os.path.isfile(out_path(s, book, o)):
                    o2 = os.path.join(a.out, "totals", name, m, f"{sub}{r['part']}-{prec}")
                    o = o2 if os.path.isfile(out_path(s, book, o2)) else o
                new = verify(s, refs_of(m), book, o, prec)
                old = r.get("check") or {}
                if new.get("error") and not old.get("error"):
                    continue                      # output no longer on disk: keep the run's verdict
                if old.get("pass") != new.get("pass"):
                    changed.append(f"{name} {m} {r['part']} {book} x{r.get('workers')} {prec}"
                                   f"{' ' + r['extra'] if r.get('extra') else ''}: "
                                   f"{'pass' if old.get('pass') else 'FAIL'} -> {'pass' if new.get('pass') else 'FAIL'}"
                                   f" (max err / tolerance {new.get('max_err_over_tolerance', float('nan')):.3g})")
                if old == new:
                    continue
                r.setdefault("check_before_recheck", old)      # the run's own verdict, kept over repeated rechecks
                r["check"] = new
                k = jkey(r.get("_key", ""))
                if J is not None and k in J.done:
                    rec = dict(J.done[k]); rec.setdefault("check_before_recheck", old); rec["check"] = new
                    J.put(k, rec)
        if "precision" in a.parts and res.get("precision") is not None:
            before = res["precision"]
            res.setdefault("precision_before_recheck", [{k: v for k, v in x.items() if k != "text"} for x in before])
            res["precision"] = []
            for m in sorted({x["model"] for x in before} | {r.get("model") for r in res.get("cases", [])
                                                           if r.get("model") in KIT_MODEL}):
                precision_tests(name, m, sched(m), a, os.path.join(a.out, name, "tmp", m), res)
            bk = {_pkey(x): x for x in before}
            for y in res["precision"]:
                x = bk.get(_pkey(y))
                if x is None or bool(x.get("pass")) != bool(y.get("pass")):
                    changed.append(f"{name} precision {y['model']} {y['part']} {y['book']} {y['precision']} vs "
                                   f"{y['against']}: {('PASS' if x.get('pass') else 'FAIL') if x else 'not run'} -> "
                                   f"{'PASS' if y.get('pass') else 'FAIL'}")
    before = {(nm, json.dumps(c.get("_key"))): c.get("check", {}).get("pass")
              for nm, r in res_all["platforms"].items() for c in r.get("cases", [])}
    cross = dv01_cross(a.out, res_all["platforms"])
    for nm, r in res_all["platforms"].items():
        for c in r.get("cases", []):
            if "cross_back_end" in c.get("check", {}):
                k = jkey(c.get("_key", ""))
                if before.get((nm, json.dumps(c.get("_key")))) != c["check"].get("pass"):
                    changed.append(f"{nm} {c.get('model')} {c.get('part')} {c.get('book')} {c.get('precision')}: "
                                   f"cross-back-end check: {c['check'].get('pass')}")
                J2 = Journal(os.path.join(a.out, nm, "journal.jsonl"), False)
                if k in J2.done and J2.done[k].get("check") != c["check"]:
                    rec = dict(J2.done[k]); rec["check"] = c["check"]; J2.put(k, rec)
    res_all["rechecked"] = {"time": D.now_iso(), "changed": changed}
    with open(rp, "w") as f:
        f.write(D.scrub(json.dumps(res_all, indent=1, default=str)))
    results = res_all["platforms"]
    for name, res in results.items():                  # each platform's own files, from the re-judged results
        if os.path.isdir(os.path.join(a.out, name)) and os.path.isfile(os.path.join(a.out, name, "results.json")):
            with open(os.path.join(a.out, name, "results.json"), "w") as f:
                f.write(D.scrub(json.dumps(res, indent=1, default=str)))
            spec = next((s for s in a.platforms.split(",") if s.replace(":", "-") == name), name)
            open(os.path.join(a.out, name, "results.md"), "w").write(D.scrub(platform_md(spec, res)))
    runs = D.RunLog.read(a.out)
    drift_p = os.path.join(a.out, "drift.json")
    drift = json.load(open(drift_p)) if os.path.isfile(drift_p) else {}
    for f in sorted(glob.glob(os.path.join(a.out, "drift-*.json"))):     # reruns' calibrations (--calibrate)
        lab = os.path.basename(f)[len("drift-"):-len(".json")]
        for k, S in json.load(open(f)).items():
            drift[f"{lab}: {k}"] = S
    try:
        agr = D.agreement(a.out, list(results), a.models.split(","), sched, Refs)
    except Exception as e:
        agr = f"# Output agreement\n\nnot made: {type(e).__name__}: {e}\n"
    open(os.path.join(a.out, "agreement.md"), "w").write(D.scrub(agr))
    gate = os.path.join(ROOT, "results", "backends", "gate-quick-cpu")
    open(os.path.join(a.out, "DIAGNOSTICS.md"), "w").write(D.diagnostics_md(a.out, runs, drift, results, gate))
    sp = os.path.join(a.out, f"summary-{a.stage}.md")
    head = open(sp).read().split("\n## Pass / fail\n", 1)[0] if os.path.isfile(sp) else f"# stage {a.stage}\n"
    note = (f"\n\nRe-judged from the saved outputs at {res_all['rechecked']['time']} (runner --recheck; nothing was "
            f"run): {len(changed)} verdicts changed (results-{a.stage}.json: rechecked).\n")
    with open(sp, "w") as f:
        f.write(D.scrub(head.rstrip("\n") + note + "\n## Pass / fail\n\n" + pass_fail(results) + "\n" +
                        combined(results, a, res_all.get("cuts") or []).split("\n", 2)[2] + "\n" +
                        cross + "\n" + asset_table(results) + "\n" + extra_tables(results, drift) + "\n" +
                        runs_tables(runs) + "\n" + setup_table(a.out)))
    for ln in changed:
        print(ln)
    print(f"recheck: {len(changed)} verdicts changed; written {rp}, {sp}, DIAGNOSTICS.md, agreement.md")


def dv01_cross(out, results):
    """Laptop fix 6: the DV01 books without a reference (the GPU's 10,500 in f64 and 35,000 in f32, policy n =
    shipped policy n mod 14): each platform's outputs against the median of the other platforms', per value, with
    item 1's rule, the shipped book's per-value tolerance carried through the N/14 repeats of the shipped book:
    dv01 and cs01 within (N/14) x (1e-6 + 1e-7 |shipped reference|), the checker's dv01/cs01 tolerance; each policy's
    liability_pv within the checker's 1e-12 |its shipped policy's reference| (a per-policy value, no repeats).
    f64 cells get a verdict (stored in their check as cross_back_end, pass); f32 cells are information (the
    precision test judges f32). Also information: each platform against N/14 x the shipped reference. Returns the
    report section (markdown)."""
    L = ["## DV01 books without a reference: each platform against the median of the others", "",
         "Per value, with the tolerance of the shipped book carried through the N/14 repeats (laptop fix 6): dv01 and "
         "cs01 within (N/14) x (1e-6 + 1e-7 x |shipped reference|), liability_pv per policy within 1e-12 x |shipped "
         "reference|. f64: verdict; f32: information (largest error / tolerance; the precision test judges f32). "
         "'vs N/14 x shipped' is information: the exact-arithmetic value of the book.", "",
         "| model | precision | book | platform | others | dv01 within | cs01 within | liability_pv within | "
         "largest err / tol (dv01, cs01, liability_pv) | vs N/14 x shipped: largest err / tol (dv01, cs01) | "
         "result |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    rows = 0
    for m in sorted({c.get("model") for r in results.values() for c in r.get("cases", [])
                     if c.get("model") in KIT_MODEL and "levels" in sched(c.get("model"))}):
        s = sched(m)
        ind = os.path.join(os.path.normpath(os.path.join(BACK, "schedule", s["check"]["inputs_dir"])), "dv01")
        try:
            rep = json.load(open(os.path.join(ind, "report.json")))
            pv_ref = np.array([[[float.fromhex(rep["liability_pv"][f"{mm},{i},{k}"]) for k in [-1] + rep["keys"]]
                                for mm in rep["months"]] for i in rep["ids"]])
            ref = {"dv01.bin": np.fromfile(os.path.join(ind, "report_dv01.bin"), "<f8"),
                   "cs01.bin": np.fromfile(os.path.join(ind, "report_cs01.bin"), "<f8")}
        except (OSError, KeyError, ValueError) as e:
            L.append(f"\n(not made for {m}: reference not readable: {type(e).__name__}: {e})")
            continue
        P = pv_ref.shape[0]
        cells = {}
        for name, r in results.items():
            for c in r.get("cases", []):
                b = str(c.get("book"))
                if c.get("model") != m or not c.get("ok") or b in ("shipped", "twins1050", "timing"):
                    continue
                d = os.path.join(out, name, "tmp", m, f"{c['part']}-{c.get('precision')}", b)
                fs = {f: os.path.join(d, f) for f in ("dv01.bin", "cs01.bin", "liability_pv.bin")}
                if all(os.path.isfile(p) for p in fs.values()):
                    cells.setdefault((c["part"], c.get("precision"), b), {})[name] = (c, {f: np.fromfile(p, "<f8")
                                                                                         for f, p in fs.items()})
        for (part, prec, b), byp in sorted(cells.items()):
            N = int(b)
            reps = N / P
            tol = {f: reps * (1e-6 + 1e-7 * np.abs(ref[f])) for f in ref}
            tol["liability_pv.bin"] = 1e-12 * np.abs(np.array([pv_ref[n % P] for n in range(N)]).ravel())
            for name, (c, V) in sorted(byp.items()):
                oth = [w for nm, (_, w) in byp.items() if nm != name]
                if len(oth) < 2:
                    continue
                res = {"others": sorted(nm for nm in byp if nm != name), "rule": "median of the others; dv01/cs01 "
                       "(N/14) x (1e-6 + 1e-7 |shipped ref|), liability_pv 1e-12 |shipped ref|"}
                ok_all = True
                for f in ("dv01.bin", "cs01.bin", "liability_pv.bin"):
                    x = V[f]
                    med = np.median(np.array([w[f] for w in oth if w[f].size == x.size]), axis=0) \
                        if all(w[f].size == x.size for w in oth) else None
                    if med is None or x.size != tol[f].size:
                        res[f] = {"error": "sizes differ"}; ok_all = False
                        continue
                    err = np.abs(x - med)
                    ok = (err <= tol[f]) | (x == med)
                    res[f] = {"values": int(x.size), "within": int(ok.sum()),
                              "max_err_over_tol": float(np.max(err / np.where(tol[f] > 0, tol[f], 1e-300))),
                              "max_rel": float(np.max(err / np.maximum(np.abs(med), 1e-300)))}
                    if f in ref:
                        e2 = np.abs(x - reps * ref[f])
                        res[f]["vs_shipped_x_reps_max_err_over_tol"] = float(np.max(e2 / tol[f]))
                    ok_all &= bool(ok.all())
                res["pass"] = ok_all if prec == "f64" else None
                if prec != "f64":
                    res["float32"] = True
                chk = c.setdefault("check", {})
                chk["cross_back_end"] = res
                if prec == "f64":
                    chk["pass"] = ok_all
                    chk["note"] = "no reference for this book: judged against the median of the other platforms (fix 6)"

                def w(f):
                    q = res.get(f, {})
                    return f"{q.get('within', '?')}/{q.get('values', '?')}"

                def g(f, k="max_err_over_tol"):
                    v = res.get(f, {}).get(k)
                    return "n/a" if v is None else f"{v:.3g}"
                L.append(f"| {m} | {prec} | {b} | {name} | {len(oth)} | {w('dv01.bin')} | {w('cs01.bin')} | "
                         f"{w('liability_pv.bin')} | {g('dv01.bin')}, {g('cs01.bin')}, {g('liability_pv.bin')} | "
                         f"{g('dv01.bin', 'vs_shipped_x_reps_max_err_over_tol')}, "
                         f"{g('cs01.bin', 'vs_shipped_x_reps_max_err_over_tol')} | "
                         f"{'pass' if res['pass'] else 'FAIL' if res['pass'] is False else 'information'} |")
                rows += 1
    if not rows:
        L.append("| (no DV01 book without a reference was run by two or more other platforms) |||||||||||")
    return "\n".join(L) + "\n"


def _pkey(x):
    return (x.get("model"), x.get("part"), str(x.get("book")), x.get("precision"), x.get("against"))


def calibration_plan(a, P, rates):
    """The drift calibration commands (cpp, MYGA): CPU at the start of the timed CPU phase, after each platform and
    at its end; GPU likewise in the GPU phase (the quick gate: its one phase)."""
    if "cpp" not in [s.split(":")[0] for s in P] or not ({"loop", "gpu"} & set(a.parts)):
        return []
    n = len(P) + 2
    T = []
    if a.stage == "quick":
        T.append({"spec": "(calibration)", "plat": "cpp", "phase": 1, "part": "calibration", "kind": "calibration",
                  "gpu": False, "pred_s": n * 4.0, "model": "myga"})
    else:
        T.append({"spec": "(calibration)", "plat": "cpp", "phase": 2, "part": "calibration", "kind": "calibration",
                  "gpu": False, "pred_s": n * 4.0, "model": "myga"})
        if "gpu" in a.parts and not a.cpu_only:              # GPU: f32 and f64 (laptop fix 8)
            T.append({"spec": "(calibration)", "plat": "cpp", "phase": 3, "part": "calibration",
                      "kind": "calibration", "gpu": True, "pred_s": n * 12.0, "model": "myga"})
    return T


CAL_REPEAT_OFF = 0.05      # a calibration more than 5% off the first of its series is repeated once after a wait
CAL_REPEAT_WAIT_S = 60


def calibration_ready(a, gpu, prec=None):
    """The calibration command needs cpp's MYGA build (loop f64, or GPU f32 / f64) from this run's folder."""
    prec = prec or ("f32" if gpu else "f64")
    j = os.path.join(a.out, "cpp", "journal.jsonl")
    want = json.dumps(["build", "gpu-build" if gpu else "loop-build", "myga", prec])
    if not os.path.isfile(j):
        return False
    for ln in open(j):
        try:
            r = json.loads(ln)
        except ValueError:
            continue
        if jkey(r.get("_key", "")) == want and r.get("ok") and not r.get("forgotten"):
            return True
    return False


def forget(a, pattern, why):
    """Mark journal records whose key matches the regular expression PATTERN as forgotten, so that a resumed run
    runs those commands again (laptop: after a fix). The old records stay in the journal above the mark."""
    rx = re.compile(pattern)
    n = 0
    for spec in a.platforms.split(","):
        name = spec.replace(":", "-")
        for jf in ("journal.jsonl", "recursive.jsonl"):
            p = os.path.join(a.out, name, jf)
            if not os.path.isfile(p):
                continue
            J = Journal(p, False)
            for k, r in list(J.done.items()):
                if rx.search(k) and not r.get("forgotten"):
                    J.put(k, {"ok": False, "forgotten": why, "time": D.now_iso()})
                    print(f"forgotten: {name}/{jf}: {k}")
                    n += 1
    print(f"forget: {n} records")


if __name__ == "__main__":
    main()
