"""Run the integrated model on any runtime (live modelx, exported, compiled) in phases, with
package calls timed, and collect the outputs used for parity, replay and the report.

Phases (each forces one component; later phases find earlier results cached):
  market    Scenarios: sets, the path, its fixing table, the base contexts of every node
  liab      Liabilities: Actual collect (payments), Valuation at every close x (base + 5 KR)
  assets0   Assets: cohort 0 receipts and values at every month (path-determined)
  run       Portfolio recursion (strategy, cohorts, candidate pools, collateral)
  report    Results rows and identities
Package time (kernels and array helpers called from Cells) is measured by wrapping the
module functions the Cells call; "cell layer" = run phase - package time inside it.
"""
from __future__ import annotations

import gc
import os
import resource
import time
from collections import defaultdict

import numpy as np

TIMED = defaultdict(float)
COUNTS = defaultdict(int)


def _wrap(mod, name, key):
    f = getattr(mod, name)
    if getattr(f, '_xint_timed', False):
        return

    def g(*a, **k):
        t0 = time.perf_counter()
        try:
            return f(*a, **k)
        finally:
            TIMED[key] += time.perf_counter() - t0
            COUNTS[key] += 1
    g._xint_timed = True
    setattr(mod, name, g)


def instrument():
    import almcore.assetlib as al
    import almcore.marketlib as ml
    import almcore.marketlib.fixings as mf
    import almcore.portfoliolib as pl
    for n in ('values', 'value_risk', 'receipts', 'reprice', 'take'):
        _wrap(al, n, 'assetlib.' + n)
    _wrap(ml, 'make_context', 'marketlib.make_context')
    _wrap(mf, 'build', 'marketlib.fixings')
    for n in ('apply', 'priority_sale', 'receipts_ccy', 'trade_cash', 'mtm_by_netting'):
        _wrap(pl, n, 'portfoliolib.' + n)


def reset():
    TIMED.clear()
    COUNTS.clear()


def peak_rss_mb():
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0


def rss_mb():
    with open('/proc/self/statm') as f:
        return int(f.read().split()[1]) * os.sysconf('SC_PAGE_SIZE') / 2**20


def run(m, s, T, n_keys=5):
    """Phased run of scenario s over T months.  Returns (timings, outputs)."""
    P, A, L, S = m.Portfolio[s], m.Assets[s], m.Liabilities[s], m.Scenarios
    closes = [t for t in range(-1, T - 1) if (t + 1) % 12 == 0]
    ph = {}
    mem = {'start': rss_mb()}
    t0 = time.perf_counter()
    S.path(s)
    S.fixings(s)
    for a in range(T + 1):
        m.Market[a, s, -1].context()
    ph['market'] = time.perf_counter() - t0
    mem['market'] = rss_mb()
    t0 = time.perf_counter()
    L.actual_sums()
    for v in closes:
        L.value(v, -1)
        for j in range(n_keys):
            L.value(v, j)
    ph['liab'] = time.perf_counter() - t0
    mem['liab'] = rss_mb()
    t0 = time.perf_counter()
    A.opening_R()
    for t in range(-1, T):
        A.opening_val(t)
    ph['assets0'] = time.perf_counter() - t0
    mem['assets0'] = rss_mb()
    pk0 = sum(TIMED.values())
    t0 = time.perf_counter()
    for t in range(T):
        P.cash(t)
        P.coll(t)
    ph['run'] = time.perf_counter() - t0
    ph['run_packages'] = sum(TIMED.values()) - pk0
    mem['run'] = rss_mb()
    t0 = time.perf_counter()
    R = m.Results[s]
    rows = [R.month_row(t) for t in range(T)]
    drows = [R.decision_row(t) for t in range(T) if P.is_decision(t)]
    fam = R.by_family(T - 1)
    ph['report'] = time.perf_counter() - t0
    ph['total'] = sum(v for k, v in ph.items() if k != 'run_packages')
    ph['_rss_mb'] = mem
    out = dict(rows=rows, decisions=drows, by_family=fam,
               cash=np.array([P.cash(t) for t in range(-1, T)]),
               coll=np.array([P.coll(t) for t in range(-1, T)]),
               value=np.array([P.value(t) for t in range(T)]),
               liab_value=np.array([L.value(v, -1) for v in closes]),
               liab_sens=np.array([L.sensitivities(v) for v in closes[1:]]),
               liab_pay=np.array([L.payment(t) for t in range(T)]),
               qty_last={int(d): np.asarray(u).copy() for d, u in P.qty(T - 1).items()})
    return ph, out


def trade_log(m, s, T):
    """Everything an independent replay needs, as plain arrays (no modelx, no kernel)."""
    P = m.Portfolio[s]
    books = P.books(T - 1)
    fix = m.Scenarios.fixings(s)
    log = dict(T=T, C=int(P.C), REP=int(P.REP),
               acc=[np.asarray(P.acc(t)).copy() for t in range(T)],
               coll_acc=[np.asarray(P.coll_acc(t)).copy() for t in range(T)],
               liab=[float(P.liab_payment(t)[P.REP]) for t in range(T)],
               fix_table=np.asarray(fix.table).copy(), fix_base=int(fix.base),
               books={int(d): dict({k: np.asarray(v).copy() for k, v in b.a.items()},
                                   pk_lo=b.pk_lo.copy(), pk_leg=b.pk_leg.copy(),
                                   pk_ratio=b.pk_ratio.copy(), pk_last_pay=b.pk_last_pay.copy(),
                                   pk_netting=b.pk_netting.copy())
                      for d, b in books.items()},
               opening_qty={int(d): np.asarray(u).copy() for d, u in P.qty(-1).items()},
               cash0=np.asarray(P.cash(-1)).copy(), coll0=np.asarray(P.coll(-1)).copy(),
               dates=[int(P.ctx(t).date) for t in range(T)], trades={},
               closing=dict(cash=np.asarray(P.cash(T - 1)).copy(),
                            coll=np.asarray(P.coll(T - 1)).copy(),
                            qty={int(d): np.asarray(u).copy() for d, u in P.qty(T - 1).items()}))
    for t in range(T):
        pl = P.trades(t)
        if pl['dq'] or pl['conv'].any() or pl['cost']:
            log['trades'][t] = dict(
                dq={int(d): np.asarray(u).copy() for d, u in pl['dq'].items()},
                lv={int(d): np.asarray(P.val(d, t).lv).copy() for d in pl['dq']},
                conv=np.asarray(pl['conv']).copy(), cost_trades=float(pl['cost_trades']))
        log.setdefault('mtm_post', []).append(np.asarray(P.mtm_post(t)).copy())
    return log


def summary(out):
    rows = out['rows']
    bal = max(abs(r['value']) for r in rows)
    return dict(
        months=len(rows), balance=bal,
        id_cash_max=max(max(abs(x) for x in r['id_cash']) for r in rows),
        id_value_max=max(abs(r['id_value']) for r in rows),
        id_parts_max=max(abs(r['id_parts']) for r in rows),
        id_coll_max=max(abs(r['id_coll']) for r in rows),
        id_units_max=max(r['id_units'] for r in rows),
        shortfall_months=sum(1 for r in rows if r['shortfall'] > 1e-9 * bal),
        max_shortfall=max(r['shortfall'] for r in rows),
        sale_months=sum(1 for r in rows if r['units_sold'] > 0),
        max_live_packages=max(r['live_packages'] for r in rows),
        max_live_flows=max(r['live_flows'] for r in rows),
        max_cohorts=max(r['cohorts'] for r in rows),
        final_value=rows[-1]['value'])
