"""(iv) Tracking a strategic asset allocation: bring each asset class (here the sector) to its
target share of the portfolio, within a hard rebalancing band; minimise the absolute
deviation from the targets plus a turnover penalty."""
from cookbook._common import LpProblem, LpMinimize, lpSum, lpDot, Table, NAMES
from cookbook import data
import numpy as np


def mandate(b, q, cash0, target, band=0.05, lam=0.2):
    classes = Table('class', columns=dict(sector=np.arange(3), target=np.asarray(target)),
                    key='sector', names=NAMES)
    bonds = Table('bond', columns=dict(price=b.price, sector=b.sector, q=q), names=NAMES)
    total = float(q @ b.price) + cash0                     # all cash is invested
    prob = LpProblem('SAA tracking', LpMinimize)
    buy = prob.add_variable_dicts('buy', bonds, lowBound=0)
    sell = prob.add_variable_dicts('sell', bonds, lowBound=0, upBound=bonds.q)
    prob += lpDot(bonds.price, buy) - lpDot(bonds.price, sell) == cash0, 'cash'
    value = lpDot(bonds.price, bonds.q + buy - sell, by=bonds.sector)
    deviation = value - total * classes.target
    prob += abs(deviation) <= band * total, 'band'         # |w - target| <= band
    prob.setObjective(tracking=lpSum(abs(deviation)),
                      turnover=lam * lpDot(bonds.price, buy + sell))
    return prob


if __name__ == '__main__':
    b = data.bonds()
    prob = mandate(b, data.book(b), 200.0, [0.3, 0.4, 0.3])
    prob.solve()
    print(prob.solution.report())
