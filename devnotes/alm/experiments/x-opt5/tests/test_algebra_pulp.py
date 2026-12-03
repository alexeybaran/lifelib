"""The property tests of test_algebra.py, written in the PuLP surface (almopt.pulp): the same
random models (held units in sell groups, candidates, a keyed key-rate space, a stacked
post-trade position over ``held | cand``) and the same family of expressions -- written with
``prob.add_variable_dicts``, ``lpSum``/``lpDot`` (``by=``), data columns, ``e[mask]``, ``e[held.grp]``, dicts and
defaultdicts as data -- checked against dense NumPy label by label, both (a) by evaluating
the expressions and (b) through the compiled matrix; and random mandates against scipy's
linprog."""
import os
import sys
from collections import defaultdict

import numpy as np
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from almopt import Table                                        # noqa: E402
from almopt.pulp import (LpProblem, LpMinimize, lpSum, lpDot,   # noqa: E402
                         LpStatus, value)
from almopt.lp import csc                                        # noqa: E402

SEEDS = range(60)


def case(seed):
    rng = np.random.default_rng(seed)
    nh, nc, ng, ni = rng.integers(3, 25), rng.integers(2, 20), rng.integers(1, 6), 6
    K = Table('krk', 3, columns=dict(key=np.arange(3), target=rng.normal(size=3)), key='key',
              names=dict(key=('2y', '10y', '30y')))
    mk = lambda n: dict(issuer=rng.integers(-1, ni, n), ccy=rng.integers(0, 2, n),
                        rating=rng.integers(0, 3, n), w=rng.normal(size=n),
                        kr=rng.normal(size=(n, 3)), q=rng.uniform(0.5, 2, n))
    ha, ca = mk(nh), mk(nc)
    ha['grp'] = rng.integers(0, ng, nh)
    names = dict(ccy=('USD', 'EUR'), rating=('A', 'B', 'C'))
    held = Table('held', nh, columns=ha, cols=dict(kr=K), names=names)
    cand = Table('cand', nc, columns=ca, cols=dict(kr=K), names=names)
    groups = Table('grp', ng, columns=dict(grp=np.arange(ng)), key='grp')
    return rng, K, held, cand, groups


def model(seed):
    rng, K, held, cand, groups = case(seed)
    units = held | cand
    prob = LpProblem(f'p{seed}', LpMinimize)
    x = prob.add_variable_dicts('x', cand, lowBound=0)
    g = prob.add_variable_dicts('g', groups, lowBound=0, upBound=1)
    sold = held.q * g[held.grp]
    post = held.q - held.w * sold + x
    E = {
        'total': lpSum(post),
        'issuer': lpDot(units.w, post, by=units.issuer),
        'kr': lpDot(units.kr, post),
        'kr_vs_target': lpDot(units.kr, post) - K.target,
        'ccy_rating': lpDot(units.w, post, by=(units.ccy, units.rating)),
        'eur': lpSum((units.w * post)[units.ccy == 'EUR'], by=units.issuer),
        'sel': lpDot(units.w, post, by=units.rating)[['A', 'C']],
        'drop': lpDot(units.w, post, by=units.issuer).drop([0]),
        'scalar+': lpDot(units.w, post, by=units.ccy) + 2.5 * lpSum(x),
        'cash': {'USD': 1.0, 'EUR': 2.0} - lpDot(cand.w, x, by=cand.ccy),
        'default': lpDot(units.w, post, by=units.rating) - defaultdict(lambda: 1.0, {'B': 3.0}),
        'groups': lpDot(held.q, sold, by=held.grp),
        'neg': -lpDot(units.kr, post) / 2.0,
    }
    return rng, prob, (held, cand, groups, K), (x, g), E


def dense(seed, xv, gv):
    """The same quantities by hand: {name: {label text: value}}."""
    rng, K, held, cand, groups = case(seed)
    h, c = held.columns, cand.columns
    sold = h['q'] * gv[h['grp']]
    ph = h['q'] - h['w'] * sold
    pc = xv
    out = {}

    def by(fields, vh, vc, keep_h=None, keep_c=None):
        d = {}
        for vals, at, keep in ((vh, h, keep_h), (vc, c, keep_c)):
            for r in range(len(vals)):
                if keep is not None and not keep[r]:
                    continue
                codes = tuple(at[f][r] for f in fields)
                if min(codes) < 0:
                    continue
                lab = ','.join(lbl(f, v) for f, v in zip(fields, codes))
                d[lab] = d.get(lab, 0.0) + vals[r]
        return d

    def lbl(f, v):
        return {'ccy': ('USD', 'EUR'), 'rating': ('A', 'B', 'C')}.get(f, None)[v] \
            if f in ('ccy', 'rating') else str(v)

    keys = ('2y', '10y', '30y')
    out['total'] = {'': ph.sum() + pc.sum()}
    out['issuer'] = by(('issuer',), h['w'] * ph, c['w'] * pc)
    kr = h['kr'].T @ ph + c['kr'].T @ pc
    out['kr'] = dict(zip(keys, kr))
    out['kr_vs_target'] = dict(zip(keys, kr - K['target']))
    out['ccy_rating'] = by(('ccy', 'rating'), h['w'] * ph, c['w'] * pc)
    out['eur'] = by(('issuer',), h['w'] * ph, c['w'] * pc, h['ccy'] == 1, c['ccy'] == 1)
    r = by(('rating',), h['w'] * ph, c['w'] * pc)
    out['sel'] = {k: v for k, v in r.items() if k in ('A', 'C')}
    out['drop'] = {k: v for k, v in out['issuer'].items() if k != '0'}
    cc = by(('ccy',), h['w'] * ph, c['w'] * pc)
    out['scalar+'] = {k: v + 2.5 * pc.sum() for k, v in cc.items()}
    xc = by(('ccy',), np.zeros(0), c['w'] * pc)
    out['cash'] = {'USD': 1.0 - xc.get('USD', 0.0), 'EUR': 2.0 - xc.get('EUR', 0.0)}
    out['default'] = {k: v - (3.0 if k == 'B' else 1.0) for k, v in r.items()}
    gs = {}
    for i in range(len(sold)):
        gs[str(h['grp'][i])] = gs.get(str(h['grp'][i]), 0.0) + h['q'][i] * sold[i]
    out['groups'] = gs
    out['neg'] = dict(zip(keys, -kr / 2.0))
    return out


@pytest.mark.parametrize('seed', SEEDS)
def test_expressions_equal_dense_numpy(seed):
    rng, prob, ixs, (x, g), E = model(seed)
    for name, e in E.items():
        prob.addConstraint(e.between(0.0, None), name, penalty=1.0)   # keeps every row
    lp = prob.compile()                          # adopts the variables, assigns columns
    xv = rng.uniform(0, 2, x.var.n)
    gv = rng.uniform(0, 1, g.var.n)
    ref = dense(seed, xv, gv)
    z = np.zeros(lp.ncol)
    z[x.var.start:x.var.start + x.var.n] = xv
    z[g.var.start:g.var.start + g.var.n] = gv
    # (a) the expressions' own evaluation
    for name, e in E.items():
        p = e.one()
        got = dict(zip((prob.decode(p.space, c) for c in p.codes), p.values(z)))
        want = ref[name]
        for k in set(got) | set(want):            # absent rows are exact zeros on both sides
            assert abs(got.get(k, 0.0) - want.get(k, 0.0)) < 1e-9, (seed, name, k, got, want)
    # (b) the compiled rows: A z + const = value (rows that keep variables)
    act = csc(lp) @ z
    for gname in E:
        grp = prob.cons[gname]
        for i, c in enumerate(grp.part.codes):
            lab = prob.decode(grp.part.space, c)
            const = -grp.lo[i]                         # lo = 0 - const
            assert abs(act[grp.start + i] + const - ref[gname].get(lab, 0.0)) < 1e-8, \
                (seed, gname, lab)


@pytest.mark.parametrize('seed', range(20))
def test_solve_equals_dense_lp(seed):
    """A random mandate (budget, issuer caps, key-rate band, turnover) written in the PuLP
    surface equals the same LP written densely and solved by scipy's linprog."""
    from scipy.optimize import linprog
    rng, prob, (held, cand, groups, K), (x, g), E = model(seed)
    units = held | cand
    h, c = held.columns, cand.columns
    sold = held.q * g[held.grp]
    post = held.q - sold + x
    tot = float(h['q'].sum()) + 1.0
    prob += lpDot(cand.w, x) - lpDot(held.w, sold) <= 0.5, 'budget'
    prob += lpDot(abs(units.w), post, by=units.issuer) <= 0.6 * tot, 'cap'
    prob += lpDot(units.kr, post).between(-5.0, 5.0), 'kr'
    prob += lpSum(x) + lpSum(sold) <= 0.3 * tot, 'turn'
    prob += lpDot(cand.w, x) + lpDot(held.rating, sold) - 0.1 * lpSum(x), 'obj'
    status = prob.solve()
    nc, ng, nh = cand.n, groups.n, held.n
    Q = np.zeros((nh, ng))
    Q[np.arange(nh), h['grp']] = h['q']
    rows, b = [], []
    rows.append(np.r_[c['w'], -(h['w'] @ Q)]); b.append(0.5)
    for i in np.unique(np.r_[h['issuer'], c['issuer']]):
        if i < 0:
            continue
        mh, mc = h['issuer'] == i, c['issuer'] == i
        rows.append(np.r_[np.abs(c['w']) * mc, -(np.abs(h['w']) * mh) @ Q])
        b.append(0.6 * tot - (np.abs(h['w']) * mh) @ h['q'])
    for j in range(3):
        a = np.r_[c['kr'][:, j], -(h['kr'][:, j] @ Q)]
        k0 = h['kr'][:, j] @ h['q']
        rows += [a, -a]; b += [5.0 - k0, 5.0 + k0]
    rows.append(np.r_[np.ones(nc), np.ones(nh) @ Q]); b.append(0.3 * tot)
    cost = np.r_[c['w'] - 0.1, h['rating'] @ Q]
    r = linprog(cost, A_ub=np.array(rows), b_ub=b,
                bounds=[(0, None)] * nc + [(0, 1)] * ng, method='highs')
    if r.status == 2:
        assert LpStatus[status] == 'Infeasible' and prob.solution.relaxation
        return
    assert LpStatus[prob.status] == 'Optimal'
    assert abs(value(prob.objective) - r.fun) < 1e-8 * max(1, abs(r.fun)), \
        (seed, value(prob.objective), r.fun)
    # PuLP's per-variable values agree with the solution arrays
    assert np.allclose([x[i].varValue for i in range(cand.n)], value(x))
