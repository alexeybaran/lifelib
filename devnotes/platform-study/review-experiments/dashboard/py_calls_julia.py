"""Review experiment: a Julia engine behind a Python front end (the glue a Python dashboard needs).
Python holds the inputs as NumPy arrays and calls the Julia model in-process through juliacall
(PythonCall.jl). Measured: start-up, first call, and the latency of a re-run when one parameter
(a parallel shift of the rate path) changes, as a dashboard control would change it.
Usage: PYTHON_JULIAPKG_EXE=.../bin/julia python py_calls_julia.py JULIA_SRC_DIR
"""
import sys, time
t0 = time.perf_counter()
from juliacall import Main as jl
t_start = time.perf_counter() - t0
import numpy as np
src = sys.argv[1]
t0 = time.perf_counter()
for f in ("common.jl", "relmodel.jl", "liab_rel.jl"):
    jl.include(f"{src}/{f}")
jl.seval("""
const BOOK = liab_inputs(1000)
const RATE = make_inputs(1000, 1, 600).rates[1]
pv_shift(shift::Float64) = liab_fused(600; av0=BOOK.av0, guar=BOOK.guar, sc0=BOOK.sc0, qx=BOOK.qx, lapse0=BOOK.lapse0, rate=RATE .+ shift).pv_cf
run_arrays(av0, guar, sc0, qx, lapse0, rate) = liab_fused(600; av0=av0, guar=guar, sc0=sc0, qx=qx, lapse0=lapse0, rate=rate).pv_cf
""")
t_load = time.perf_counter() - t0
t0 = time.perf_counter(); r = jl.pv_shift(0.0); t_first = time.perf_counter() - t0
lat = []
for k in range(200):
    t0 = time.perf_counter(); r = np.asarray(jl.pv_shift(0.0001 * k)); lat.append(time.perf_counter() - t0)
# inputs owned by Python (NumPy), passed without copying
rng = np.random.default_rng(1)
a = [np.ascontiguousarray(rng.uniform(lo, hi, 1000)) for lo, hi in ((1e4, 1e5), (0.01, 0.03), (0, 84), (4e-5, 2e-4), (0.03, 0.08))]
rate = np.full(601, 0.03)
jl.run_arrays(*a, rate)
lat2 = []
for k in range(200):
    t0 = time.perf_counter(); r2 = np.asarray(jl.run_arrays(*a, rate)); lat2.append(time.perf_counter() - t0)
print(f"juliacall: import (starts Julia) {t_start:.2f} s; load model sources {t_load:.2f} s; first call {t_first:.2f} s")
print(f"re-run after a parameter change (1,000 policies x 600 months), Python -> Julia -> NumPy: median {np.median(lat) * 1e3:.2f} ms, max {max(lat) * 1e3:.2f} ms")
print(f"same with inputs passed as NumPy arrays from Python: median {np.median(lat2) * 1e3:.2f} ms; result type {type(r2).__name__}{r2.shape}")
