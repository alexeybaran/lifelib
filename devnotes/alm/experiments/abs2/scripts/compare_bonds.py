"""Like-for-like: the ABS loan kernel against the X-INT bond leg kernel, in ONE process,
alternating, min of repeats (one thread; run pinned: taskset -c 0).

usage: python scripts/compare_bonds.py [N] [--repeats 15] [--v 0] [--kernels fused,tables]
Loans: the standard 10,000-loan pool from its state at month v; value only = the base view
(fused1; the spread bump of a tranche reuses the flows); value + key-rate risk = the six views of
the date (base + 5 key rates) in one call, fused or rate tables + generic engine.
Bonds: N fixed-rate bonds with the pool's coupons and remaining months (30-year bonds seasoned
like the loans), (a) monthly pay, (b) semi-annual pay, valued by legkern.leg_value_risk on
MarketContexts built from the same date views (monthly nodes, linear zero rates):
  value-only     one pass per view (6 contexts) + one spread-bumped pass (z-spread + 1bp)
  value + risk   one pass on the base context with the five key-rate shocks analytic (sparse)
                 + one spread-bumped pass
Each repeat builds fresh contexts (empty discount memo) untimed. Prints one JSON line per row.
"""
import argparse
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import env  # noqa: E402

env.use_lib(True)
sys.path.insert(0, str(env.BUILD / f'almcore{env.TAG}'))

import numpy as np                              # noqa: E402
import market as M                              # noqa: E402
import params as P                              # noqa: E402
import pool as PL                               # noqa: E402
from loanlib import api                         # noqa: E402
from almcore.assetlib import legkern            # noqa: E402
from almcore.marketlib.context import MarketContext   # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument('n', type=int, nargs='?', default=10000)
ap.add_argument('--repeats', type=int, default=15)
ap.add_argument('--v', type=int, default=0)
ap.add_argument('--kernels', default='fused1,fused,tables')
args = ap.parse_args()
assert legkern.__file__.endswith('.so'), legkern.__file__

pool = PL.make_pool(args.n)
lnp = M.curves(1)
v = args.v
views = M.date_views(lnp, v)
mrv, idxv = np.ascontiguousarray(views[:, 0]), np.ascontiguousarray(views[:, 1])
cp = np.array([P.PREPAY[k] for k in P.PREPAY_ORDER])
cd = np.array([P.DEFAULT[k] for k in P.DEFAULT_ORDER])
cs = np.array([P.SEVERITY[k] for k in P.SEVERITY_ORDER])
if v == 0:
    st = api.fresh_state(pool, P.LAG)
    loans = pool
else:
    mr, idx, _ = M.view(lnp, -1)
    _, est, bst = api.project_fused(pool, 0, api.fresh_state(pool, P.LAG), mr[None], idx[None],
                                    cp, cd, cs, P.LAG, save_v=(v,))
    live = np.nonzero(est[:, 0, 0] > 0)[0]
    loans = api.take(pool, live)
    st = api.state_at(est, bst, 0, live)
remaining = np.minimum(loans['term'] - loans['age0'], P.N_MONTHS) - v
remaining = np.maximum(remaining, 0)
loan_months = int(remaining.sum())


# ------------------------------------------------------------------ bonds and contexts

def book(step, zs=0.0):
    """Fixed bonds: coupon cpn0, remaining months as the loans, a flow every `step` months
    (the last one at maturity), per unit of notional."""
    lo, day, month, amt = [0], [], [], []
    for r, c in zip(remaining, loans['cpn0']):
        ms = list(range(int(r), 0, -step))[::-1]      # flows at maturity and every step before
        prev = 0
        for m in ms:
            a = c * (m - prev) / 12.0
            if m == r:
                a += 1.0
            day.append(int(round(m * 365.0 / 12.0)))
            month.append(m)
            amt.append(a)
            prev = m
        lo.append(len(day))
    nf, nl = len(day), len(lo) - 1
    i32 = lambda x: np.asarray(x, dtype=np.int32)
    return legkern.Book({
        'cf_lo': np.asarray(lo, dtype=np.int64), 'lg_ccy': i32(np.zeros(nl)),
        'lg_disc': i32(np.zeros(nl)), 'lg_proj': i32(-np.ones(nl)), 'lg_index': i32(np.zeros(nl)),
        'lg_zs': np.full(nl, zs), 'cf_kind': i32(np.zeros(nf)), 'cf_date': i32(day),
        'cf_month': i32(month), 'cf_amount': np.asarray(amt), 'cf_nominal': np.ones(nf),
        'cf_accrual_period': np.zeros(nf), 'cf_gearing': np.zeros(nf), 'cf_spread': np.zeros(nf),
        'cf_fixing_date': i32(np.zeros(nf)), 'cf_index_start': i32(np.zeros(nf)),
        'cf_index_end': i32(np.zeros(nf)), 'cf_index_tau': np.ones(nf)}), nf


GRID = np.arange(1, 481) / 12.0


def context(x, zs_book=None):
    """MarketContext of date view x (0 base, 1..5 key rates): one discount curve, zero rates
    at monthly nodes from ln P(v, v + tau)."""
    lnp_v = views[x, 2]                      # ln P(v, w), w = v..360
    # the view's curve beyond month 360 - v: from the date's own curve lnp[v] (shocked)
    c = lnp[v].copy()
    if x > 0:
        tau = np.arange(c.size) / 12.0
        c = c - P.BP * M.kr_weight(x - 1, tau) * tau
    z = -c[1:481] / GRID
    zero = np.ascontiguousarray(z[None, :])
    i1 = np.zeros(1, dtype=np.int32)
    return MarketContext(v, GRID.copy(), zero, 0, i1.copy(), i1.copy(), i1.copy(), i1.copy(),
                         np.ones(1), np.zeros(1), np.zeros((1, 1), dtype=np.int32),
                         np.ascontiguousarray(zero[None, :, :]), np.zeros(1, dtype=np.int32),
                         0, None, None, None, date=0, memo_days=366 * 31)


def kr_shocks():
    J = P.N_KR
    kr_tab = -np.ones((1, J), dtype=np.int32)
    for j in range(J):
        kr_tab[0, j] = j
    return legkern.Shocks(np.zeros(J, np.int32), np.arange(J, dtype=np.int32),
                          -np.ones(J, np.int32), -np.ones(J, np.int32), np.full(J, P.BP),
                          np.asarray(P.KR_YEARS, dtype=float), kr_tab, -np.ones(1, np.int32))


EMPTY = legkern.Shocks(np.zeros(0, np.int32), np.zeros(0, np.int32), np.zeros(0, np.int32),
                       np.zeros(0, np.int32), np.zeros(0), np.zeros(0),
                       -np.ones((1, 1), np.int32), -np.ones(1, np.int32))
KR = kr_shocks()
books = {'monthly': book(1), 'semiannual': book(6)}
spread_books = {}


def bump_book(name):
    """The same book with lg_zs = 1bp (the spread-bumped pass)."""
    step = 1 if name == 'monthly' else 6
    return book(step, P.BP)[0]


for name in books:
    spread_books[name] = bump_book(name)
NL = len(remaining)


def run_bonds(name, risk, ctxs):
    bk, nf = books[name]
    out_v = np.zeros(NL)
    scr = np.zeros((6, 16))
    iscr = np.zeros((6, 16), dtype=np.int32)
    if risk:
        out_k = np.zeros((NL, P.N_KR))
        legkern.leg_value_risk(bk, ctxs[0], KR, 0, NL, True, out_v, out_k, scr, iscr)
    else:
        out_k = np.zeros((NL, 1))
        for x in range(6):
            legkern.leg_value_risk(bk, ctxs[x], EMPTY, 0, NL, False, out_v, out_k, scr, iscr)
    legkern.leg_value_risk(spread_books[name], ctxs[6], EMPTY, 0, NL, False, out_v, out_k, scr,
                           iscr)
    return out_v


def fresh_contexts():
    return [context(x) for x in range(6)] + [context(0)]


def run_loans(kind):
    if kind == 'fused1':          # value only: the base view (the spread bump reuses its flows)
        return api.project_fused(loans, v, st, mrv[:1], idxv[:1], cp, cd, cs, P.LAG, chunk=256)[0]
    if kind == 'fused':
        return api.project_fused(loans, v, st, mrv, idxv, cp, cd, cs, P.LAG, chunk=256)[0]
    return api.project_split(loans, v, st, mrv, idxv, cp, cd, cs, P.LAG, chunk=256)[0]


CASES = [('loans ' + k, (lambda k=k: run_loans(k)), None) for k in args.kernels.split(',')]
for name in books:
    CASES.append((f'bonds {name} value-only', None, (name, False)))
    CASES.append((f'bonds {name} value+risk', None, (name, True)))
best = {c[0]: float('inf') for c in CASES}
for rep in range(args.repeats + 1):
    for label, f, b in CASES:
        if b is not None:
            ctxs = fresh_contexts()
            t0 = time.perf_counter()
            run_bonds(b[0], b[1], ctxs)
        else:
            t0 = time.perf_counter()
            f()
        dt = time.perf_counter() - t0
        if rep > 0:
            best[label] = min(best[label], dt)
for label, f, b in CASES:
    t = best[label]
    if b is None:
        steps, views_n = loan_months, (1 if label.endswith('fused1') else 6)
    else:
        steps = books[b[0]][1]
        views_n = 7 if not b[1] else 1 + P.N_KR + 1     # value-only: 6 + spread; risk: base, 5 KR, spread
    print(json.dumps({'case': label, 'n': NL, 'v': v, 'steps': steps, 'views': views_n,
                      'wall_min': t, 'us_per_instrument': 1e6 * t / NL,
                      'ns_per_step_view': 1e9 * t / (steps * views_n),
                      'repeats': args.repeats, 'load': env.load()[0]}), flush=True)
