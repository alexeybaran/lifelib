"""(viii) A regulatory-style constrained disposal: sell to meet a cash need, keep the
portfolio's duration within limits and honour eligibility (only eligible holdings may be
sold).  The cash need is goal tier 1, the duration band tier 2; then realised loss is
minimised.  When both goals cannot hold the report says which tier binds."""
from cookbook._common import Model, Index, A, NAMES
from cookbook import data
import numpy as np


def mandate(b, q, eligible, need=200.0, dur_lo=6.0, dur_hi=9.0):
    held = Index('held', attrs=dict(price=b.price, dur=b.dur, q=q, eligible=eligible,
                                    loss=b.cost + 0.01 * b.price * b.rating), names=NAMES)
    m = Model('disposal')
    sell = m.var('sell', held, ub=A.q * A.eligible)            # eligibility as a bound
    post = A.price * (m.const(held, A.q) - sell)
    m.subject_to('cash need', (A.price * sell).sum() >= need, tier=1)
    dv = (A.dur * post).sum()                                   # duration x value
    m.subject_to('duration low', dv - dur_lo * post.sum() >= 0.0, tier=2)
    m.subject_to('duration high', dv - dur_hi * post.sum() <= 0.0, tier=2)
    m.minimize(loss=(A.loss * sell).sum())
    return m


if __name__ == '__main__':
    b = data.bonds()
    q = data.book(b)
    print(mandate(b, q, eligible=(b.rating <= 2).astype(float)).solve().report())
