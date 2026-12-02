"""(iii) Minimum-cost funding of a shortfall: raise ``need`` of cash by selling holdings at the
least cost.  Selling more than a normal amount of one bond moves its price: the cost per unit
is piecewise linear and convex (bid-ask up to ``normal`` units, then a market-impact slope)."""
from cookbook._common import Model, Index, A, NAMES
from cookbook import data
import numpy as np


def mandate(b, q, need=300.0, normal=1.0, impact=3.0):
    held = Index('held', attrs=dict(price=b.price, cost=b.cost / b.price, q=q, ccy=b.ccy),
                 names=NAMES)
    m = Model('funding')
    sell = m.var('sell', held, ub=A.q)
    proceeds = (A.price * sell).sum()
    m.subject_to('need', proceeds - (A.cost * A.price * sell).sum() >= need)
    # cost per bond: bid-ask (cost rate x price) on the first `normal` units, x impact after
    slope = held['cost'] * held['price']
    m.minimize(cost=m.pwl(sell, x=[normal], slopes=[slope, impact * slope]).sum())
    return m


if __name__ == '__main__':
    b = data.bonds()
    print(mandate(b, data.book(b)).solve().report())
