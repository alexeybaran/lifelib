"""The modelling layer against hand-built matrices (scipy linprog) on small random mandates:
grouped sums, alignment by label, stacking of index sets, expand (pro-rata groups), soft
constraints with bands, ranged rows, named duals, the plan checker and the relaxation."""
import os
import sys

import numpy as np
import pytest
from scipy.optimize import linprog

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from almopt import Table                                # noqa: E402
from almopt.model import Model                          # noqa: E402  (internal engine)
from almopt.expr import A                               # noqa: E402  (internal engine)


def toy(seed=0, nc=40, nh=30, ng=6):
    rng = np.random.default_rng(seed)
    K = Table('key', 3, columns=dict(key=np.arange(3)), key='key', names=dict(key=('2y', '10y', '30y')))
    cand = Table('cand', nc, columns=dict(issuer=rng.integers(0, 8, nc), ccy=rng.integers(0, 2, nc),
                                        inv=rng.uniform(0.9, 1.1, nc), carry=rng.uniform(0, .03, nc),
                                        cost=rng.uniform(0, .002, nc), kr=rng.uniform(0, 1, (nc, 3))),
                 cols=dict(kr=K))
    held = Table('held', nh, columns=dict(issuer=rng.integers(0, 8, nh), ccy=rng.integers(0, 2, nh),
                                        inv=rng.uniform(0.9, 1.1, nh), carry=rng.uniform(0, .03, nh),
                                        cost=rng.uniform(0, .002, nh), kr=rng.uniform(0, 1, (nh, 3)),
                                        grp=rng.integers(0, ng, nh), q=rng.uniform(1, 3, nh)),
                 cols=dict(kr=K))
    groups = Table('grp', ng, columns=dict(grp=np.arange(ng)), key='grp')
    ccys = Table('ccys', 2, columns=dict(ccy=np.arange(2)), key='ccy', names=dict(ccy=('USD', 'EUR')))
    return rng, K, cand, held, groups, ccys


def build(grouped=True, soft=True):
    rng, K, cand, held, groups, ccys = toy()
    m = Model('toy')
    buy = m.var('buy', cand)
    if grouped:
        g = m.var('sell', groups, ub=1.0)
        sold = g.expand(held, key='grp', weight=A.q)
    else:
        sold = m.var('sell', held, ub=A.q)
    cash = m.var('cash', ccys)
    hold = m.const(held, held['q'])
    post = hold - sold + buy
    total = float(held['q'] @ held['inv']) + 10.0
    m.subject_to('cash', cash == m.const('ccy', {0: 7.0, 1: 3.0})
                 - (A.inv * buy).sum(by='ccy') + (A.inv * sold).sum(by='ccy'))
    m.subject_to('issuer', (A.inv * post).sum(by='issuer') <= 0.2 * total)
    target = m.const(K, (held['q'] @ held['kr']) * np.array([1.06, 0.97, 1.08]))
    kw = dict(soft=0.01, band=2.0) if soft else {}
    m.subject_to('kr', A.kr @ post == target, **kw)
    m.subject_to('turnover', (A.inv * (buy + sold)).sum(), hi=0.3 * total)
    m.minimize(cost=(A.cost * (buy + sold)).sum(), carry=-(A.carry * post).sum())
    return m, (cand, held, groups, ccys, total, buy, sold, cash)


def dense_reference(grouped):
    """The same LP written out by hand."""
    rng, K, cand, held, groups, ccys = toy()
    nc, nh, ng = cand.n, held.n, groups.n
    ns = ng if grouped else nh
    q = held['q']
    W = np.zeros((nh, ns))                       # sold units per held unit = W @ sell
    if grouped:
        W[np.arange(nh), held['grp']] = q
    else:
        W[np.arange(nh), np.arange(nh)] = 1.0
    nx = nc + ns + 2 + 3 + 3                     # buy sell cash under over
    total = float(q @ held['inv']) + 10.0
    Aeq, beq, Aub, bub = [], [], [], []
    for c in range(2):
        row = np.zeros(nx)
        row[:nc] = cand['inv'] * (cand['ccy'] == c)
        row[nc:nc + ns] = -(held['inv'] * (held['ccy'] == c)) @ W
        row[nc + ns + c] = 1
        Aeq.append(row); beq.append([7.0, 3.0][c])
    for i in np.unique(np.concatenate([cand['issuer'], held['issuer']])):
        row = np.zeros(nx)
        row[:nc] = cand['inv'] * (cand['issuer'] == i)
        row[nc:nc + ns] = -(held['inv'] * (held['issuer'] == i)) @ W
        Aub.append(row); bub.append(0.2 * total - q @ (held['inv'] * (held['issuer'] == i)))
    tgt = (q @ held['kr']) * np.array([1.06, 0.97, 1.08])
    for j in range(3):
        row = np.zeros(nx)
        row[:nc] = cand['kr'][:, j]
        row[nc:nc + ns] = -held['kr'][:, j] @ W
        row[nc + ns + 2 + j] = 1.0
        row[nc + ns + 5 + j] = -1.0
        Aeq.append(row); beq.append(tgt[j] - q @ held['kr'][:, j])
    row = np.zeros(nx); row[:nc] = cand['inv']; row[nc:nc + ns] = held['inv'] @ W
    Aub.append(row); bub.append(0.3 * total)
    c = np.zeros(nx)
    c[:nc] = cand['cost'] - cand['carry']
    c[nc:nc + ns] = (held['cost'] + held['carry']) @ W
    c[nc + ns + 2:] = 0.01
    ub = np.concatenate([np.full(nc, np.inf), np.ones(ns) if grouped else q, np.full(2, np.inf),
                         np.full(6, 2.0)])
    r = linprog(c, A_ub=np.array(Aub), b_ub=bub, A_eq=np.array(Aeq), b_eq=beq,
                bounds=list(zip(np.zeros(nx), ub)), method='highs')
    return r.fun - float(held['carry'] @ q)


@pytest.mark.parametrize('grouped', [True, False])
def test_layer_equals_hand_built(grouped):
    m, _ = build(grouped)
    sol = m.solve()
    assert sol.status == 'optimal'
    ref = dense_reference(grouped)
    assert abs(sol.objective - ref) < 1e-9 * max(1, abs(ref)), (sol.objective, ref)


def test_names_duals_checker_relaxation():
    m, (cand, held, groups, ccys, total, buy, sold, cash) = build(True)
    sol = m.solve()
    names = [b[0] for b in sol.binding(50)]
    assert all('[' in n or n == 'turnover' for n in names)
    r = sol.row('kr')
    assert r['labels'] == ['2y', '10y', '30y']
    assert sol.row('cash')['labels'] == ['USD', 'EUR']
    # the checker on the LP's own plan: no violations, same objective
    chk = m.check({'buy': sol['buy'], 'sell': sol['sell']})
    assert chk.violations == []
    assert abs(chk.objective - sol.objective) < 1e-7
    # a plan buying nothing: the kr rows beyond the band are reported by name
    chk0 = m.check({'buy': np.zeros(cand.n), 'sell': np.zeros(groups.n)})
    assert any(v[0].startswith('kr[') for v in chk0.violations)
    # an impossible turnover limit: relaxation names the rows
    m2, _ = build(True, soft=False)
    m2.cons['turnover'].hi[:] = -1.0
    s2 = m2.solve()
    assert s2.status == 'relaxed'
    assert s2.diagnostics['relaxation'][0][0] == 'turnover'


def test_alignment_and_stacking():
    m = Model()
    a = m.const('issuer', {3: 1.0, 5: 2.0})
    b = m.const('issuer', {5: 10.0, 7: 1.0})
    with pytest.raises(ValueError):          # X-OPT4: data with different labels is an error
        a + b
    e = a.sel([5]) + b.sel([5])
    p = e._one()
    assert p.codes.tolist() == [5] and p.const.tolist() == [12.0]
    ix1 = Table('x', 3, columns=dict(issuer=np.array([3, 3, 9]), w=np.ones(3)))
    ix2 = Table('y', 2, columns=dict(issuer=np.array([9, 4]), w=np.array([2.0, 3.0])))
    x = m.var('x', ix1)
    y = m.var('y', ix2)
    s = (A.w * (x + y)).sum(by='issuer')
    assert sorted(s.parts) == ['issuer'] and s._one().codes.tolist() == [3, 4, 9]
    with pytest.raises(ValueError):
        m.subject_to('bad', (x + y) <= 1.0)
