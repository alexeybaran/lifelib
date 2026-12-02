"""(iii) Minimum-cost funding of a shortfall: raise ``need`` of cash by selling holdings at the
least cost.  Selling more than a normal amount of one bond moves its price: the cost per unit
is piecewise linear and convex (bid-ask up to ``normal`` units, then a market-impact slope)."""
from cookbook._common import LpProblem, LpMinimize, LpVariable, lpSum, lpDot, lpPiecewise, \
    Index, NAMES
from cookbook import data


def mandate(b, q, need=300.0, normal=1.0, impact=3.0):
    held = Index('held', attrs=dict(price=b.price, cost=b.cost / b.price, q=q, ccy=b.ccy),
                 names=NAMES)
    prob = LpProblem('funding', LpMinimize)
    sell = LpVariable.dicts('sell', held, lowBound=0, upBound=held.q)
    prob += lpDot(held.price, sell) - lpDot(held.cost * held.price, sell) >= need, 'need'
    # cost per bond: bid-ask (cost rate x price) on the first `normal` units, x impact after
    slope = held.cost * held.price
    prob += lpSum(lpPiecewise(sell, x=[normal], slopes=[slope, impact * slope])), 'cost'
    return prob


if __name__ == '__main__':
    b = data.bonds()
    prob = mandate(b, data.book(b))
    prob.solve()
    print(prob.solution.report())
