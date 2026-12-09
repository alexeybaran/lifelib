"""Inputs, books and the CPU back ends' runner (ctypes). Model independent: the Book layout comes from the
generated schedule.json."""
import ctypes, json, os, sys, time
from concurrent.futures import ThreadPoolExecutor
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
INPUTS = os.path.join(ROOT, "inputs")


class Inputs:
    def __init__(self, idir=INPUTS):
        J = lambda f: json.load(open(os.path.join(idir, f)))
        self.dir = idir
        self.data_meta = J("data.json")
        self.res = J("results.json")
        self.Q, self.T, self.P = self.res["quantities"], self.res["T"], self.res["points"]
        self.proj_len = self.res["proj_len"]
        self.arrays = {}
        for k, m in self.data_meta.items():
            if m["kind"] == "scalar":
                continue
            a = np.fromfile(os.path.join(idir, "data", k + ".bin"), dtype="<" + ("f8" if m["dtype"] == "float64" else "i8"))
            self.arrays[k] = a       # column-major flat, as the generated code indexes it
        self.ref_shipped = np.fromfile(os.path.join(idir, "results_shipped.bin"), dtype="<f8").reshape(self.P, len(self.Q), self.T)
        self.ref_timing = np.fromfile(os.path.join(idir, "expected_timing.bin"), dtype="<f8").reshape(len(self.Q), self.T)


class Book:
    """N policies. Per-policy arrays are materialised (N rows); tables are shared. `rows[n]` = source policy."""

    def __init__(self, inp, layout, rows, overrides=None):
        self.inp, self.layout, self.N = inp, layout, len(rows)
        self.rows = rows
        self.keep = {}
        fields = []
        for f in layout:
            ct = {"double": ctypes.c_double, "i64": ctypes.c_longlong}.get(f["ctype"], ctypes.c_void_p)
            fields.append((f["name"], ct))
        self.Struct = type("BookStruct", (ctypes.Structure,), {"_fields_": fields})
        self.host = {}
        vals = {}
        for f in layout:
            nm, role, d = f["name"], f["role"], f["data"]
            meta = inp.data_meta[d]
            if role == "scalar":
                vals[nm] = meta["value"]
            elif role == "policy":
                a = inp.arrays[d][rows]
                if overrides and d in overrides:
                    a = overrides[d].astype(a.dtype)
                a = np.ascontiguousarray(a)
                self.host[nm] = a
                vals[nm] = a.ctypes.data
            elif role == "table":
                a = np.ascontiguousarray(inp.arrays[d])
                self.host[nm] = a
                vals[nm] = a.ctypes.data
            elif role.startswith("dim"):
                vals[nm] = int(meta["shape"][int(role[3:])])
        self.struct = self.Struct(**vals)
        self.policy_bytes = sum(a.nbytes // self.N for f, a in self.host.items()
                                if next(x for x in layout if x["name"] == f)["role"] == "policy")


def repeated_rows(N, P=14):
    return np.arange(N, dtype=np.int64) % P


def perturbed(inp, N, seed=12345):
    """N policies drawn from the 14 shipped ones with numeric attributes perturbed within valid ranges:
    amounts scaled together by a factor in [0.5, 2], rates shifted within +-0.5 percentage point (not below 0),
    issue age shifted by -5..+5 years within [40, 85] (the mortality table starts at 40)."""
    rng = np.random.default_rng(seed)
    rows = repeated_rows(N, inp.P)
    a = {k: v[rows].copy() for k, v in inp.arrays.items() if inp.data_meta[k]["shape"] == [inp.P]}
    scale = rng.uniform(0.5, 2.0, N)
    for k in ("premium", "av_pp_init", "mgsv_pp_init", "prem_accum_gmir_pp_init", "interest_credited_pp_init",
              "interest_credited_pp_prev_anniv_init", "free_wd_allow_init", "free_wd_remain_init"):
        if k in a: a[k] = a[k] * scale
    for k in ("declared_rate_initial", "gmir", "mgsv_rate"):
        if k in a: a[k] = np.maximum(0.0, a[k] + rng.uniform(-0.005, 0.005, N))
    if "credit_rate_init" in a:
        nz = a["credit_rate_init"] > 0
        a["credit_rate_init"] = np.where(nz, np.maximum(0.0, a["credit_rate_init"] + rng.uniform(-0.005, 0.005, N)), 0.0)
    if "age_at_entry" in a and "duration_mth" in a:
        # keep the policy before maturity at 100: age <= 100 - (duration_mth + 1) / 12, rounded down
        hi = np.minimum(85, 100 - (a["duration_mth"] + 12) // 12)
        a["age_at_entry"] = np.clip(a["age_at_entry"] + rng.integers(-5, 6, N), 40, hi)
    return rows, a


class CpuLib:
    def __init__(self, path):
        self.path = path
        self.lib = ctypes.CDLL(path)
        if hasattr(self.lib, "pilot_run"):
            self.lib.pilot_run.restype = ctypes.c_int
            self.lib.pilot_run.argtypes = [ctypes.c_void_p, ctypes.c_longlong, ctypes.c_longlong, ctypes.c_longlong,
                                           ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p]
        self.NQ = self.lib.pilot_nq()
        if hasattr(self.lib, "pilot_run_chunked"):
            self.lib.pilot_run_chunked.argtypes = [ctypes.c_void_p, ctypes.c_longlong, ctypes.c_longlong,
                                                   ctypes.c_longlong, ctypes.c_longlong, ctypes.c_void_p,
                                                   ctypes.c_void_p, ctypes.c_void_p]

    def horizons(self, book):
        out = np.zeros(book.N, dtype=np.int64)
        self.lib.pilot_horizons.argtypes = [ctypes.c_void_p, ctypes.c_longlong, ctypes.c_longlong, ctypes.c_void_p]
        self.lib.pilot_horizons(ctypes.addressof(book.struct), 0, book.N, out.ctypes.data)
        return out

    def run_range(self, book, n0, n1, T, perpol=None, chunk=None):
        tot = np.zeros(self.NQ * T)
        err = np.array([0, 0, -1, 0], dtype=np.int64)
        pp = perpol.ctypes.data if perpol is not None else None
        if chunk:
            r = self.lib.pilot_run_chunked(ctypes.addressof(book.struct), n0, n1, T, chunk, tot.ctypes.data, pp,
                                           err.ctypes.data)
        else:
            r = self.lib.pilot_run(ctypes.addressof(book.struct), n0, n1, T, tot.ctypes.data, pp, err.ctypes.data)
        if r != 0:
            raise RuntimeError(f"pilot_run returned {r}")
        return tot, err

    def run(self, book, T, threads=1, perpol=False, task=2048, chunk=None):
        """Totals [NQ, T] over the book; per-policy results [N, NQ, T] when perpol."""
        N = book.N
        pp = np.zeros((N, self.NQ, T)) if perpol else None
        if threads == 1:
            tot, err = self.run_range(book, 0, N, T, pp, chunk)
        else:
            ranges = [(a, min(N, a + task)) for a in range(0, N, task)]

            def job(r):
                sub = pp[r[0]:r[1]] if pp is not None else None
                return self.run_range(book, r[0], r[1], T, sub, chunk)
            with ThreadPoolExecutor(threads) as ex:
                outs = list(ex.map(job, ranges))
            tot = np.zeros(self.NQ * T)
            err = np.array([0, 0, -1, 0], dtype=np.int64)
            for t_, e in outs:
                tot += t_
                err[0] += e[0]; err[1] |= e[1]
                if err[2] < 0 and e[2] >= 0: err[2], err[3] = e[2], e[3]
        return tot.reshape(self.NQ, T), err, pp


def tolerance_check(a, ref):
    a, ref = np.asarray(a), np.asarray(ref)
    err = np.abs(a - ref)
    ok = (err <= 1e-6 + 1e-10 * np.abs(ref)) | (a == ref)
    return {"values": int(ref.size), "within_tolerance": int(ok.sum()), "bit_equal": int((a == ref).sum()),
            "max_abs_diff": float(np.nanmax(err)) if err.size else 0.0, "pass": bool(ok.all())}


def reference_totals(inp, N):
    """Totals of the repeated book of N policies from the per-policy references (each policy counted N/14 times),
    summed exactly (math.fsum)."""
    import math
    cnt = np.bincount(np.arange(N) % inp.P, minlength=inp.P)
    ref = inp.ref_shipped
    out = np.zeros(ref.shape[1:])
    for q in range(ref.shape[1]):
        for t in range(ref.shape[2]):
            out[q, t] = math.fsum(float(c) * float(ref[p, q, t]) for p, c in enumerate(cnt) if c)
    return out


def peak_rss_mb():
    try:
        if os.name == "nt":
            from ctypes import wintypes

            class PMC(ctypes.Structure):
                _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD),
                            ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
                            ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
                            ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t), ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                            ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t)]
            pmc = PMC(); pmc.cb = ctypes.sizeof(PMC)
            h = ctypes.windll.kernel32.GetCurrentProcess()
            ctypes.windll.psapi.GetProcessMemoryInfo(h, ctypes.byref(pmc), pmc.cb)
            return pmc.PeakWorkingSetSize / 2 ** 20
        import resource
        return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0
    except Exception:
        return None


def pin_to_one_core():
    """Pin this process to one core (the last one). Returns a description."""
    try:
        if hasattr(os, "sched_setaffinity"):
            cpus = sorted(os.sched_getaffinity(0))
            os.sched_setaffinity(0, {cpus[-1]})
            return f"pinned to cpu {cpus[-1]}"
        if os.name == "nt":
            n = os.cpu_count() or 1
            mask = 1 << (n - 1)
            ok = ctypes.windll.kernel32.SetProcessAffinityMask(ctypes.windll.kernel32.GetCurrentProcess(), ctypes.c_size_t(mask))
            return f"pinned to cpu {n - 1}" if ok else "pinning failed"
    except Exception as e:
        return f"pinning failed: {e}"
    return "not pinned"


def load_average():
    try:
        return list(os.getloadavg())
    except Exception:
        return None
