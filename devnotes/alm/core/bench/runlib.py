"""Shared benchmark helpers: package-call timing, phased runs, memory."""
from __future__ import annotations

import os
import resource
import time
from collections import defaultdict

import numpy as np

TIMED = defaultdict(float)       # inclusive: a wrapped call's time, nested wrapped calls included
SELF = defaultdict(float)        # exclusive: less the time of the wrapped calls it makes (the
COUNTS = defaultdict(int)        # tenth check's review: expected_ladder inside unit_table was
_STACK = []                      # counted twice); the sum of SELF is the time inside the library
OUTER = defaultdict(float)       # per key: the calls made outside every other wrapped call (FW-1's
                                 # ba5c2e1, the same fix; kept for its benches)


def _wrap(mod, name, key):
    f = getattr(mod, name)
    if getattr(f, '_timed', False):
        return

    def g(*a, **k):
        t0 = time.perf_counter()
        _STACK.append(0.0)
        try:
            return f(*a, **k)
        finally:
            dt = time.perf_counter() - t0
            inner = _STACK.pop()
            TIMED[key] += dt
            SELF[key] += dt - inner
            COUNTS[key] += 1
            if _STACK:
                _STACK[-1] += dt
            else:
                OUTER[key] += dt
    g._timed = True
    setattr(mod, name, g)


def instrument():
    """Time the package functions the Cells call (outermost call only counts once per key)."""
    import almcore.assetlib as al
    import almcore.marketlib as ml
    import almcore.marketlib.fixings as mf
    import almcore.portfoliolib as pl
    import almcore.mandate as md
    import almcore.portfoliolib.decision as dec
    for n in ('values', 'value_risk', 'receipts', 'reprice', 'take', 'merge'):
        _wrap(al, n, 'assetlib.' + n)
    _wrap(ml, 'make_context', 'marketlib.make_context')
    _wrap(mf, 'build', 'marketlib.fixings')
    for n in ('apply', 'funding_sale', 'receipts_ccy', 'trade_cash', 'mtm_by_netting'):
        _wrap(pl, n, 'portfoliolib.' + n)
    import almcore.portfoliolib.strategy as ps
    _wrap(md.Decisions, 'decide', 'mandate.decide')        # every decision (LP or rule)
    _wrap(ps.Strategy, 'reinvest', 'strategy.reinvest')    # monthly reinvestment plans
    _wrap(dec, 'unit_table', 'decision.unit_table')
    _wrap(dec, 'expected_ladder', 'decision.expected_ladder')   # (the buffer's cash flows too)
    import almcore.portfoliolib.buffers as bf
    _wrap(bf, 'bracket', 'buffers.bracket')


def package_seconds():
    """The time inside the package functions, each second counted once (= sum of SELF = sum
    of OUTER; summing TIMED double-counts nested calls)."""
    return sum(OUTER.values())


def reset():
    for d in (TIMED, SELF, COUNTS, OUTER):
        d.clear()


def peak_rss_mb():
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0


def rss_mb():
    with open('/proc/self/statm') as f:
        return int(f.read().split()[1]) * os.sysconf('SC_PAGE_SIZE') / 2**20


def run_phased(m, s, r, T, liab_closes=None, decision_every=12):
    """market -> liabilities -> opening book unit economics -> the run -> read-backs."""
    P = m.Path[s]
    L = P.Liabilities
    R = P.Run[r]
    ph = {}
    mem = {'start': rss_mb()}
    t0 = time.perf_counter()
    m.Path[s].scen_path()
    P.fixings()
    for a in range(T + 1):
        m.Path[s].Market[a, -1].context()
    ph['market'] = time.perf_counter() - t0
    mem['market'] = rss_mb()
    t0 = time.perf_counter()
    if hasattr(L, 'actual_sums'):
        L.actual_sums()
    closes = liab_closes if liab_closes is not None else \
        [t for t in range(-1, T - 1) if (t + 1) % decision_every == 0]
    for v in closes:
        L.value(v, -1)
        L.sensitivities(v)
        L.expected_flows(v)
    ph['liabilities'] = time.perf_counter() - t0
    mem['liabilities'] = rss_mb()
    pk0 = dict(TIMED)
    sk0 = dict(SELF)
    t0 = time.perf_counter()
    if 0 in R.opening()['q'] and R.shared(0):
        P.opening_R()
    ph['opening_R'] = time.perf_counter() - t0
    t0 = time.perf_counter()
    for t in range(R.v0(), R.last() + 1):
        R.cash(t)
        R.coll(t)
    ph['run'] = time.perf_counter() - t0
    ph['run_packages'] = {k: TIMED[k] - pk0.get(k, 0.0) for k in TIMED if TIMED[k] - pk0.get(k, 0.0) > 0}
    ph['run_packages_self'] = {k: SELF[k] - sk0.get(k, 0.0) for k in SELF if SELF[k] - sk0.get(k, 0.0) > 0}
    mem['run'] = rss_mb()
    t0 = time.perf_counter()
    rows = [R.month_row(t) for t in range(R.v0(), R.last() + 1)]
    ph['report'] = time.perf_counter() - t0
    ph['total'] = sum(v for k, v in ph.items() if isinstance(v, float))
    return ph, mem, rows, R


def summary(rows):
    bal = max(abs(x['value']) for x in rows if x['value'] == x['value'])
    return dict(months=len(rows), balance=bal,
                id_cash_max=max(max(abs(v) for v in x['id_cash']) for x in rows),
                id_value_max=max(abs(x['id_value']) for x in rows if x['id_value'] == x['id_value']),
                shortfall_months=sum(1 for x in rows if x['shortfall'] > 1e-9 * bal),
                sale_months=sum(1 for x in rows if x['units_sold'] > 0),
                live_min=min(x['live_packages'] for x in rows),
                live_max=max(x['live_packages'] for x in rows),
                live_median=float(np.median([x['live_packages'] for x in rows])),
                cohorts_max=max(x['cohorts'] for x in rows))
