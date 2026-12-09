"""The engine used from Python as an installed wheel (no compiler on this side).
Runs the bond model three ways and compares the bytes:
  1. built-in Rust price kernel
  2. the price kernel written in Python and compiled by Numba to a C function at run time
     (direct code supplied by the user; the engine calls it natively from its own threads)
Usage: python use_engine.py N S T THREADS [reference.bin]
"""
import sys
import sysconfig
import time

import relproj_engine as eng
from bond_model import M

N, S, T, threads = (int(x) for x in sys.argv[1:5])
t0 = time.perf_counter()
plan = M.compile(outputs=["market_value", "cash"])
trace_s = time.perf_counter() - t0
t0 = time.perf_counter()
a = eng.run(plan, N, S, T, threads)
dt = time.perf_counter() - t0
gil = "off" if sysconfig.get_config_var("Py_GIL_DISABLED") and not sys._is_gil_enabled() else "on"
print(f"python {sys.version_info.major}.{sys.version_info.minor} GIL {gil}: trace {trace_s * 1000:.2f} ms, "
      f"run N={N} S={S} T={T} threads={threads} {dt:.4f} s (built-in kernel)")
if len(sys.argv) > 5:
    print("  equal to the command-line engine, bit for bit:", a == open(sys.argv[5], "rb").read())
try:
    from numba import cfunc, carray, types
except ImportError:
    sys.exit(0)

ptr = types.CPointer(types.double)


@cfunc(types.void(ptr, ptr, ptr, ptr, ptr, types.int64), nopython=True)
def price_kernel(tab_, bucket_, coupon_, months_, out_, n):
    tab = carray(tab_, (4, 361))
    bucket, coupon, months, out = carray(bucket_, n), carray(coupon_, n), carray(months_, n), carray(out_, n)
    for i in range(n):
        b = int(bucket[i])
        m = int(months[i])
        acc = 0.0
        k = m
        while k > 0:
            acc += tab[b, k]
            k -= 6
        out[i] = coupon[i] * 0.5 * acc + tab[b, m]


t0 = time.perf_counter()
b = eng.run(plan, N, S, T, threads, price_kernel.address)
dt = time.perf_counter() - t0
print(f"  with the price kernel written in Python (Numba cfunc): {dt:.4f} s; same bytes: {a == b}")
