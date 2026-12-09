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
        self.policy_fields = sum(1 for f in layout if f["role"] == "policy")
        self.policy_bytes = sum(a.nbytes // self.N for f, a in self.host.items()
                                if next(x for x in layout if x["name"] == f)["role"] == "policy")


def repeated_rows(N, P=14):
    return np.arange(N, dtype=np.int64) % P


def perturbed(inp, N, spec):
    """N policies drawn from the shipped ones (row n mod P) with numeric attributes perturbed within valid ranges,
    as declared in model_config.json "perturbation". Returns (rows, overrides)."""
    rng = np.random.default_rng(spec.get("seed", 12345))
    rows = repeated_rows(N, inp.P)
    a = {}
    get = lambda k: a[k] if k in a else inp.arrays[k][rows].copy()
    sc = spec.get("scale_together")
    if sc:
        f = rng.uniform(sc["range"][0], sc["range"][1], N)
        for k in sc["fields"]:
            a[k] = get(k) * f
    for key in ("shift", "shift_nonzero"):
        sh = spec.get(key)
        if not sh:
            continue
        for k in sh["fields"]:
            v = get(k)
            nv = np.maximum(sh.get("min", -np.inf), v + rng.uniform(sh["range"][0], sh["range"][1], N))
            a[k] = np.where(v != 0, nv, v) if key == "shift_nonzero" else nv
    ag = spec.get("age")
    if ag:
        age, dur = get(ag["field"]), get(ag["duration_field"])
        hi = np.minimum(ag["age_max"], ag["maturity_age"] - (dur + 12) // 12)
        a[ag["field"]] = np.clip(age + rng.integers(ag["shift"][0], ag["shift"][1] + 1, N), ag["age_min"], hi)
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
        if os.path.exists("/proc/self/status"):            # VmHWM: this process image only (ru_maxrss
            for ln in open("/proc/self/status"):           # is carried over from the parent across exec)
                if ln.startswith("VmHWM:"):
                    return int(ln.split()[1]) / 1024.0
        import resource
        return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0
    except Exception:
        return None


def pin_to_one_core(cpu=2):
    """Pin this process to one logical CPU: number 2 when there are at least 3 (not CPU 0, which takes more
    interrupts; on Intel hybrid laptops the performance cores come first). Returns a description."""
    try:
        if hasattr(os, "sched_setaffinity"):
            cpus = sorted(os.sched_getaffinity(0))
            c = cpus[cpu] if len(cpus) > cpu else cpus[-1]
            os.sched_setaffinity(0, {c})
            return f"pinned to logical cpu {c}"
        if os.name == "nt":
            n = os.cpu_count() or 1
            c = cpu if n > cpu else n - 1
            ok = ctypes.windll.kernel32.SetProcessAffinityMask(ctypes.windll.kernel32.GetCurrentProcess(),
                                                               ctypes.c_size_t(1 << c))
            return f"pinned to logical cpu {c}" if ok else "pinning failed"
    except Exception as e:
        return f"pinning failed: {e}"
    return "not pinned"


def load_average():
    try:
        return list(os.getloadavg())
    except Exception:
        return None
