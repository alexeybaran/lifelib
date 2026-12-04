"""W1 with ABS (3): one run phased as abs3/bench/w1abs.py's ``run`` (market, liabilities, the
ABS supplier = ``Path.Supplier.tables()`` over every deal, the portfolio run, the read-back),
with the attribution's instrumentation (library + ABS kernels; Cell counters on the exported
package).  One JSON line.

usage: python abs_run.py DIR PACKAGE RUN MODE [--bind W1ABSDIR] [--abs-only]
  DIR / PACKAGE / --bind as w1abs.py (compiled: DIR = the small compiled model, --bind the
  W1-ABS export); MODE plain | lib | cells (cells: exported only); --abs-only stops after
  the supplier (the exported model's Cell counts of the supplier)
"""
import json
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
os.environ.setdefault('ABS3_BUILD', '/root/alm_build/perf/abs3')
os.environ.setdefault('ALM_BUILD', '/root/alm_build/perf')
sys.path.insert(0, str(HERE.parent / 'abs3'))
import abs3_path  # noqa: E402,F401
sys.path.insert(0, str(HERE.parent / 'abs3' / 'bench'))
sys.path.insert(0, str(HERE.parent / 'core' / 'bench'))
sys.path.insert(1, str(HERE))

import numpy as np  # noqa: E402

import instr  # noqa: E402
import w1abs  # noqa: E402
import runlib as RL  # noqa: E402


def snap():
    d = {k: (r.n, r.excl, r.items, r.x, list(r.fam)) for k, r in instr.REC.items()}
    d['__bookkeeping__'] = (1, instr.OVER[0], 0, 0, [0] * len(instr.FAMILIES))
    return d


def diff(a, b):
    out = {}
    for k, v in b.items():
        u = a.get(k, (0, 0.0, 0, 0, [0] * len(instr.FAMILIES)))
        if k == '__bookkeeping__':
            out[k] = dict(calls=0, excl_s=v[1] - u[1], items=0, x=0)
            continue
        if v[0] - u[0]:
            d = dict(calls=v[0] - u[0], excl_s=v[1] - u[1], items=v[2] - u[2], x=v[3] - u[3])
            fam = [x - y for x, y in zip(v[4], u[4])]
            if any(fam):
                d['items_by_family'] = dict(zip(instr.FAMILIES, fam))
            out[k] = d
    return out


def main():
    a = sys.argv
    folder, pkg, r, mode = a[1], a[2], int(a[3]), a[4]
    bind = a[a.index('--bind') + 1] if '--bind' in a else None
    abs_only = '--abs-only' in a
    if mode != 'plain':
        instr.library(raw=True)
        instr.abs_kernels(raw=True)
    t0 = time.perf_counter()
    m = w1abs.load_model(folder, pkg, bind)
    load_s = time.perf_counter() - t0
    ncells = 0
    if mode == 'cells':
        ncells = instr.cells(pkg)
    T = int(m.Path.horizon)
    P = m.Path[0]
    ph, recs = {}, {}

    def step(name, fn):
        instr.PHASE[0] = name
        s0 = snap() if mode != 'plain' else None
        t0 = time.perf_counter()
        fn()
        ph[name] = time.perf_counter() - t0
        if mode != 'plain':
            recs[name] = diff(s0, snap())

    def market():
        P.scen_path()
        P.fixings()
        for x in range(T + 1):
            P.Market[x, -1].context()

    L = P.Liabilities

    def liab():
        if hasattr(L, 'actual_sums'):
            L.actual_sums()
        for v in [t for t in range(-1, T - 1) if (t + 1) % 12 == 0]:
            L.value(v, -1)
            L.sensitivities(v)
            L.expected_flows(v)

    tabs = {}

    def supplier():
        tabs.update(P.Supplier.tables())

    R = P.Run[r]

    def run():
        for t in range(R.v0(), R.last() + 1):
            R.cash(t)
            R.coll(t)

    rows = []

    def report():
        rows.extend(R.month_row(t) for t in range(R.v0(), R.last() + 1))

    step('market', market)
    if not abs_only:
        step('liabilities', liab)
    step('abs', supplier)
    if not abs_only:
        step('run', run)
        step('report', report)
    ph['total'] = sum(ph.values())
    res = dict(folder=folder, pkg=pkg, run=r, mode=mode, bind=bind, abs_only=abs_only, T=T,
               load_s=load_s, cells_wrapped=ncells, phases=ph, phase_records=recs)
    if mode != 'plain':
        res['instr'] = instr.dump()
    res['peak_rss_mb'] = RL.peak_rss_mb()
    # structure: deals, loans, nodes per deal, views per node, months per deal
    # (read from the deals' tables: the Deal items are released after the collect and
    # reading them again would project the loans again)
    S = P.Supplier
    deals = w1abs.deals()
    st = {}
    nn = None
    for i in sorted(tabs):
        V, K, Lt = np.asarray(tabs[i].V), np.asarray(tabs[i].K), np.asarray(tabs[i].L)
        nn = V.shape[1]
        v = np.arange(nn)
        after = np.isfinite(V[0]) & (V[0] == 0.0) & (Lt[0] == v - 1.0)
        fin = np.isfinite(V[0])
        first_after = int(v[after][0]) if after.any() else nn
        nodes = int((fin & (v < first_after)).sum())
        risk = int((np.isfinite(K[0, :, 0]) & (v < first_after)).sum()) if K.shape[2] else 0
        di = deals.get(i) if hasattr(deals, 'get') else None   # W1-ABS's deals; the small model's differ
        st[str(i)] = dict(loans=int(di['n']) if di else None, N0=int(di['N0']) if di else None,
                          nodes=nodes, risk_nodes=risk, kind=di['kind'] if di else None)
    res['structure'] = dict(deals=len(tabs), per_deal=st, nw=int(S.nw),
                            rate_views=len(S.rate_shocks()), n_nodes=nn)
    if not abs_only:
        res['summary'] = RL.summary(rows)
        res['value_end'] = float(rows[-1]['value'])
    print(json.dumps(res, default=float))


if __name__ == '__main__':
    sys.setrecursionlimit(100_000)
    main()
