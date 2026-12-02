"""What valuing the tranche cash costs: the model's Cells discounting (Waterfall.pv / Date.pv_x)
against X-INT's leg kernel (legkern.leg_value_risk on MarketContexts), one process, alternating,
min of repeats (run pinned: taskset -c 0). Cost only: the core's market context is not
integrated (it follows CORE-1).

usage: python scripts/discount_cost.py [N] [--repeats 15] [--date 5]
The compiled model at date d (v = 12 d) with the tranche cash of every view computed first
(untimed). Timed:
  cells        4 tranches x (6 views + the spread-bumped base) = 28 pv calls, each a loop over
               the months after v (fresh bump values so that nothing is cached but the cash)
  cells shared the same through Date.pv_x from the base view's cash (project once, discount many)
  leg 7 passes 4 legs (the base view's cash per unit face) on the 6 views' contexts + spread pass
  leg risk     one pass with the five key rates analytic + the spread pass
"""
import argparse
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import runtime  # noqa: E402

env = runtime.env
sys.path.insert(0, str(env.BUILD / f'almcore{env.TAG}'))

import numpy as np                              # noqa: E402
import market as M                              # noqa: E402
import params as P                              # noqa: E402
import pool as PL                               # noqa: E402
from almcore.assetlib import legkern            # noqa: E402
from almcore.marketlib.context import MarketContext   # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument('n', type=int, nargs='?', default=10000)
ap.add_argument('--repeats', type=int, default=15)
ap.add_argument('--date', type=int, default=5)
args = ap.parse_args()

R = runtime.Runtime('compiled')
pool = PL.make_pool(args.n)
pool['kind'][:] = 0
m = R.fresh(pool, terms={'tr_float': (0, 0, 0, 0)}, prepay_model=1)
p = m.Path[1]
d = args.date
v = P.VDATES[d]
D = p.Date[d]                    # a Direct item: its views are kept
D.vk()
ntr = len(P.TR_SHARE)
for x in range(6):               # every view's waterfall computed (untimed)
    for j in range(ntr):
        D.View[x].pv(j, 0.0)
assert all(D.same_wf(x) for x in range(1, 6))
P0 = float(pool['bal0'].sum())
lnp = M.curves(1)
cash = np.array([[D.View[0].cash(w, j) for w in range(v + 1, P.NW)] for j in range(ntr)])
months = np.arange(1, P.NW - v)
nflows = int((cash != 0.0).sum())

GRID = np.arange(1, 481) / 12.0


def context(x):
    c = lnp[v].copy()
    if x > 0:
        tau = np.arange(c.size) / 12.0
        c = c - P.BP * M.kr_weight(x - 1, tau) * tau
    zero = np.ascontiguousarray((-c[1:481] / GRID)[None, :])
    i1 = np.zeros(1, dtype=np.int32)
    return MarketContext(v, GRID.copy(), zero, 0, i1.copy(), i1.copy(), i1.copy(), i1.copy(),
                         np.ones(1), np.zeros(1), np.zeros((1, 1), dtype=np.int32),
                         np.ascontiguousarray(zero[None, :, :]), np.zeros(1, dtype=np.int32),
                         0, None, None, None, date=0, memo_days=366 * 31)


def book(bump):
    lo, day, mon, amt = [0], [], [], []
    for j in range(ntr):
        for mm, c in zip(months, cash[j]):
            if c != 0.0:
                day.append(int(round(mm * 365.0 / 12.0)))
                mon.append(int(mm))
                amt.append(c / (P.TR_SHARE[j] * P0))
        lo.append(len(day))
    nf, nl = len(day), ntr
    i32 = lambda a: np.asarray(a, dtype=np.int32)
    return legkern.Book({
        'cf_lo': np.asarray(lo, dtype=np.int64), 'lg_ccy': i32(np.zeros(nl)),
        'lg_disc': i32(np.zeros(nl)), 'lg_proj': i32(-np.ones(nl)), 'lg_index': i32(np.zeros(nl)),
        'lg_zs': np.asarray(P.TR_DSPREAD, float) + bump, 'cf_kind': i32(np.zeros(nf)),
        'cf_date': i32(day), 'cf_month': i32(mon), 'cf_amount': np.asarray(amt),
        'cf_nominal': np.ones(nf), 'cf_accrual_period': np.zeros(nf), 'cf_gearing': np.zeros(nf),
        'cf_spread': np.zeros(nf), 'cf_fixing_date': i32(np.zeros(nf)),
        'cf_index_start': i32(np.zeros(nf)), 'cf_index_end': i32(np.zeros(nf)),
        'cf_index_tau': np.ones(nf)})


J = P.N_KR
kr_tab = -np.ones((1, J), dtype=np.int32)
kr_tab[0, :] = np.arange(J)
KR = legkern.Shocks(np.zeros(J, np.int32), np.arange(J, dtype=np.int32), -np.ones(J, np.int32),
                    -np.ones(J, np.int32), np.full(J, P.BP), np.asarray(P.KR_YEARS, dtype=float),
                    kr_tab, -np.ones(1, np.int32))
EMPTY = legkern.Shocks(np.zeros(0, np.int32), np.zeros(0, np.int32), np.zeros(0, np.int32),
                       np.zeros(0, np.int32), np.zeros(0), np.zeros(0),
                       -np.ones((1, 1), np.int32), -np.ones(1, np.int32))
BK, BKS = book(0.0), book(P.BP)
scr, iscr = np.zeros((6, 16)), np.zeros((6, 16), dtype=np.int32)
tick = [0]


def cells(shared):
    tick[0] += 1
    e = 1e-13 * tick[0]                       # a new bump: only the cash is cached
    out = np.zeros((ntr, 7))
    for x in range(6):
        for j in range(ntr):
            out[j, x] = (D.pv_x(x, j, e) if shared and x > 0 else D.View[x].pv(j, e))
    for j in range(ntr):
        out[j, 6] = D.View[0].pv(j, P.BP + e)
    return out


def leg(risk, ctxs):
    out_v = np.zeros(ntr)
    out_k = np.zeros((ntr, J if risk else 1))
    vals = np.zeros((ntr, 7))
    if risk:
        legkern.leg_value_risk(BK, ctxs[0], KR, 0, ntr, True, out_v, out_k, scr, iscr)
        vals[:, 0] = out_v
    else:
        for x in range(6):
            out_v[:] = 0.0
            legkern.leg_value_risk(BK, ctxs[x], EMPTY, 0, ntr, False, out_v, out_k, scr, iscr)
            vals[:, x] = out_v
    out_v[:] = 0.0
    legkern.leg_value_risk(BKS, ctxs[6], EMPTY, 0, ntr, False, out_v, out_k, scr, iscr)
    vals[:, 6] = out_v
    return vals


ref = cells(False)
lv = leg(False, [context(x) for x in range(6)] + [context(0)])
agree = float(np.abs(lv - ref).max())
CASES = ['cells', 'cells shared', 'leg 7 passes', 'leg risk']
best = {c: float('inf') for c in CASES}
for _ in range(args.repeats):
    for c in CASES:
        ctxs = [context(x) for x in range(6)] + [context(0)] if c.startswith('leg') else None
        t = time.perf_counter()
        if c == 'cells':
            cells(False)
        elif c == 'cells shared':
            cells(True)
        else:
            leg(c == 'leg risk', ctxs)
        best[c] = min(best[c], time.perf_counter() - t)
for c in CASES:
    print(json.dumps({'case': c, 'v': v, 'tranches': ntr, 'flows': nflows, 'wall_min': best[c],
                      'us_per_tranche_view': 1e6 * best[c] / (ntr * 7),
                      'ns_per_flow_view': 1e9 * best[c] / (nflows * 7),
                      'value_agreement_cells_vs_leg': agree, 'repeats': args.repeats,
                      'load': env.load()[0]}), flush=True)
