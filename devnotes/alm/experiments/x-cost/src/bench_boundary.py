"""Task 2: ns per boundary call, from a compiled Cell, from exported Python, and from a cimport caller.

    python bench_boundary.py BUILD_DIR EXT_DIR OUT.json [n_calls] [repeats]
BUILD_DIR holds xcost_nomx (exported) and xcost_nomx_cy (compiled); EXT_DIR the kernel .so files.
Each loop Cell makes n_calls calls; the loop Cell is called with a new `rep` per repeat (cache miss).
"""
import json, sys, time
import numpy as np

build, ext, out = sys.argv[1:4]
N = int(float(sys.argv[4])) if len(sys.argv) > 4 else 1_000_000
R = int(sys.argv[5]) if len(sys.argv) > 5 else 9
sys.path[:0] = [ext, build]
from common import env, summary  # noqa
import xc_boundary, xc_caller    # noqa
assert xc_boundary.__file__.endswith('.so') and xc_caller.__file__.endswith('.so')

SHAPES = ['base', 'dd', 'mv', 'meth', 'attr', 'make', 'dd_f', 'mv_f', 'meth_f', 'attr_f', 'make_f']
res = {'env': env(), 'n_calls': N, 'repeats': R, 'vec_len': 16, 'ns_per_call': {}}


def run_model(pkg, label):
    mod = __import__(pkg)
    m = mod.mx_model
    B = m.Boundary
    B.n_calls = N
    assert B.n_calls == N
    out = {}
    for shape in SHAPES:
        cell = getattr(B, 'loop_' + shape)
        t = time.perf_counter(); v0 = cell(0); warm = time.perf_counter() - t
        ts = []
        for rep in range(1, R + 1):
            t = time.perf_counter(); v = cell(rep); ts.append(time.perf_counter() - t)
        out[shape] = {'warmup_ns': warm / N * 1e9, **summary(ts, 1e9 / N), 'value': v}
    return out


def run_caller():
    x = np.ones(16); o = np.zeros(16); r = xc_boundary.make_rec(0.5, 2.0, 3)
    fns = {'base': lambda: xc_caller.loop_base(N), 'dd': lambda: xc_caller.loop_dd(N),
           'mv': lambda: xc_caller.loop_mv(N, x, o), 'mv_obj': lambda: xc_caller.loop_mv_obj(N, x, o),
           'meth': lambda: xc_caller.loop_meth(N, r), 'attr': lambda: xc_caller.loop_attr(N, r),
           'make': lambda: xc_caller.loop_make(N)}
    out = {}
    for k, f in fns.items():
        t = time.perf_counter(); f(); warm = time.perf_counter() - t
        ts = []
        for _ in range(R):
            t = time.perf_counter(); v = f(); ts.append(time.perf_counter() - t)
        out[k] = {'warmup_ns': warm / N * 1e9, **summary(ts, 1e9 / N), 'value': v}
    return out


res['ns_per_call']['cimport_caller'] = run_caller()
res['ns_per_call']['compiled_cell'] = run_model('xcost_nomx_cy', 'compiled')
res['ns_per_call']['exported_python'] = run_model('xcost_nomx', 'exported')
import xcost_nomx_cy._mx_classes as C  # noqa
assert C.__file__.endswith('.so')
json.dump(res, open(out, 'w'), indent=1)
for k, d in res['ns_per_call'].items():
    print(k, {s: round(v['median'], 1) for s, v in d.items()})
