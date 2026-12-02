"""(viii) A regulatory-style constrained disposal: sell to meet a cash need, keep the
portfolio's duration within limits and honour eligibility (only eligible holdings may be
sold).  The cash need is goal tier 1, the duration band tier 2; then realised loss is
minimised.  When both goals cannot hold the report says which tier binds."""
from cookbook._common import LpProblem, LpMinimize, LpVariable, lpSum, lpDot, Index, NAMES
from cookbook import data


def mandate(b, q, eligible, need=200.0, dur_lo=6.0, dur_hi=9.0):
    held = Index('held', attrs=dict(price=b.price, dur=b.dur, q=q, eligible=eligible,
                                    loss=b.cost + 0.01 * b.price * b.rating), names=NAMES)
    prob = LpProblem('disposal', LpMinimize)
    sell = LpVariable.dicts('sell', held, lowBound=0, upBound=held.q * held.eligible)
    post = held.price * (held.q - sell)                          # value after the sale
    prob.addConstraint(lpDot(held.price, sell) >= need, 'cash need', tier=1)
    dv = lpDot(held.dur, post)                                   # duration x value
    prob.addConstraint(dv - dur_lo * lpSum(post) >= 0.0, 'duration low', tier=2)
    prob.addConstraint(dv - dur_hi * lpSum(post) <= 0.0, 'duration high', tier=2)
    prob += lpDot(held.loss, sell), 'loss'
    return prob


if __name__ == '__main__':
    b = data.bonds()
    q = data.book(b)
    prob = mandate(b, q, eligible=(b.rating <= 2).astype(float))
    prob.solve()
    print(prob.solution.report())
