"""Books, back ends, correctness checks and single timed measurements, identical for every back end.

    python -m pilot.harness measure --model myga --build DIR --backend loop_cpu [--size N] [--threads 1]
                                    [--reps 5] [--min-sample-s 0.5] [--book repeated|perturbed]

A measurement runs in its own process (so its peak memory is its own) and prints one line `RESULT: {json}`.
Model independent: the Book layout comes from the generated schedule.json, the perturbation from model_config.json."""
import json, math, os, subprocess, sys, time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
from pilot.core import (Inputs, Book, CpuLib, repeated_rows, perturbed, tolerance_check, reference_totals,
                        peak_rss_mb, pin_to_one_core, load_average)
from pilot.build import LIBEXT
from pilot.models import spec as model_spec

CPU_BACKENDS = ("recursive", "loop_cpu")


def busy_percent():
    """System-wide CPU busy % over 1 s (psutil), else the load average where the OS has one."""
    try:
        import psutil
        return {"cpu_busy_percent_1s": psutil.cpu_percent(interval=1.0), "load_average": load_average()}
    except Exception:
        return {"cpu_busy_percent_1s": None, "load_average": load_average()}


def make_book(inp, layout, kind, N, sp=None):
    if kind == "repeated":
        return Book(inp, layout, repeated_rows(N, inp.P))
    rows, ov = perturbed(inp, N, sp.cfg["perturbation"])
    return Book(inp, layout, rows, overrides=ov)


class CpuBackend:
    def __init__(self, build, name):
        self.name = name
        self.lib = CpuLib(os.path.join(build, name + LIBEXT))
        self.NQ = self.lib.NQ

    def run(self, book, T, threads=1, perpol=False):
        task = max(64, min(4096, -(-book.N // (threads * 8))))      # about 8 tasks per thread
        tot, err, pp = self.lib.run(book, T, threads=threads, perpol=perpol, task=task)
        return tot, err, pp, {}


class GpuBackend:
    def __init__(self, build, route, block=128):
        from pilot.gpu import open_device, GpuModel, selftest
        kw = {"shim_lib_path": os.path.join(build, "gpu_shim" + LIBEXT)} if route == "sim" else {}
        self.dev = open_device(route, **kw)
        self.name = "loop_gpu"
        self.route, self.block = route, block
        self.mem0 = self.dev.mem_used()
        self.NQ = CpuLib(os.path.join(build, "loop_cpu" + LIBEXT)).NQ
        self.gm = GpuModel(self.dev, open(os.path.join(build, "loop_gpu.cu")).read(), self.NQ, block)
        self.compile_s = self.gm.compile_s
        self.book = None
        self.chunk = None

    def load(self, book, T):
        if self.book is not book:
            self.gm.upload(book)
            self.book = book
            self.chunk = None
        if self.chunk is None:
            from pilot.gpu import calibrate_chunk
            target = 0.05 if self.route == "sim" else 0.25
            self.chunk, self.calib_s = calibrate_chunk(self.gm, T, target_s=target,
                                                       start=min(16384, book.N), lo=self.block * 8)
        return self.gm.upload_s

    def run(self, book, T, threads=1, perpol=False):
        self.load(book, T)
        tot, err, pp, launches = self.gm.run(T, self.chunk, perpol=perpol)
        return tot, err, pp, {"launches": len(launches), "max_launch_s": max(launches), "chunk": self.chunk,
                              "device_alloc_mb": self.gm.peak_alloc_bytes / 2 ** 20,
                              "device_used_mb": (self.dev.mem_used() - self.mem0) / 2 ** 20}


def backend(build, name, route=None, block=128):
    """recursive | loop_cpu | loop_gpu (on `route`) | loop_gpu_sim (the GPU driver logic on the C shim)."""
    if name in CPU_BACKENDS:
        return CpuBackend(build, name)
    if name == "loop_gpu_sim":
        be = GpuBackend(build, "sim", block)
        be.name = name
        return be
    return GpuBackend(build, route, block)


def horizons(build, book):
    return CpuLib(os.path.join(build, "loop_cpu" + LIBEXT)).horizons(book)


# ------------------------------------------------------------------------------------------------ correctness
def run_checker(sp, kind, out_dir):
    """The model's own checker (check_myga.py, check_unseen.py, check_va.py) on files written in its format."""
    p = subprocess.run([sys.executable, sp.checker, kind, out_dir, sp.input_dir], capture_output=True, text=True)
    lines = (p.stdout + p.stderr).strip().splitlines()
    return {"pass": p.returncode == 0, "output": lines}


def verify(sp, build, names, out_dir, route=None, threads_all=None, perturbed_pp=2000, perturbed_tot=100000,
           log=print):
    """Every back end on the shipped policies (per policy) and the model's timing book (totals), each written as
    the model's checker reads it and checked by it; then, if the model declares one, the perturbed book against
    the recursive form."""
    meta = json.load(open(os.path.join(build, "generated", "schedule.json")))
    inp = Inputs(sp.input_dir)
    layout = meta["book_layout"]
    threads_all = threads_all or os.cpu_count() or 1
    res = {}
    b14 = make_book(inp, layout, "repeated", inp.P)
    btime = make_book(inp, layout, "repeated", sp.timing_policies)
    runs = []
    for nm in names:
        runs.append((nm, 1))
        if nm in CPU_BACKENDS and threads_all > 1:
            runs.append((nm, threads_all))
    bes = {}
    for nm, th in runs:
        key = nm if th == 1 else f"{nm}_{th}threads"
        try:
            be = bes.get(nm) or backend(build, nm, route)
            bes[nm] = be
            r = {"threads": th}
            d = os.path.join(out_dir, key)
            os.makedirs(d, exist_ok=True)
            if th == 1:
                _t, err, pp, _x = be.run(b14, inp.T, perpol=True)
                np.ascontiguousarray(pp).astype("<f8").tofile(os.path.join(d, sp.shipped_out))
                r["shipped"] = tolerance_check(pp, inp.ref_shipped)
                r["shipped"]["errors"] = err.tolist()
                r["shipped"]["checker"] = run_checker(sp, "shipped", d)
            tot, err, _pp, x = be.run(btime, inp.T, threads=th)
            tot.astype("<f8").tofile(os.path.join(d, sp.timing_out))
            r["timing"] = tolerance_check(tot, inp.ref_timing)
            r["timing"]["errors"] = err.tolist()
            r["timing"]["checker"] = run_checker(sp, "timing", d)
            if x:
                r["timing"]["gpu"] = x
            res[key] = r
            log(f"verify {key}: shipped {r.get('shipped', {}).get('bit_equal', '-')} bit-equal of "
                f"{r.get('shipped', {}).get('values', '-')} ({'PASS' if r.get('shipped', {'checker': {'pass': True}})["checker"]['pass'] else 'FAIL'}); "
                f"timing {r['timing']['bit_equal']} bit-equal of {r['timing']['values']} "
                f"({'PASS' if r['timing']["checker"]['pass'] else 'FAIL'})")
        except Exception as e:
            import traceback
            res[key] = {"error": f"{type(e).__name__}: {e}", "traceback": traceback.format_exc()}
            log(f"verify {key}: ERROR {type(e).__name__}: {e}")
    # perturbed book: the recursive form is the reference
    if "perturbation" not in sp.cfg:
        return res
    try:
        pres = {}
        bp = make_book(inp, layout, "perturbed", perturbed_pp, sp)
        T = int(max(inp.T, horizons(build, bp).max()))
        ref_be = bes.get("recursive") or backend(build, "recursive")
        _t, ref_err, ref_pp, _x = ref_be.run(bp, T, perpol=True)
        bt = make_book(inp, layout, "perturbed", perturbed_tot, sp)
        Tt = int(max(inp.T, horizons(build, bt).max()))
        ref_tot, ref_terr, _p, _x = ref_be.run(bt, Tt, threads=threads_all)
        pres["book"] = {"per_policy_check": perturbed_pp, "totals_check": perturbed_tot, "T": [T, Tt],
                        "horizon_range": [int(horizons(build, bt).min()), int(horizons(build, bt).max())],
                        "policies_with_error_in_reference": int(ref_terr[0])}
        for nm in names:
            if nm == "recursive":
                continue
            try:
                be = bes.get(nm) or backend(build, nm, route)
                _t, err, pp, _x = be.run(bp, T, perpol=True)
                c = tolerance_check(pp, ref_pp)
                tot, terr, _p, _x = be.run(bt, Tt, threads=threads_all if nm in CPU_BACKENDS else 1)
                ct = tolerance_check(tot, ref_tot)
                pres[nm] = {"per_policy": c, "totals": ct, "errors_match": bool(terr[0] == ref_terr[0] and
                                                                               err[0] == ref_err[0])}
                log(f"verify perturbed {nm}: per policy {c['bit_equal']} bit-equal of {c['values']} "
                    f"({'pass' if c['pass'] else 'FAIL'}); totals {ct['bit_equal']} of {ct['values']} "
                    f"({'pass' if ct['pass'] else 'FAIL'}), max abs diff {ct['max_abs_diff']:.3e}")
            except Exception as e:
                pres[nm] = {"error": f"{type(e).__name__}: {e}"}
                log(f"verify perturbed {nm}: ERROR {type(e).__name__}: {e}")
        res["perturbed"] = pres
    except Exception as e:
        res["perturbed"] = {"error": f"{type(e).__name__}: {e}"}
        log(f"verify perturbed: ERROR {type(e).__name__}: {e}")
    return res


# ------------------------------------------------------------------------------------------------ measurement
def measure(a):
    t_start = time.perf_counter()
    rss0 = peak_rss_mb()
    pin = pin_to_one_core() if (a.threads == 1 and a.backend in CPU_BACKENDS and a.pin) else "not pinned"
    load = busy_percent()
    sp = model_spec(a.model)
    a.size = a.size or sp.timing_policies
    meta = json.load(open(os.path.join(a.build, "generated", "schedule.json")))
    t0 = time.perf_counter()
    inp = Inputs(sp.input_dir)
    book = make_book(inp, meta["book_layout"], a.book, a.size, sp)
    load_s = time.perf_counter() - t0
    hz = horizons(a.build, book)
    T = int(max(inp.T, hz.max()))
    pol_months = int(np.clip(hz, 0, T).sum())
    out = {"model": a.model, "backend": a.backend, "book": a.book, "size": a.size, "threads": a.threads, "pin": pin, "T": T,
           "load_inputs_s": load_s, "policy_months": pol_months, **load}
    t0 = time.perf_counter()
    be = backend(a.build, a.backend, a.route, a.block)
    out["backend_open_s"] = time.perf_counter() - t0
    if a.backend == "loop_gpu":
        out["route"] = a.route
        out["block"] = a.block
        out["gpu_compile_s"] = be.compile_s
        out["gpu_upload_s"] = be.load(book, T)
        out["gpu_calibration_s"] = be.calib_s
        out["chunk"] = be.chunk
    t0 = time.perf_counter()
    tot, err, _pp, x = be.run(book, T, threads=a.threads)
    out["first_run_s"] = time.perf_counter() - t0
    reps = a.reps
    if a.max_rep_s and out["first_run_s"] * reps > a.max_rep_s:
        reps = max(2, int(a.max_rep_s // max(out["first_run_s"], 1e-9)))
    # a run shorter than min_sample_s is repeated inside each timed sample, and the sample divided by the count
    inner = max(1, math.ceil(a.min_sample_s / max(out["first_run_s"], 1e-6)))
    warm = []
    for _ in range(reps):
        t0 = time.perf_counter()
        for _i in range(inner):
            tot, err, _pp, x = be.run(book, T, threads=a.threads)
        warm.append((time.perf_counter() - t0) / inner)
    best = min(warm)
    out.update({"warm_runs_s": warm, "reps": reps, "runs_per_sample": inner, "best_s": best,
                "policies_per_s": a.size / best, "nominal_cells": sp.nominal_cells,
                "ns_per_nominal_cell_value": best * 1e9 / (sp.nominal_cells * pol_months),
                "errors": err.tolist(), "peak_rss_mb": peak_rss_mb(), "rss_after_imports_mb": rss0})
    if x:
        out["gpu"] = x
    if a.book == "repeated":
        ref = inp.ref_timing if a.size == sp.timing_policies else reference_totals(inp, a.size)
        out["check_vs_reference"] = tolerance_check(tot, ref if T == inp.T else np.pad(ref, ((0, 0), (0, T - inp.T))))
    out["process_s"] = time.perf_counter() - t_start
    return out


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["measure"])
    ap.add_argument("--model", default="myga")
    ap.add_argument("--min-sample-s", type=float, default=0.5)
    ap.add_argument("--build", required=True)
    ap.add_argument("--backend", required=True)
    ap.add_argument("--size", type=int, default=0, help="policies (default: the model's timing book)")
    ap.add_argument("--threads", type=int, default=1)
    ap.add_argument("--reps", type=int, default=5)
    ap.add_argument("--max-rep-s", type=float, default=0.0, help="cap on warm-run time: fewer reps (>= 2) if exceeded")
    ap.add_argument("--book", default="repeated", choices=["repeated", "perturbed"])
    ap.add_argument("--route", default=None)
    ap.add_argument("--block", type=int, default=128)
    ap.add_argument("--no-pin", dest="pin", action="store_false")
    a = ap.parse_args()
    try:
        r = measure(a)
    except Exception as e:
        import traceback
        r = {"model": a.model, "backend": a.backend, "size": a.size, "threads": a.threads, "book": a.book,
             "error": f"{type(e).__name__}: {e}", "traceback": traceback.format_exc()}
    print("RESULT: " + json.dumps(r))


if __name__ == "__main__":
    main()
