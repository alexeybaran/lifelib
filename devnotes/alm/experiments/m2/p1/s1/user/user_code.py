"""The user's own policy and problem, the same in every style (counted once, not per style)."""
import numpy as np

from stubcore import LpMaximize, LpProblem, LpVariable, lpSum


def sweep(m, buffer=0.02):
    """Invest cash above the floor plus a buffer (share of asset value) pro rata in held bonds."""
    excess = m.cash - m.floor - buffer * m.value.sum()
    held = np.where(m.bond & (m.qty > 0), m.value, 0.0)
    if excess <= 0 or held.sum() <= 0:
        return None
    return np.where(held > 0, m.qty, 0.0) * excess / (held.sum() * 1.001)


CAP = {'GOV': 1.0, 'A': 0.5, 'BBB': 0.2}


def max_yield(d):
    """Shares by class with the highest yield, under caps per class."""
    prob = LpProblem('max yield', LpMaximize)
    w = LpVariable.dicts('w', d.classes, lowBound=0)
    prob += lpSum(d.yld[i] * w[c] for i, c in enumerate(d.classes)), 'yield'
    prob += lpSum(w.values()) == 1, 'budget'
    for c in d.classes:
        prob += w[c] <= CAP[c], f'cap {c}'
    return prob, w
