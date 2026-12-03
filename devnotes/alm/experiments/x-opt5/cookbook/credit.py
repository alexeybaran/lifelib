"""(v) Credit quality and concentration: invest a budget for the highest yield with rating
buckets, issuer caps, a cap per (sector, rating) cell, a per-bond cap that applies only to BBB
bonds, issuer caps that exempt governments, and a minimum average rating written linearly
(sum of score x value <= average x total)."""
from cookbook._common import LpProblem, LpMaximize, LpVariable, lpSum, lpDot, Index, NAMES
from cookbook import data
import numpy as np

SCORE = np.array([1.0, 2.0, 3.0, 4.0])          # AAA = 1 ... BBB = 4


def mandate(b, budget=1000.0, avg_max=2.5, issuer_cap=0.15, bbb_cap=0.20, cell_cap=0.10,
            bbb_name_cap=0.05):
    bonds = Index('bond', attrs=dict(price=b.price, carry=b.carry, rating=b.rating,
                                     sector=b.sector, issuer=b.issuer, score=SCORE[b.rating]),
                  names=NAMES)
    prob = LpProblem('credit', LpMaximize)
    x = LpVariable.dicts('buy', bonds, lowBound=0)
    value = bonds.price * x
    bbb, corp = bonds.rating == 'BBB', bonds.sector != 'govt'   # governments are exempt
    prob += lpSum(value) == budget, 'budget'
    prob += lpSum(value[bbb]) <= bbb_cap * budget, 'bbb'
    prob += lpSum(value[corp], by=bonds.issuer) <= issuer_cap * budget, 'issuer'
    prob += lpSum(value[corp], by=(bonds.sector, bonds.rating)) <= cell_cap * budget, 'cell'
    prob += value[bbb] <= bbb_name_cap * budget, 'bbb name'
    prob += lpDot(bonds.score, value) <= avg_max * lpSum(value), 'avg rating'
    prob += lpDot(bonds.carry, x), 'carry'
    return prob


if __name__ == '__main__':
    prob = mandate(data.bonds(20))
    prob.solve()
    print(prob.solution.report())
