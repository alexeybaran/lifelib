"""(vi) Multi-currency with FX hedging: a EUR bond is bought only together with its FX
forward (a package: hedge notional = ratio x the bond's value, bond by bond), the EUR
exposure of the whole book is hedged between 90% and 100%, cash is converted USD -> EUR at a
cost; maximise carry in USD net of hedge and conversion costs."""
from cookbook._common import Model, Index, A, NAMES
from cookbook import data
import numpy as np


def mandate(b, q, cash_usd=600.0, fx=1.1, ratio=1.0, hedge_cost=0.004, conv_cost=0.0005,
            lo=0.9, hi=1.0, held_hedge=None):
    eur = b.ccy == 1
    pkg = np.where(eur, np.cumsum(eur) - 1, -1)                 # package id of each EUR bond
    fxr = np.where(eur, fx, 1.0)                                # USD per unit of local
    bonds = Index('bond', attrs=dict(price=b.price, usd=b.price * fxr, ccy=b.ccy, pkg=pkg,
                                     carry=b.carry * fxr, q=q), names=NAMES)
    pkgs = Index('pkg', attrs=dict(pkg=np.arange(eur.sum())), key='pkg')
    m = Model('multi-currency')
    buy = m.var('buy', bonds)
    hedge = m.var('hedge', pkgs)                                # EUR notional sold forward
    conv = m.var('usd->eur', Index('pair', 1))                  # USD converted to EUR
    m.subject_to('usd cash', (A.price * buy).where(A.ccy == 'USD').sum() + conv.sum()
                 <= cash_usd)
    m.subject_to('eur cash', (A.price * buy).where(A.ccy == 'EUR').sum()
                 <= conv.sum() * (1 - conv_cost) / fx)
    m.subject_to('package', hedge == ratio * (A.price * buy).sum(by='pkg'))   # bond + hedge
    held_eur = float(q[eur] @ b.price[eur])
    hh = 0.95 * held_eur if held_hedge is None else held_hedge     # forwards already held
    exposure = (A.price * (m.const(bonds, A.q) + buy)).where(A.ccy == 'EUR').sum()
    m.subject_to('hedge ratio', hh + hedge.sum() - lo * exposure >= 0.0)
    m.subject_to('hedge cap', hh + hedge.sum() - hi * exposure <= 0.0)
    m.maximize(carry=(A.carry * buy).sum(), hedging=-hedge_cost * fx * hedge.sum(),
               conversion=-conv_cost * conv.sum())
    return m


if __name__ == '__main__':
    b = data.bonds()
    print(mandate(b, data.book(b)).solve().report())
