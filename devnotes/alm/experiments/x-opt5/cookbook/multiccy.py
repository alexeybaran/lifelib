"""(vi) Multi-currency with FX hedging: a EUR bond is bought only together with its FX
forward (a package: hedge notional = ratio x the bond's value, bond by bond), the EUR
exposure of the whole book is hedged between 90% and 100%, cash is converted USD -> EUR at a
cost; maximise carry in USD net of hedge and conversion costs."""
from cookbook._common import LpProblem, LpMaximize, lpSum, lpDot, Table, NAMES
from cookbook import data
import numpy as np


def mandate(b, q, cash_usd=600.0, fx=1.1, ratio=1.0, hedge_cost=0.004, conv_cost=0.0005,
            lo=0.9, hi=1.0, held_hedge=None):
    eur = b.ccy == 1
    pkg = np.where(eur, np.cumsum(eur) - 1, -1)                 # package id of each EUR bond
    fxr = np.where(eur, fx, 1.0)                                # USD per unit of local
    bonds = Table('bond', columns=dict(price=b.price, usd=b.price * fxr, ccy=b.ccy, pkg=pkg,
                                     carry=b.carry * fxr, q=q), names=NAMES)
    pkgs = Table('pkg', columns=dict(pkg=np.arange(eur.sum())), key='pkg')
    prob = LpProblem('multi-currency', LpMaximize)
    buy = prob.add_variable_dicts('buy', bonds, lowBound=0)
    hedge = prob.add_variable_dicts('hedge', pkgs, lowBound=0)         # EUR notional sold forward
    conv = prob.add_variable('usd->eur', lowBound=0)                   # USD converted to EUR
    in_usd, in_eur = bonds.ccy == 'USD', bonds.ccy == 'EUR'
    prob += lpDot(bonds.price, buy[in_usd]) + conv <= cash_usd, 'usd cash'
    prob += lpDot(bonds.price, buy[in_eur]) <= conv * ((1 - conv_cost) / fx), 'eur cash'
    prob += hedge == ratio * lpDot(bonds.price, buy, by=bonds.pkg), 'package'   # bond + hedge
    held_eur = float(q[eur] @ b.price[eur])
    hh = 0.95 * held_eur if held_hedge is None else held_hedge   # forwards already held
    exposure = lpDot(bonds.price, (bonds.q + buy)[in_eur])
    prob += hh + lpSum(hedge) - lo * exposure >= 0.0, 'hedge ratio'
    prob += hh + lpSum(hedge) - hi * exposure <= 0.0, 'hedge cap'
    prob.setObjective(carry=lpDot(bonds.carry, buy), hedging=-hedge_cost * fx * lpSum(hedge),
                      conversion=-conv_cost * conv)
    return prob


if __name__ == '__main__':
    b = data.bonds()
    prob = mandate(b, data.book(b))
    prob.solve()
    print(prob.solution.report())
