"""(i) Key-rate matching with limits: buy candidates, sell holdings, match the liabilities'
key-rate DV01s within a band (soft inside a hard limit), cap issuers and turnover, keep the
trade self-financing in each currency, earn carry."""
from cookbook._common import LpProblem, LpMaximize, lpDot, Table, NAMES
from cookbook import data
import numpy as np


def mandate(b, q, liab, cash0=(50.0, 50.0), band=0.10, issuer_cap=0.25, turnover=0.5):
    keys = Table('keys', columns=dict(key=np.arange(5), target=liab.kr, band=band * liab.kr),
                 key='key', names=NAMES)
    ccys = Table('ccys', columns=dict(ccy=np.arange(2), cash0=np.array(cash0)), key='ccy',
                 names=NAMES)
    bonds = Table('bond', columns=dict(ccy=b.ccy, issuer=b.issuer, price=b.price, cost=b.cost,
                                     carry=b.carry, kr=b.kr, q=q, hash=b.hash),
                  cols=dict(kr=keys), names=NAMES)
    prob = LpProblem('key rates', LpMaximize)
    buy = prob.add_variable_dicts('buy', bonds, lowBound=0)
    sell = prob.add_variable_dicts('sell', bonds, lowBound=0, upBound=bonds.q)   # only what is held
    cash = prob.add_variable_dicts('cash', ccys, lowBound=0)
    post = bonds.q + buy - sell                                   # position after trades
    total = float(q @ b.price) + sum(cash0)
    prob += (cash == ccys.cash0 - lpDot(bonds.price + bonds.cost, buy, by=bonds.ccy)
             + lpDot(bonds.price - bonds.cost, sell, by=bonds.ccy)), 'cash'
    prob.addConstraint(lpDot(bonds.kr, post) == keys.target, 'kr', penalty=1.0, band=keys.band)
    prob += lpDot(bonds.price, post, by=bonds.issuer) <= issuer_cap * total, 'issuer'
    prob += lpDot(bonds.price, buy + sell) <= turnover * total, 'turnover'
    prob += lpDot(bonds.carry, post), 'carry'
    prob.tieBreak(buy, -1e-9 * b.hash)
    return prob


if __name__ == '__main__':
    b = data.bonds()
    q = data.book(b)
    prob = mandate(b, q, data.liabilities(b, q))
    prob.solve()
    print(prob.solution.report())
