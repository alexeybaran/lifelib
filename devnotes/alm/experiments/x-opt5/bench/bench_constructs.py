"""Construct by construct: the literal PuLP idiom against the fast form of almopt.pulp, on
almopt.pulp and on real PuLP (``import pulp``), n candidates, ms (median of ``reps``).
Each construct is timed from nothing to a compiled model (almopt: ``prob.compile()``; PuLP:
building the constraint objects -- PuLP has no separate assembly step before ``solve``).

    python bench_constructs.py n reps
"""
import json
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.dirname(HERE)]
import almopt.pulp as ap                                     # noqa: E402
from almopt import Table                                     # noqa: E402

try:
    import pulp
except ImportError:                                          # pragma: no cover
    pulp = None


def data(n, seed=0):
    rng = np.random.default_rng(seed)
    return dict(price=rng.uniform(.9, 1.1, n), issuer=rng.integers(0, 200, n),
                kr=rng.uniform(0, 1, (n, 5)), cap=rng.uniform(1, 2, n), q=rng.uniform(0, 3, n))


def dicts(pl, prob, name, keys, **kw):
    if hasattr(prob, 'add_variable_dicts'):                 # PuLP 4 and almopt.pulp
        return prob.add_variable_dicts(name, keys, **kw)
    return pl.LpVariable.dicts(name, keys, **kw)            # PuLP 3


def finish(pl, prob):
    if pl is ap:
        prob.compile()


# ------------------------------------------------------------------ literal PuLP idioms

def lit_sum(pl, d):
    n = len(d['price'])
    prob = pl.LpProblem('t', pl.LpMinimize)
    buy = dicts(pl, prob, 'buy', range(n), lowBound=0)
    prob += pl.lpSum(d['price'][i] * buy[i] for i in range(n)) <= 100.0, 'budget'
    finish(pl, prob)


def lit_groups(pl, d):
    n = len(d['price'])
    prob = pl.LpProblem('t', pl.LpMinimize)
    buy = dicts(pl, prob, 'buy', range(n), lowBound=0)
    members = {}
    for i in range(n):
        members.setdefault(int(d['issuer'][i]), []).append(i)
    for k, rows in members.items():
        prob += pl.lpSum(d['price'][i] * buy[i] for i in rows) <= 5.0, f'issuer_{k}'
    finish(pl, prob)


def lit_exposure(pl, d):
    n = len(d['price'])
    prob = pl.LpProblem('t', pl.LpMinimize)
    buy = dicts(pl, prob, 'buy', range(n), lowBound=0)
    for j in range(5):
        prob += pl.lpSum(d['kr'][i, j] * buy[i] for i in range(n)) == 10.0, f'kr_{j}'
    finish(pl, prob)


def lit_rows(pl, d):
    n = len(d['price'])
    prob = pl.LpProblem('t', pl.LpMinimize)
    buy = dicts(pl, prob, 'buy', range(n), lowBound=0)
    sell = dicts(pl, prob, 'sell', range(n), lowBound=0)
    for i in range(n):
        prob += buy[i] + sell[i] <= d['cap'][i], f'cap_{i}'
    finish(pl, prob)


def lit_bounds(pl, d):
    n = len(d['price'])
    prob = pl.LpProblem('t', pl.LpMinimize)
    sell = dicts(pl, prob, 'sell', range(n), lowBound=0)
    for i in range(n):
        sell[i].upBound = float(d['q'][i])
    prob += pl.lpSum(sell.values()) >= 1, 'some'
    finish(pl, prob)


def lit_values(pl, d, solved):
    buy, n = solved
    return [buy[i].varValue for i in range(n)]


# ------------------------------------------------------------------ fast forms (almopt only)

def ix_of(d):
    return Table('cand', columns=dict(price=d['price'], issuer=d['issuer'], kr=d['kr'],
                                    cap=d['cap'], q=d['q']))


def fast_sum(d):
    c = ix_of(d)
    prob = ap.LpProblem('t')
    buy = prob.add_variable_dicts('buy', c, lowBound=0)
    prob += ap.lpDot(c.price, buy) <= 100.0, 'budget'
    prob.compile()


def fast_groups(d):
    c = ix_of(d)
    prob = ap.LpProblem('t')
    buy = prob.add_variable_dicts('buy', c, lowBound=0)
    prob += ap.lpDot(c.price, buy, by=c.issuer) <= 5.0, 'issuer'
    prob.compile()


def fast_exposure(d):
    keys = Table('keys', columns=dict(key=np.arange(5)), key='key')
    c = Table('cand', columns=dict(price=d['price'], kr=d['kr']), cols=dict(kr=keys))
    prob = ap.LpProblem('t')
    buy = prob.add_variable_dicts('buy', c, lowBound=0)
    prob += ap.lpDot(c.kr, buy) == 10.0, 'kr'
    prob.compile()


def fast_rows(d):
    c = ix_of(d)
    prob = ap.LpProblem('t')
    buy = prob.add_variable_dicts('buy', c, lowBound=0)
    sell = prob.add_variable_dicts('sell', c, lowBound=0)
    prob += buy + sell <= c.cap, 'cap'
    prob.compile()


def fast_bounds(d):
    c = ix_of(d)
    prob = ap.LpProblem('t')
    sell = prob.add_variable_dicts('sell', c, lowBound=0, upBound=c.q)
    prob += ap.lpSum(sell) >= 1, 'some'
    prob.compile()


CASES = [('weighted sum lpSum(p[i]*x[i] for i)', lit_sum, fast_sum, 'lpDot(c.price, x)'),
         ('200 issuer caps, one prob += per issuer', lit_groups, fast_groups,
          "lpDot(c.price, x, by=c.issuer) <= cap, 'issuer'"),
         ('5 key-rate rows, lpSum per key', lit_exposure, fast_exposure, 'lpDot(c.kr, x) == t'),
         ('one row per candidate, prob += in a loop', lit_rows, fast_rows,
          "x + y <= c.cap, 'cap'"),
         ('per-variable bounds, x[i].upBound = q[i]', lit_bounds, fast_bounds,
          'prob.add_variable_dicts(..., upBound=c.q)')]


def timeit(f, reps):
    f()
    ts = []
    for _ in range(reps):
        t = time.perf_counter()
        f()
        ts.append(time.perf_counter() - t)
    return 1e3 * float(np.median(ts))


def values_case(n, reps):
    d = data(n)
    c = ix_of(d)
    prob = ap.LpProblem('t', ap.LpMaximize)
    buy = prob.add_variable_dicts('buy', c, lowBound=0, upBound=1)
    prob += ap.lpDot(c.price, buy) <= n / 3, 'budget'
    prob += ap.lpSum(buy)
    prob.solve()
    return (timeit(lambda: [buy[i].varValue for i in range(n)], reps),
            timeit(lambda: ap.value(buy), reps))


if __name__ == '__main__':
    n, reps = int(sys.argv[1]), int(sys.argv[2])
    d = data(n)
    rows = []
    for name, lit, fast, form in CASES:
        r = dict(construct=name, fast_form=form, n=n,
                 literal_almopt=timeit(lambda: lit(ap, d), reps),
                 fast_almopt=timeit(lambda: fast(d), reps))
        if pulp is not None:
            r['literal_pulp'] = timeit(lambda: lit(pulp, d), reps)
            r['pulp_version'] = pulp.__version__
        rows.append(r)
    v_lit, v_fast = values_case(n, reps)
    rows.append(dict(construct='reading values, [x[i].varValue for i]', fast_form='value(x)',
                     n=n, literal_almopt=v_lit, fast_almopt=v_fast))
    raw = os.environ.get('XOPT5_RAW')
    if raw:
        with open(os.path.join(raw, 'x5_constructs.jsonl'), 'a') as f:
            for r in rows:
                f.write(json.dumps(r) + '\n')
    for r in rows:
        print(f"{r['construct']:45s} n={n}: literal on almopt {r['literal_almopt']:8.2f} ms, "
              f"literal on PuLP {r.get('literal_pulp', float('nan')):8.2f} ms, fast "
              f"{r['fast_almopt']:7.2f} ms  ({r['fast_form']})")
