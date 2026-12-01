"""Task 3: bond batch kernel on a sustained active book; direct, and from Cells (compiled, exported).

    python bench_kernel.py BUILD_DIR EXT_DIR OUT.json [repeats]
"""
import json, sys, time
import numpy as np

build, ext, out = sys.argv[1:4]
R = int(sys.argv[4]) if len(sys.argv) > 4 else 9
sys.path[:0] = [ext, build]
from common import env, summary  # noqa
import xc_bond as xb, bond_oracle as orc  # noqa
assert xb.__file__.endswith('.so')

res = {'env': env(), 'repeats': R, 'books': {}}
c = xb.sample_curve()
for N in (5000, 10000):
    b = xb.sample_book(N, 1)
    d = {'instruments': N, 'active': N, 'flows': b.nnz, 'flows_per_instrument': b.nnz / N,
         'grid_points': c.ng, 'shocks': c.nshock}
    ov = orc.values(b.row_ptr_a, b.flow_month_a, b.flow_amt_a, c.grid_a, c.ld_a)
    orr = orc.risk(b.row_ptr_a, b.flow_month_a, b.flow_amt_a, c.grid_a, c.ld_a, c.dld_a)
    o = np.empty(N); r = np.empty((N, 14))
    for name, fn, buf in (('values', xb.values, o), ('risk', xb.risk, r),
                          ('values_tab', xb.values_tab, o), ('risk_tab', xb.risk_tab, r)):
        ts = []
        t = time.perf_counter(); fn(b, c, 0, buf); warm = time.perf_counter() - t
        for _ in range(R):
            t = time.perf_counter(); cnt = fn(b, c, 0, buf); ts.append(time.perf_counter() - t)
        assert cnt == b.nnz
        if name.startswith('values'):
            err = float(np.max(np.abs(buf - ov) / ov))
        else:
            err = float(np.max(np.abs(buf - orr)) / np.max(ov))
        d[name] = {'ms': summary(ts, 1e3), 'ns_per_flow': summary(ts, 1e9 / b.nnz),
                   'warmup_ms': warm * 1e3, 'max_rel_err_vs_oracle': err}
    for pkg in ('xcost_nomx_cy', 'xcost_nomx'):
        mod = __import__(pkg)
        m = type(mod.mx_model)()
        K = m.Kernel
        K.n_inst = N
        cells = {}
        for name in ('values', 'risk', 'values_tab', 'risk_tab'):
            cell = getattr(K, name)
            t = time.perf_counter(); cell(0); warm = time.perf_counter() - t
            ts = []
            for rep in range(1, R + 1):
                t = time.perf_counter(); v = cell(rep); ts.append(time.perf_counter() - t)
            ref = ov if name.startswith('values') else orr
            err = float(np.max(np.abs(np.asarray(v) - ref)) / np.max(ov))
            cells[name] = {'ms': summary(ts, 1e3), 'warmup_ms_incl_book_build': warm * 1e3,
                           'max_err_vs_oracle_rel_to_max_value': err}
        d['cell_' + ('compiled' if pkg.endswith('_cy') else 'exported')] = cells
    res['books'][N] = d
    print(N, b.nnz, {k: round(d[k]['ms']['median'], 3) for k in ('values', 'risk', 'values_tab', 'risk_tab')},
          {k: round(d[k]['ns_per_flow']['median'], 2) for k in ('values', 'risk', 'values_tab', 'risk_tab')},
          {k: round(v['ms']['median'], 3) for k, v in d['cell_compiled'].items()},
          {k: round(v['ms']['median'], 3) for k, v in d['cell_exported'].items()}, flush=True)
json.dump(res, open(out, 'w'), indent=1)
