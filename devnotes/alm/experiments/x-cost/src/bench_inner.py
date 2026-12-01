"""H3 probe: one SBA-like inner trial (run-off of N instruments over `months`, pro-rata sales to
cover liability outgo) computed by compiled Cells calling the kernel through Python calls, by
exported Cells, and by one native C loop (xc_bond.trial_native) doing the same arithmetic.

    python bench_inner.py BUILD_DIR EXT_DIR OUT.json [N] [months] [repeats]
Per month the Cells make 3 kernel calls with array hand-off (row_dot x2, scale_into) + np.empty.
"""
import json, sys, time
import numpy as np

build, ext, out = sys.argv[1:4]
N = int(sys.argv[4]) if len(sys.argv) > 4 else 5000
M = int(sys.argv[5]) if len(sys.argv) > 5 else 600
REP = int(sys.argv[6]) if len(sys.argv) > 6 else 7
sys.path[:0] = [ext, build]
from common import env, summary  # noqa
import xc_bond as xb  # noqa
LIAB0 = 0.004 * N
res = {'env': env(), 'instruments': N, 'months': M, 'repeats': REP, 'liab0': LIAB0,
       'kernel_calls_per_month': {'row_dot': 2, 'scale_into': 1, 'np.empty': 1}}

t = time.perf_counter(); book = xb.sample_book(N, 1); res['book_build_s'] = time.perf_counter() - t
t = time.perf_counter(); Rm = xb.receipts_matrix(book, M); res['receipts_matrix_s'] = time.perf_counter() - t
t = time.perf_counter(); Vm = xb.value_matrix(book, xb.sample_curve(), M); res['value_matrix_s'] = time.perf_counter() - t
flows_active = sum(int((book.flow_month_a > m).sum()) for m in range(0, M, 12)) * 12
res['value_matrix_ns_per_active_flow'] = res['value_matrix_s'] * 1e9 / flows_active
bs = [1.0 + 0.01 * k for k in range(REP + 1)]
ts = []; native = {}
for b in bs:
    t = time.perf_counter(); native[b] = xb.trial_native(Rm, Vm, b, LIAB0, M); ts.append(time.perf_counter() - t)
res['native'] = {'ms_per_trial': summary(ts[1:], 1e3), 'us_per_month': summary(ts[1:], 1e6 / M),
                 'warmup_ms': ts[0] * 1e3}
if hasattr(xb, 'trial_native_alloc'):
    ts = []
    for b in bs:
        t = time.perf_counter(); v = xb.trial_native_alloc(Rm, Vm, b, LIAB0, M); ts.append(time.perf_counter() - t)
        assert v == native[b]
    res['native_alloc'] = {'ms_per_trial': summary(ts[1:], 1e3), 'us_per_month': summary(ts[1:], 1e6 / M)}
for pkg in ('xcost_nomx_cy', 'xcost_nomx'):
    mod = __import__(pkg)
    m = type(mod.mx_model)()
    I = m.Inner
    I.n_inst = N; I.months = M; I.liab0 = LIAB0
    t = time.perf_counter(); I.R(); I.V(); pass1 = time.perf_counter() - t
    ts = []; vals = {}
    for b in bs:
        t = time.perf_counter(); vals[b] = I.min_cash(b); ts.append(time.perf_counter() - t)
    diff = max(abs(vals[b] - native[b]) / max(1.0, abs(native[b])) for b in bs)
    sales = sum(1 for u in range(M) if I.sale_frac(u, bs[-1]) > 0)
    res['compiled' if pkg.endswith('_cy') else 'exported'] = {
        'pass1_R_V_s': pass1, 'ms_per_trial': summary(ts[1:], 1e3),
        'us_per_month': summary(ts[1:], 1e6 / M), 'warmup_ms': ts[0] * 1e3,
        'max_rel_diff_vs_native': diff, 'months_with_sales': sales,
        'min_cash': vals[bs[-1]]}
    del m, I
json.dump(res, open(out, 'w'), indent=1)
print(json.dumps({k: res[k] for k in ('native', 'compiled', 'exported')}, default=float)[:1500])
print('value_matrix ns/flow', res['value_matrix_ns_per_active_flow'])
