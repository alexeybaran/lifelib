"""Asset kernel on MarketContext: W2-shaped snapshot (one fresh process per call).

    bench_kernel.py OUT_JSONL [N_BONDS]

Book: N fixed-rate bonds (default 10,000), all live, maturities 1..30 years, semiannual
coupons, ~31 live flows each, per unit of face; a third each discounted on USD.OIS,
A.CORP.USD and BBB.CORP.USD (spread roles: ZeroSpreaded over USD.OIS, Compounded Annual).
Market: two-currency G2++ set (6 curves, standard 30-node grid), path 0, as_of month 0.

Timed (min and median of 7 in-process repeats after one warm-up; the driver repeats the
process): context build; valuation with the per-month table (npv_months), with per-flow
interpolation (npv_months_interp) and on dates with an instrument spread (npv_dates);
the W2 risk set (base + 5 key rates + parallel + 2 spread buckets + FX + basis = 11 contexts,
table kernel).
"""
import json
import os
import resource
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, os.path.expanduser(os.environ.get('XMKT_PATH', str(HERE.parent))))
import assetkern  # noqa: E402
import marketlib  # noqa: E402
from scenariolib import schema as sc, g2pp  # noqa: E402

out = Path(sys.argv[1])
N = int(sys.argv[2]) if len(sys.argv) > 2 else 10_000
LIFELIB = HERE.parents[4]
XLSX = LIFELIB / 'lifelib' / 'libraries' / 'economic' / 'g2pp_input.xlsx'
par = dict(a=0.773, b=0.082, sigma=0.022, eta=0.0104, rho=-0.7)
dom = g2pp.G2ppFactors.simulate('USD', *g2pp.read_knots(XLSX, 'USD_BASE'), n_steps=12, n_scen=2,
                                seed=1, **par)
fo = g2pp.G2ppFactors.simulate('EUR', *g2pp.read_knots(XLSX, 'EUR_BASE'), n_steps=12, n_scen=2,
                               seed=2, **par)
sset = g2pp.two_currency(dom, fo, sc.standard_grid())
info = marketlib.SetInfo(sset)
path = sset.path(0)

rng = np.random.default_rng(5)
mat = rng.integers(12, 361, N)
cpn = rng.uniform(0.02, 0.06, N)
curves = np.array([info.role_index[r] for r in ('USD.OIS', 'A.CORP.USD', 'BBB.CORP.USD')],
                  dtype=np.int32)
curve = curves[np.arange(N) % 3]
row_ptr = [0]
fm, fa = [], []
for b in range(N):
    ms = np.arange(mat[b], 0, -6)[::-1]
    fm.extend(ms.tolist())
    a = np.full(len(ms), cpn[b] / 2)
    a[-1] += 1.0
    fa.extend(a.tolist())
    row_ptr.append(len(fm))
row_ptr = np.array(row_ptr, dtype=np.int64)
fm = np.array(fm, dtype=np.int32)
fa = np.array(fa)
fday = (np.round(fm * 365.0 / 12.0)).astype(np.int64)   # dates for the date kernel
nflows = len(fm)
outv = np.empty(N)
shocks = marketlib.standard_set(info)


def timeit(fn, reps=7):
    fn()
    ts = []
    for _ in range(reps):
        t0 = time.perf_counter()
        fn()
        ts.append(time.perf_counter() - t0)
    return min(ts), float(np.median(ts))


R = {}
R['ctx_build'] = timeit(lambda: marketlib.make_context(info, path, 0, None, 361))
ctx = marketlib.make_context(info, path, 0, None, 361)
R['npv_table'] = timeit(lambda: assetkern.npv_months(ctx, row_ptr, fm, fa, curve, outv))
v_table = outv.copy()


def fresh_table():
    c = marketlib.make_context(info, path, 0, None, 361)
    assetkern.npv_months(c, row_ptr, fm, fa, curve, outv)


R['ctx_plus_table_valuation'] = timeit(fresh_table)
R['npv_interp'] = timeit(lambda: assetkern.npv_months_interp(ctx, row_ptr, fm, fa, curve, outv))
v_interp = outv.copy()
c_disc = np.full(N, curves[0], np.int32)
R['npv_interp_disc_only'] = timeit(lambda: assetkern.npv_months_interp(ctx, row_ptr, fm, fa, c_disc, outv))
R['npv_table_disc_only'] = timeit(lambda: assetkern.npv_months(ctx, row_ptr, fm, fa, c_disc, outv))
zero_spread = np.zeros(N)
has = np.zeros(N, np.int8)
c_base = np.full(N, curves[0], np.int32)
R['npv_dates_spread'] = timeit(lambda: assetkern.npv_dates(
    ctx, row_ptr, fday, fa, c_base, np.full(N, 0.012), np.ones(N, np.int8), 1, 1, 0, outv))


def risk():
    vals = np.empty((len(shocks), N))
    for j, s in enumerate(shocks):
        c = marketlib.make_context(info, path, 0, s, 361)
        assetkern.npv_months(c, row_ptr, fm, fa, curve, vals[j])
    return vals


R['risk_11_contexts'] = timeit(risk)
vals = risk()
R.update(n_bonds=N, n_flows=nflows, n_shocks=len(shocks), shocks=[s.name() for s in shocks],
         table_vs_interp_max_rel=float(np.max(np.abs(v_table / v_interp - 1))),
         ns_per_flow_table=R['npv_table'][0] / nflows * 1e9,
         ns_per_flow_interp=R['npv_interp'][0] / nflows * 1e9,
         ns_per_flow_interp_disc_only=R['npv_interp_disc_only'][0] / nflows * 1e9,
         ns_per_flow_table_disc_only=R['npv_table_disc_only'][0] / nflows * 1e9,
         ns_per_flow_dates_spread=R['npv_dates_spread'][0] / nflows * 1e9,
         dv01_sum_parallel=float((vals[6] - vals[0]).sum()),
         dv01_sum_keyrates=float((vals[1:6] - vals[0]).sum()),
         marketlib=marketlib.context.__file__, peak_rss=resource.getrusage(
             resource.RUSAGE_SELF).ru_maxrss * 1024, load_avg=os.getloadavg()[0])
with open(out, 'a') as fh:
    fh.write(json.dumps(R) + '\n')
print(json.dumps({k: v for k, v in R.items() if k != 'shocks'}))
