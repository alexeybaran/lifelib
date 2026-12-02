"""(i) Key-rate matching with limits: buy candidates, sell holdings, match the liabilities'
key-rate DV01s within a band (soft inside a hard limit), cap issuers and turnover, keep the
trade self-financing in each currency, earn carry."""
from cookbook._common import Model, Index, A, NAMES, KEYS
from cookbook import data
import numpy as np


def mandate(b, q, liab, cash0=(50.0, 50.0), band=0.10, issuer_cap=0.25, turnover=0.5):
    keys = Index('keys', attrs=dict(key=np.arange(5), target=liab.kr, band=band * liab.kr),
                 key='key', names=NAMES)
    ccys = Index('ccys', attrs=dict(ccy=np.arange(2), cash0=np.array(cash0)), key='ccy',
                 names=NAMES)
    bonds = Index('bond', attrs=dict(ccy=b.ccy, issuer=b.issuer, price=b.price, cost=b.cost,
                                     carry=b.carry, kr=b.kr, q=q, hash=b.hash),
                  cols=dict(kr=keys), names=NAMES)
    m = Model('key rates')
    buy = m.var('buy', bonds)
    sell = m.var('sell', bonds, ub=A.q)                          # only what is held
    cash = m.var('cash', ccys)
    post = m.const(bonds, A.q) + buy - sell                      # position after trades
    total = float(q @ b.price) + sum(cash0)
    m.subject_to('cash', cash == m.const(ccys, A.cash0)
                 - ((A.price + A.cost) * buy).sum(by='ccy')
                 + ((A.price - A.cost) * sell).sum(by='ccy'))
    m.subject_to('kr', A.kr @ post == m.const(keys, A.target), soft=1.0, band=A.band)
    m.subject_to('issuer', (A.price * post).sum(by='issuer') <= issuer_cap * total)
    m.subject_to('turnover', (A.price * (buy + sell)).sum() <= turnover * total)
    m.maximize(carry=(A.carry * post).sum())
    m.tiebreak(buy, -1e-9 * b.hash)
    return m


if __name__ == '__main__':
    b = data.bonds()
    q = data.book(b)
    print(mandate(b, q, data.liabilities(b, q)).solve().report())
