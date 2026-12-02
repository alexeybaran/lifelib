"""A mandate as data plus Cells (modelx): parameters are Cells of a ``Mandate`` Space,
constraint blocks are small functions listed by the Cell ``blocks()``; a user overrides one
number, replaces one block or adds a block by redefining a Cell -- never by copying the
mandate.  The same Space checks a rule-based plan against the same named rows.

    s = build(D)                                 # D: the decision's data (cookbook.keyrate)
    s.solution()                                 # an almopt Solution
    s.turnover_max.formula = lambda: 0.2         # override a number
    s.blocks.formula = lambda: base_blocks() + (('eur cap', eur_cap),)   # add a block
    s.mandate().check({'buy': b, 'sell': s})     # a rule's plan against the same rows

In the ALM model the Space is ``Strategy``; ``D`` is computed by the Portfolio Cells at each
decision date and passed in (here a Reference).
"""
import numpy as np

from cookbook._common import Model, Index, A, NAMES


# ------------------------------------------------------------------ blocks: f(m, D, P, V)

def variables(m, D, P):
    V = dict(buy=m.var('buy', D.bonds), sell=m.var('sell', D.bonds, ub=A.q),
             cash=m.var('cash', D.ccys))
    V['post'] = m.const(D.bonds, A.q) + V['buy'] - V['sell']
    return V


def r_cash(m, D, P, V):
    m.subject_to('cash', V['cash'] == m.const(D.ccys, A.cash0)
                 - ((A.price + A.cost) * V['buy']).sum(by='ccy')
                 + ((A.price - A.cost) * V['sell']).sum(by='ccy'))


def r_kr(m, D, P, V):
    m.subject_to('kr', A.kr @ V['post'] == m.const(D.keys, A.target), soft=1.0,
                 band=P['kr_band'] * m.const(D.keys, A.target))


def r_issuer(m, D, P, V):
    m.subject_to('issuer', (A.price * V['post']).sum(by='issuer') <= P['issuer_cap'] * D.total)


def r_turnover(m, D, P, V):
    m.subject_to('turnover', (A.price * (V['buy'] + V['sell'])).sum()
                 <= P['turnover_max'] * D.total)


def objective(m, D, P, V):
    m.maximize(carry=(A.carry * V['post']).sum())


def eur_cap(m, D, P, V):
    """A user's extra block: EUR bonds at most 85% of the book."""
    m.subject_to('eur cap', (A.price * V['post']).where(A.ccy == 'EUR').sum() <= 0.85 * D.total)


# ------------------------------------------------------------------ the Space's formulas

def turnover_max():
    return 0.5


def issuer_cap():
    return 0.25


def kr_band():
    return 0.10


def base_blocks():
    return (('cash', r_cash), ('kr', r_kr), ('issuer', r_issuer), ('turnover', r_turnover))


def blocks():
    return base_blocks()


def params():
    return dict(turnover_max=turnover_max(), issuer_cap=issuer_cap(), kr_band=kr_band())


def mandate():
    m = Model('mandate (modelx)')
    V = variables(m, D, params())
    for _, f in blocks():
        f(m, D, params(), V)
    objective(m, D, params(), V)
    return m


def solution():
    return mandate().solve()


def decision_data(b, q, liab, cash0=(50.0, 50.0)):
    from types import SimpleNamespace
    keys = Index('keys', attrs=dict(key=np.arange(5), target=liab.kr), key='key', names=NAMES)
    ccys = Index('ccys', attrs=dict(ccy=np.arange(2), cash0=np.array(cash0)), key='ccy',
                 names=NAMES)
    bonds = Index('bond', attrs=dict(ccy=b.ccy, issuer=b.issuer, price=b.price, cost=b.cost,
                                     carry=b.carry, kr=b.kr, q=q), cols=dict(kr=keys),
                  names=NAMES)
    return SimpleNamespace(keys=keys, ccys=ccys, bonds=bonds,
                           total=float(q @ b.price) + sum(cash0))


def build(D):
    import modelx as mx
    mdl = mx.new_model('MandateDemo')
    s = mdl.new_space('Mandate')
    for f in (turnover_max, issuer_cap, kr_band, base_blocks, blocks, params, mandate,
              solution):
        s.new_cells(f.__name__, formula=f)
    for f in (variables, r_cash, r_kr, r_issuer, r_turnover, objective, eur_cap):
        setattr(s, f.__name__, f)
    s.Model, s.D = Model, D
    return s


if __name__ == '__main__':
    from cookbook import data
    b = data.bonds()
    q = data.book(b)
    s = build(decision_data(b, q, data.liabilities(b, q)))
    print(s.solution().report(6))
    s.turnover_max.formula = lambda: 0.2
    print(s.solution().report(6))
