"""The PuLP side-by-side of MANDATE-API.md, run: the key-rate mandate of the cookbook
(self-financing cash by currency, key-rate match with a soft band, issuer caps, turnover)
written in PuLP reaches the same optimum as the almopt version."""
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
pulp = pytest.importorskip('pulp')
from cookbook import data, keyrate                           # noqa: E402


def pulp_keyrate(b, q, liab, cash0=(50.0, 50.0), band=0.10, issuer_cap=0.25, turnover=0.5):
    n, K = b.n, range(5)
    prob = pulp.LpProblem('key_rates', pulp.LpMaximize)
    V = getattr(prob, 'add_variable', None) or pulp.LpVariable      # PuLP 4 | PuLP 2
    buy = [V(f'buy_{i}', lowBound=0) for i in range(n)]
    sell = [V(f'sell_{i}', lowBound=0, upBound=float(q[i])) for i in range(n)]
    cash = [V(f'cash_{c}', lowBound=0) for c in range(2)]
    under = [V(f'under_{j}', lowBound=0, upBound=float(band * liab.kr[j])) for j in K]
    over = [V(f'over_{j}', lowBound=0, upBound=float(band * liab.kr[j])) for j in K]
    post = [float(q[i]) + buy[i] - sell[i] for i in range(n)]
    total = float(q @ b.price) + sum(cash0)
    for c in range(2):                                   # cash by currency
        rows = [i for i in range(n) if b.ccy[i] == c]
        prob += (cash[c] == cash0[c] - pulp.lpSum((b.price[i] + b.cost[i]) * buy[i] for i in rows)
                 + pulp.lpSum((b.price[i] - b.cost[i]) * sell[i] for i in rows)), f'cash[{c}]'
    for j in K:                                          # key-rate match, soft within a band
        prob += (pulp.lpSum(b.kr[i, j] * post[i] for i in range(n)) + under[j] - over[j]
                 == liab.kr[j]), f'kr[{j}]'
    for k in np.unique(b.issuer):                        # issuer caps
        prob += (pulp.lpSum(b.price[i] * post[i] for i in range(n) if b.issuer[i] == k)
                 <= issuer_cap * total), f'issuer[{k}]'
    prob += pulp.lpSum(b.price[i] * (buy[i] + sell[i]) for i in range(n)) <= turnover * total, \
        'turnover'
    prob += (pulp.lpSum(b.carry[i] * post[i] for i in range(n))
             - pulp.lpSum(under) - pulp.lpSum(over))
    prob.solve(pulp.HiGHS(msg=False))                  # PuLP's interface to highspy
    return pulp.value(prob.objective)


def test_pulp_reaches_the_same_optimum():
    b = data.bonds()
    q = data.book(b)
    liab = data.liabilities(b, q)
    s = keyrate.mandate(b, q, liab).solve()
    try:
        v = pulp_keyrate(b, q, liab)
    except Exception as e:                                # noqa: BLE001  no PuLP solver here
        pytest.skip(f'no PuLP solver: {e}')
    assert abs(v - s.objective) < 1e-6 * max(1, abs(v))
