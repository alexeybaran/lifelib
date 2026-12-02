"""(iv) Tracking a strategic asset allocation: bring each asset class (here the sector) to its
target share of the portfolio, within a hard rebalancing band; minimise the absolute
deviation from the targets plus a turnover penalty."""
from cookbook._common import Model, Index, A, NAMES
from cookbook import data
import numpy as np


def mandate(b, q, cash0, target, band=0.05, lam=0.2):
    classes = Index('class', attrs=dict(sector=np.arange(3), target=np.asarray(target)),
                    key='sector', names=NAMES)
    bonds = Index('bond', attrs=dict(price=b.price, sector=b.sector, q=q), names=NAMES)
    total = float(q @ b.price) + cash0                     # all cash is invested
    m = Model('SAA tracking')
    buy = m.var('buy', bonds)
    sell = m.var('sell', bonds, ub=A.q)
    m.subject_to('cash', (A.price * buy).sum() - (A.price * sell).sum() == cash0)
    value = (A.price * (m.const(bonds, A.q) + buy - sell)).sum(by='sector')
    deviation = value - total * m.const(classes, A.target)
    m.subject_to('band', abs(deviation) <= band * total)   # |w - target| <= band
    m.minimize(tracking=abs(deviation).sum(), turnover=lam * (A.price * (buy + sell)).sum())
    return m


if __name__ == '__main__':
    b = data.bonds()
    print(mandate(b, data.book(b), 200.0, [0.3, 0.4, 0.3]).solve().report())
