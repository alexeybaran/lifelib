"""The surface of the layer: early and specific errors, the helpers for awkward forms
(abs, bands, max/min, piecewise-linear, goal tiers, where, data with defaults), reports and
the text dump, round-and-repair paths, update-in-place sessions."""
import os
import sys

import highspy
import numpy as np
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from almopt.model import Model                                 # noqa  (internal engine)
from almopt.expr import A                                      # noqa  (internal engine)
from almopt import (Table, Session, LabelError, ShapeError, NonLinearError,  # noqa
                    MandateError, StructureChanged)
from almopt.solve import check_plan                                                    # noqa

NAMES = dict(ccy=('USD', 'EUR'), rating=('AAA', 'AA', 'A', 'BBB'))


def bonds(n=12, seed=1):
    rng = np.random.default_rng(seed)
    return Table('bond', columns=dict(ccy=rng.integers(0, 2, n), rating=rng.integers(0, 4, n),
                                    price=rng.uniform(.9, 1.1, n), carry=rng.uniform(0, .05, n),
                                    dur=rng.uniform(1, 20, n), issuer=rng.integers(0, 4, n)),
                 names=NAMES)


# ------------------------------------------------------------------ errors

def test_errors_are_early_and_specific():
    ix = bonds()
    m = Model('e')
    x = m.var('x', ix)
    with pytest.raises(ShapeError, match='12 rows'):
        x + np.ones(3)
    with pytest.raises(LabelError, match='plain array'):
        (A.price * x).sum(by='ccy') + np.ones(2)
    with pytest.raises(NonLinearError):
        x * x
    with pytest.raises(LabelError, match="no attribute 'foo'"):
        (A.foo * x).sum()
    with pytest.raises(LabelError, match="'GBP' is not a label"):
        x.sum(by='ccy').sel(['GBP'])
    with pytest.raises(LabelError, match="no value for \\['EUR'\\]"):
        m.subject_to('q', (A.price * x).sum(by='ccy') <= m.const('ccy', {'USD': 1}))
    with pytest.raises(LabelError, match='different label spaces'):
        x.sum(by='ccy') + x.sum(by='rating')
    with pytest.raises(LabelError, match='different labels'):
        m.const('ccy', {'USD': 1.0}) + m.const('ccy', {'EUR': 1.0})
    with pytest.raises(ShapeError, match='stacks'):
        y = m.var('y', Table('other', 3, columns=dict(price=np.ones(3))))
        m.subject_to('st', x + y <= 1)
    with pytest.raises(ShapeError, match='has 2 rows'):
        m.minimize(c=x.sum(by='ccy'))
    with pytest.raises(MandateError, match='cannot hold'):
        m.subject_to('nothing', m.const('ccy', {'USD': 1.0, 'EUR': 1.0}) <= 0.0)
    with pytest.raises(TypeError, match='between'):
        bool(x.sum() <= 1)
    with pytest.raises(TypeError, match='per-row attribute'):
        bool(A.price > 1)
    with pytest.raises(MandateError, match='two models'):
        x + Model('other').var('z', ix)
    with pytest.raises(ShapeError, match='has shape'):
        Table('bad', 3, columns=dict(a=np.ones(4)))
    with pytest.raises(LabelError, match='not unique'):
        Table('k', columns=dict(c=np.array([1, 1])), key='c')
    with pytest.raises(LabelError, match='names'):
        m.const('ccy', {'USD': 1.0, 'EUR': 2.0}) * 1.0 + m.const(
            Table('cc', columns=dict(ccy=np.arange(2)), key='ccy', names=dict(ccy=('EUR', 'USD'))),
            1.0)
    with pytest.raises(TypeError):
        m.subject_to('bad', 3.0)
    with pytest.raises(MandateError, match='exists'):
        m.var('x', ix)


def test_unbounded_and_infeasible_are_explained():
    ix = bonds()
    m = Model('u')
    x = m.var('x', ix)
    m.subject_to('some', x.sum() >= 1)
    m.maximize(carry=(A.carry * x).sum())
    s = m.solve()
    assert s.status == 'unbounded' and s.diagnostics['unbounded'][0].startswith('x[')
    assert 'run away' in s.report()
    m = Model('i')
    x = m.var('x', ix, ub=1)
    m.subject_to('need', (A.price * x).sum() >= 100, relax=1)
    m.subject_to('cap', x.sum() <= 2, relax=5)
    s = m.solve()
    assert s.status == 'relaxed' and s.relaxation[0][0] == 'need'
    assert 'smallest weighted relaxation' in s.report()


# ------------------------------------------------------------------ helpers

def brute_lp(c, A_ub, b_ub, A_eq=None, b_eq=None, bounds=None):
    from scipy.optimize import linprog
    return linprog(c, A_ub=A_ub, b_ub=b_ub, A_eq=A_eq, b_eq=b_eq, bounds=bounds, method='highs')


def test_abs_band_max_pwl_against_hand_lp():
    ix = bonds()
    d, p = ix['dur'], ix['price']
    m = Model('h')
    x = m.var('x', ix, ub=10)
    m.subject_to('budget', (A.price * x).sum() == 20)
    gap = (A.dur * A.price * x).sum() - 150
    m.subject_to('band', abs((A.price * x).sum(by='ccy') - 10) <= 4)        # |x - t| <= b
    m.minimize(dev=abs(gap), worst=(A.price * x).sum(by='rating').max(),
               pen=m.pwl((A.carry * x).sum(), [0, .2, 1], [0, .1, 1]))
    s = m.solve()
    assert s.ok
    n = ix.n
    # columns: x (n), t_abs, t_max, t_pwl
    c = np.r_[np.zeros(n), 1, 1, 1]
    Aub, bub = [], []
    Aub.append(np.r_[d * p, -1, 0, 0]); bub.append(150)
    Aub.append(np.r_[-d * p, -1, 0, 0]); bub.append(-150)
    for r in range(4):
        Aub.append(np.r_[p * (ix['rating'] == r), 0, -1, 0]); bub.append(0)
    s1, s2 = 0.5, 9 / 8
    Aub.append(np.r_[s1 * ix['carry'], 0, 0, -1]); bub.append(0)
    Aub.append(np.r_[s2 * ix['carry'], 0, 0, -1]); bub.append(-(0.1 - s2 * 0.2))
    for k in range(2):
        a = p * (ix['ccy'] == k)
        Aub.append(np.r_[a, 0, 0, 0]); bub.append(14)
        Aub.append(np.r_[-a, 0, 0, 0]); bub.append(-6)
    r = brute_lp(c, np.array(Aub), bub, np.array([np.r_[p, 0, 0, 0]]), [20],
                 [(0, 10)] * n + [(None, None)] * 3)
    assert abs(s.objective - r.fun) < 1e-8, (s.objective, r.fun)
    assert set(s.parts) == {'dev', 'worst', 'pen'}


def test_convexity_is_checked():
    ix = bonds()
    m = Model('c1')
    x = m.var('x', ix, ub=1)
    m.maximize(abs(x - 0.5).sum())
    with pytest.raises(NonLinearError, match='maximised'):
        m.solve()
    m = Model('c2')
    x = m.var('x', ix, ub=1)
    m.subject_to('c', abs(x - 0.5).sum() >= 1)
    m.minimize(x.sum())
    with pytest.raises(NonLinearError, match='pushed up'):
        m.solve()
    with pytest.raises(NonLinearError, match='not convex'):
        Model('c3').pwl(Model('c3').var('z', ix).sum(), [0, 1, 2], [0, 2, 3])
    m = Model('c4')
    x = m.var('x', ix, ub=1)
    m.maximize(worst=(A.price * x).sum(by='ccy').min(), c=-x.sum())    # maximin: allowed
    assert m.solve().ok


def test_goal_tiers_are_lexicographic():
    ix = bonds()
    m = Model('t')
    x = m.var('x', ix, ub=10)
    m.subject_to('budget', (A.price * x).sum() <= 20)
    m.subject_to('goal1', (A.price * x).sum(by='ccy') >= 15, tier=1)       # unreachable: 15+15
    m.subject_to('goal2', (A.dur * x).sum() >= 300, tier=2)
    m.maximize(carry=(A.carry * x).sum())
    s = m.solve()
    t1, t2 = s.tiers
    assert t1['tier'] == 1 and abs(t1['penalty'] - 10.0) < 1e-6        # 30 needed, 20 budget
    assert t2['penalty'] < 1e-6
    under = {n: a for n, side, a, _ in s.soft_use()}
    assert abs(sum(v for k, v in under.items() if k.startswith('goal1')) - 10) < 1e-6
    assert 'goal tier 1' in s.report()


def test_where_default_and_names():
    ix = bonds()
    m = Model('w')
    x = m.var('x', ix, ub=5)
    bbb = (A.price * x).where((A.rating == 'BBB') | (A.rating == 'A')).sum()
    caps = m.const('rating', {'AAA': 8.0}, default=3.0)
    m.subject_to('caps', (A.price * x).sum(by='rating') <= caps)
    m.subject_to('lowgrade', bbb <= 2.5)
    m.subject_to('eur', (A.price * x).where(A.ccy.isin(['EUR'])).sum() >= 1)
    m.maximize(carry=(A.carry * x).sum())
    s = m.solve()
    v = s.eval((A.price * x).sum(by='rating'), labels=True)
    assert v['AAA'] <= 8 + 1e-9 and all(v[k] <= 3 + 1e-9 for k in v if k != 'AAA')
    assert s.eval(bbb) <= 2.5 + 1e-9
    assert s.row('caps')['labels'] == [l for l in ('AAA', 'AA', 'A', 'BBB') if l in v]
    txt = m.show('caps')
    assert 'caps[AAA]' in txt and '<= 8' in txt
    assert 'model' in m.show() and 'blocks' in m.show()


def test_lp_text_round_trips_through_highs(tmp_path):
    ix = bonds()
    m = Model('lp')
    x = m.var('x', ix, ub=5)
    m.subject_to('budget', (A.price * x).sum().between(5, 20))
    m.subject_to('ccy', (A.price * x).sum(by='ccy') >= 2)
    m.minimize(c=-(A.carry * x).sum())
    s = m.solve()
    f = tmp_path / 'm.lp'
    f.write_text(m.to_lp())
    h = highspy.Highs()
    h.setOptionValue('output_flag', False)
    h.readModel(str(f))
    h.run()
    assert abs(h.getInfo().objective_function_value - s.objective) < 1e-9


def test_check_plan_and_report_terms():
    ix = bonds()
    m = Model('chk')
    x = m.var('x', ix, ub=5)
    m.subject_to('budget', (A.price * x).sum() <= 10)
    m.subject_to('kr', (A.dur * x).sum() == 50, soft=0.1)
    m.minimize(cost=-(A.carry * x).sum())
    s = m.solve()
    chk = m.check({'x': s['x']})
    assert chk.ok and abs(chk.objective - s.objective) < 1e-7
    bad = m.check({x: np.full(ix.n, 5.0)})
    assert not bad.ok and bad.by_group() == {'budget': 1}
    assert 'Check' in repr(bad)


# ------------------------------------------------------------------ round and repair

def test_round_and_repair_paths():
    ix = bonds(30, seed=3)
    for lot, mt, K, need in ((0.5, 1.0, 4, 8.0), (3.0, 2.0, 2, 9.99)):
        m = Model('r')
        x = m.var('x', ix, ub=5)
        m.subject_to('budget', (A.price * x).sum() <= 10)
        m.subject_to('need', (A.price * x).sum() >= need)
        m.minimize(c=-(A.carry * x).sum())
        m.discrete(x, lot=lot, min_ticket=mt, max_names=K, weight=ix['price'])
        s = m.solve(method='round')
        v = s['x']
        assert (v > 1e-9).sum() <= K
        if s.status == 'optimal':
            assert np.allclose(v / lot, np.round(v / lot))
            assert np.all((v == 0) | (v >= mt - 1e-9))
        else:                       # whole lots cannot meet `need`: explained by name
            assert s.status == 'relaxed' and s.relaxation[0][0] == 'need'
    m = Model('r2')                 # minimum tickets that cannot all hold: retry path
    x = m.var('x', ix, ub=5)
    m.subject_to('budget', (A.price * x).sum() <= 3)
    m.minimize(c=-(A.carry * x).sum() - 1e-3 * x.sum())
    m.discrete(x, min_ticket=np.full(ix.n, 1.5))
    s = m.solve(method='round')
    assert s.status == 'optimal' and s.diagnostics['repair_tries'] >= 1


# ------------------------------------------------------------------ sessions

def toy_build(data):
    ix, target, cap = data
    m = Model('s')
    x = m.var('x', ix, ub=5)
    m.subject_to('budget', (A.price * x).sum() <= cap)
    m.subject_to('dur', (A.dur * x).sum() == target, soft=0.01)
    m.subject_to('ccy', (A.price * x).sum(by='ccy') >= 1.0)
    m.minimize(c=-(A.carry * x).sum())
    m.tiebreak(x, 1e-7 * np.arange(ix.n))
    return m


def test_session_modes_reproduce_cold():
    ix = bonds(40, seed=4)
    seq = [(ix, 100 + 3 * k, 10 + 0.1 * k) for k in range(6)]
    seq.append((bonds(40, seed=5), 120, 10))                   # new numbers, same pattern?
    seq.append((bonds(35, seed=6), 120, 10))                   # another structure
    ref = [toy_build(d).solve() for d in seq]
    for mode, carry in (('cold', 'same'), ('reuse', 'same'), ('warm', 'same'),
                        ('warm', 'label')):
        s = Session(toy_build, mode=mode, carry=carry)
        sols = [s.solve(d) for d in seq]
        for a, b in zip(sols, ref):
            assert abs(a.objective - b.objective) < 1e-9
            if mode in ('cold', 'reuse'):
                assert np.array_equal(a.x, b.x)                # bit-equal
            else:
                assert np.allclose(a.x, b.x, atol=1e-7)
        if mode == 'warm':
            assert s.stats['hot'] >= 4 and (s.stats['by_label'] >= 1) == (carry == 'label')
    s = Session(toy_build, mode='warm')
    s.solve(seq[0], changing={'bond.price'})
    s.solve(seq[1], changing={'bond'})
    with pytest.raises(StructureChanged, match='not declared'):
        s.solve(seq[6], changing={'bond.price'})
    with pytest.raises(StructureChanged, match='structure changed'):
        ss = Session(toy_build)
        ss.solve(seq[0])
        ss.solve(seq[7], expect='same')
    with pytest.raises(ValueError):
        Session(toy_build, mode='hot')
    with pytest.raises(ValueError):
        Session(toy_build, carry='all')


def test_session_pricing_matches_full():
    ix = bonds(200, seed=7)
    seq = [(ix, 400 + 10 * k, 30) for k in range(4)]
    s = Session(toy_build, mode='warm')
    for d in seq:
        full = toy_build(d).solve()
        pr = s.solve(d, pricing={'x': dict(k0=20)})
        assert abs(full.objective - pr.objective) < 1e-9
    assert s.stats['by_label'] >= 1
