"""Unit costs of the liabilities (the lifelib MYGA product model on the path's market), by
direct calls on a W1-structured model, one valuation at a time.

* the Actual projection (``Liabilities.actual_sums``: every model point over the horizon,
  opening states at every close) -- items: point-months, points x T;
* one valuation at a close c (``value(c, -1)``: each model point projected from c to its
  maturity on the market of node c + 1) -- items: point-months projected;
* the sensitivities at c (five key-rate valuations) and the expected flows (a read of the
  base valuation's collect).

Closes are chosen from the longest to the shortest remaining projection, so N (point-months
per valuation) runs from ~14 to ~5,000; fit time = a + b x N.

usage: python units_liab.py time DIR PKG     timings (fresh process; JSON line)
       python units_liab.py count DIR        point-months and Cell evaluations per valuation,
                                             every close (exported model, Cell counters)
"""
import json
import sys
import time

import _paths  # noqa: F401

import instr
from model import export

pc = time.perf_counter
CLOSES = (-1, 59, 179, 299, 419, 539, 587)


def market(P, T):
    P.scen_path()
    P.fixings()
    for a in range(T + 1):
        P.Market[a, -1].context()


def time_mode(folder, pkg):
    m = export.load(folder, pkg)
    P = m.Path[0]
    T = int(m.Path.horizon)
    t0 = pc()
    market(P, T)
    out = dict(folder=folder, pkg=pkg, T=T, market_s=pc() - t0, closes={})
    L = P.Liabilities
    t0 = pc()
    L.actual_sums()
    out['actual_s'] = pc() - t0
    for c in [x for x in CLOSES if x < T - 1]:
        r = {}
        t0 = pc()
        L.value(c, -1)
        r['value_s'] = pc() - t0
        t0 = pc()
        L.sensitivities(c)
        r['sensitivities_s'] = pc() - t0
        t0 = pc()
        L.expected_flows(c)
        r['expected_flows_s'] = pc() - t0
        out['closes'][c] = r
    print(json.dumps(out))


def count_mode(folder):
    m = export.load(folder, 'core_model')
    instr.cells('core_model')
    P = m.Path[0]
    T = int(m.Path.horizon)
    market(P, T)
    L = P.Liabilities

    def snap():
        return {k: r.n for k, r in instr.REC.items()}

    def delta(a, b):
        return {k: b[k] - a.get(k, 0) for k in b if b[k] - a.get(k, 0)}

    s0 = snap()
    L.actual_sums()
    s1 = snap()
    act = delta(s0, s1)
    out = dict(folder=folder, T=T, actual=dict(
        point_months=act.get('cell:Path.Liabilities.Actual.net_cf', 0),
        cell_evaluations=sum(v for k, v in act.items() if k.startswith('cell:')),
        spaces=sum(v for k, v in act.items() if k.startswith('space:'))), closes={})
    closes = [t for t in range(-1, T - 1) if (t + 1) % 12 == 0]
    for c in closes:
        a = snap()
        L.value(c, -1)
        b = snap()
        L.sensitivities(c)
        d = snap()
        L.expected_flows(c)
        e = snap()
        v, s, f = delta(a, b), delta(b, d), delta(d, e)
        out['closes'][c] = {
            name: dict(point_months=x.get('cell:Path.Liabilities.Valuation.net_cf', 0),
                       cell_evaluations=sum(y for k, y in x.items() if k.startswith('cell:')),
                       spaces=sum(y for k, y in x.items() if k.startswith('space:')))
            for name, x in (('value', v), ('sensitivities', s), ('expected_flows', f))}
    # what the product's data say: months from close c to each point's maturity
    D = m.Data
    mp = D.model_point_table()
    out['model_points'] = int(len(mp))
    out['policy_count'] = float(mp['policy_count'].sum()) if 'policy_count' in mp else None
    print(json.dumps(out))


if __name__ == '__main__':
    sys.setrecursionlimit(100_000)
    if sys.argv[1] == 'time':
        time_mode(sys.argv[2], sys.argv[3])
    else:
        count_mode(sys.argv[2])
