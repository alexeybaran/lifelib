"""(vii) Hedge-overlay sizing: choose receiver (+) or payer (-) swap notionals at the five key
tenors to close the key-rate gap between assets and liabilities (minimise the sum of absolute
gaps plus a cost per notional), keeping the margin that the worst of several combined stress
scenarios would call within the cash buffer (a minimax written as max(...) <= buffer)."""
from cookbook._common import LpProblem, LpMinimize, lpSum, lpDot, Table, NAMES
from cookbook import data
import numpy as np

STRESS = ('up 100', 'down 100', 'steepen', 'flatten')


def mandate(asset_kr, liab_kr, buffer=1.2, cost=0.0005):
    keys = Table('keys', columns=dict(key=np.arange(5), gap0=asset_kr - liab_kr), key='key',
                 names=NAMES)
    stresses = Table('stress', columns=dict(s=np.arange(4)), key='s', names=dict(s=STRESS))
    dv01 = np.diag([0.019, 0.046, 0.086, 0.15, 0.20])          # per unit notional, key x key
    shift = np.array([[100] * 5, [-100] * 5, [-50, -25, 0, 25, 50], [50, 25, 0, -25, -50]])
    swaps = Table('swap', columns=dict(key=np.arange(5), dv01=dv01,
                                     loss=-(shift @ dv01).T),   # MTM loss per stress
                  key='key', cols=dict(dv01=keys, loss=stresses), names=NAMES)
    prob = LpProblem('overlay', LpMinimize)
    n = prob.add_variable_dicts('notional', swaps)                     # free: receiver > 0, payer < 0
    gap = keys.gap0 + lpDot(swaps.dv01, n)
    prob += lpDot(swaps.loss, n).max(name='worst loss') <= buffer, 'margin'
    prob.setObjective(gap=lpSum(abs(gap)), cost=cost * lpSum(abs(n)))
    return prob


if __name__ == '__main__':
    b = data.bonds()
    q = data.book(b)
    prob = mandate(q @ b.kr, data.liabilities(b, q).kr * 1.3)
    prob.solve()
    print(prob.solution.report())
