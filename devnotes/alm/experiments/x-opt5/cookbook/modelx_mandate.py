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

from cookbook._common import LpProblem, LpMaximize, lpDot, Table, NAMES


# ------------------------------------------------------------------ blocks: f(prob, D, P, V)

def variables(prob, D, P):
    V = dict(buy=prob.add_variable_dicts('buy', D.bonds, lowBound=0),
             sell=prob.add_variable_dicts('sell', D.bonds, lowBound=0, upBound=D.bonds.q),
             cash=prob.add_variable_dicts('cash', D.ccys, lowBound=0))
    V['post'] = D.bonds.q + V['buy'] - V['sell']
    return V


def r_cash(prob, D, P, V):
    bonds = D.bonds
    prob += (V['cash'] == D.ccys.cash0 - lpDot(bonds.price + bonds.cost, V['buy'], by=bonds.ccy)
             + lpDot(bonds.price - bonds.cost, V['sell'], by=bonds.ccy)), 'cash'


def r_kr(prob, D, P, V):
    prob.addConstraint(lpDot(D.bonds.kr, V['post']) == D.keys.target, 'kr', penalty=1.0,
                       band=P['kr_band'] * D.keys.target)


def r_issuer(prob, D, P, V):
    prob += lpDot(D.bonds.price, V['post'], by=D.bonds.issuer) <= P['issuer_cap'] * D.total, \
        'issuer'


def r_turnover(prob, D, P, V):
    prob += lpDot(D.bonds.price, V['buy'] + V['sell']) <= P['turnover_max'] * D.total, \
        'turnover'


def objective(prob, D, P, V):
    prob += lpDot(D.bonds.carry, V['post']), 'carry'


def eur_cap(prob, D, P, V):
    """A user's extra block: EUR bonds at most 85% of the book."""
    eur = D.bonds.ccy == 'EUR'
    prob += lpDot(D.bonds.price, V['post'][eur]) <= 0.85 * D.total, 'eur cap'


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
    prob = LpProblem('mandate (modelx)', LpMaximize)
    V = variables(prob, D, params())
    for _, f in blocks():
        f(prob, D, params(), V)
    objective(prob, D, params(), V)
    return prob


def solution():
    prob = mandate()
    prob.solve()
    return prob.solution


def decision_data(b, q, liab, cash0=(50.0, 50.0)):
    from types import SimpleNamespace
    keys = Table('keys', columns=dict(key=np.arange(5), target=liab.kr), key='key', names=NAMES)
    ccys = Table('ccys', columns=dict(ccy=np.arange(2), cash0=np.array(cash0)), key='ccy',
                 names=NAMES)
    bonds = Table('bond', columns=dict(ccy=b.ccy, issuer=b.issuer, price=b.price, cost=b.cost,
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
    s.LpProblem, s.LpMaximize, s.D = LpProblem, LpMaximize, D
    return s


if __name__ == '__main__':
    from cookbook import data
    b = data.bonds()
    q = data.book(b)
    s = build(decision_data(b, q, data.liabilities(b, q)))
    print(s.solution().report(6))
    s.turnover_max.formula = lambda: 0.2
    print(s.solution().report(6))
