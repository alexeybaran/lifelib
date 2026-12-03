"""test_layer.py ported to the PuLP surface: early and specific errors, the helpers for
awkward forms (abs, bands, max/min, piecewise-linear, goal tiers, masks, data with defaults),
the LP file, plan checks, round-and-repair, update-in-place sessions -- written in PuLP 4's
spelling (``prob.add_variable_dicts``) with data columns; the classic ``LpVariable.dicts``
appears where a test is about variables made without a problem."""
import os
import sys
from collections import defaultdict

import highspy
import numpy as np
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from almopt import (Table, Session, LabelError, ShapeError, NonLinearError,       # noqa: E402
                    MandateError, StructureChanged)
from almopt.pulp import (LpProblem, LpMinimize, LpMaximize, LpVariable, LpSolveStatus, lpSum,     # noqa: E402
                         lpDot, lpPiecewise, lpMax, value, LpStatus, PulpError,
                         LpConstraintGroup)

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
    prob = LpProblem('e')
    x = prob.add_variable_dicts('x', ix, lowBound=0)
    with pytest.raises(ShapeError, match='12 rows'):
        x + np.ones(3)
    with pytest.raises(LabelError, match='plain array'):
        lpDot(ix.price, x, by=ix.ccy) + np.ones(2)
    with pytest.raises(NonLinearError):
        x * x
    with pytest.raises(NonLinearError):
        x[0] * x[1]
    with pytest.raises(AttributeError, match="no attribute 'foo'"):
        ix.foo
    with pytest.raises(LabelError, match="'GBP' is not a label"):
        lpSum(x, by=ix.ccy)[['GBP']]
    with pytest.raises(LabelError, match="no value for \\['EUR'\\]"):
        prob += lpDot(ix.price, x, by=ix.ccy) <= {'USD': 1}, 'q'
    with pytest.raises(LabelError, match='different label spaces'):
        lpSum(x, by=ix.ccy) + lpSum(x, by=ix.rating)
    other = Table('other', 3, columns=dict(price=np.ones(3)))
    with pytest.raises(LabelError, match='cannot be matched'):
        lpDot(other.price, x)
    with pytest.raises(ShapeError, match='stacks'):
        prob += x + LpVariable.dicts('y', other, lowBound=0) <= 1, 'st'
    with pytest.raises(ShapeError, match='has 2 rows'):
        prob += lpSum(x, by=ix.ccy)
    with pytest.raises(TypeError, match='between'):
        bool(lpSum(x) <= 1)
    with pytest.raises(PulpError, match='overlapping'):
        prob += lpSum(x) <= 1, 'dup'
        prob += lpSum(x) <= 2, 'dup'
    with pytest.raises(LabelError, match="upBound of 'z'"):
        LpVariable.dicts('z', ix, upBound=other.price)
    with pytest.raises(TypeError, match='by='):
        lpSum([x[0], x[1]], by=ix.ccy)
    with pytest.raises(MandateError, match='two different variable blocks'):
        p2 = LpProblem('two')
        p2 += lpSum(LpVariable.dicts('w', ix)) <= 1, 'a'
        p2 += lpSum(LpVariable.dicts('w', ix)) <= 1, 'b'
    with pytest.raises(LabelError, match='not a key'):
        LpVariable.dicts('k', ['a', 'b'])['c']
    with pytest.raises(MandateError, match='cannot hold'):
        prob += lpSum(x, by=ix.ccy) * 0.0 + {'USD': 1.0, 'EUR': 1.0} <= 0.0, 'nothing'


def test_unbounded_and_infeasible_are_explained():
    ix = bonds()
    prob = LpProblem('u', LpMaximize)
    x = prob.add_variable_dicts('x', ix, lowBound=0)
    prob += lpSum(x) >= 1, 'some'
    prob += lpDot(ix.carry, x)
    assert LpStatus[prob.solve()] == 'Unbounded'
    assert prob.solution.diagnostics['unbounded'][0].startswith('x[')
    prob = LpProblem('i')
    x = prob.add_variable_dicts('x', ix, lowBound=0, upBound=1)
    prob.addConstraint(lpDot(ix.price, x) >= 100, 'need', relax=1)
    prob.addConstraint(lpSum(x) <= 2, 'cap', relax=5)
    prob += lpSum(x)
    assert LpStatus[prob.solve()] == 'Infeasible'
    assert prob.solution.relaxation[0][0] == 'need'
    assert 'smallest weighted relaxation' in prob.solution.report()


# ------------------------------------------------------------------ helpers

def test_abs_band_max_pwl_against_hand_lp():
    from scipy.optimize import linprog
    ix = bonds()
    d, p = ix.columns['dur'], ix.columns['price']
    prob = LpProblem('h')
    x = prob.add_variable_dicts('x', ix, lowBound=0, upBound=10)
    prob += lpDot(ix.price, x) == 20, 'budget'
    gap = lpDot(ix.dur * ix.price, x) - 150
    prob += abs(lpDot(ix.price, x, by=ix.ccy) - 10) <= 4, 'band'
    prob.setObjective(dev=abs(gap), worst=lpDot(ix.price, x, by=ix.rating).max(),
                      pen=lpPiecewise(lpDot(ix.carry, x), [0, .2, 1], [0, .1, 1]))
    assert LpStatus[prob.solve()] == 'Optimal'
    n = ix.n
    c = np.r_[np.zeros(n), 1, 1, 1]
    Aub, bub = [], []
    Aub.append(np.r_[d * p, -1, 0, 0]); bub.append(150)
    Aub.append(np.r_[-d * p, -1, 0, 0]); bub.append(-150)
    for r in range(4):
        Aub.append(np.r_[p * (ix.columns['rating'] == r), 0, -1, 0]); bub.append(0)
    s1, s2 = 0.5, 9 / 8
    Aub.append(np.r_[s1 * ix.columns['carry'], 0, 0, -1]); bub.append(0)
    Aub.append(np.r_[s2 * ix.columns['carry'], 0, 0, -1]); bub.append(-(0.1 - s2 * 0.2))
    for k in range(2):
        a = p * (ix.columns['ccy'] == k)
        Aub.append(np.r_[a, 0, 0, 0]); bub.append(14)
        Aub.append(np.r_[-a, 0, 0, 0]); bub.append(-6)
    r = linprog(c, A_ub=np.array(Aub), b_ub=bub, A_eq=np.array([np.r_[p, 0, 0, 0]]), b_eq=[20],
                bounds=[(0, 10)] * n + [(None, None)] * 3, method='highs')
    assert abs(value(prob.objective) - r.fun) < 1e-8
    assert set(prob.objective.parts) == {'dev', 'worst', 'pen'}


def test_convexity_is_checked():
    ix = bonds()
    prob = LpProblem('c1', LpMaximize)
    x = prob.add_variable_dicts('x', ix, lowBound=0, upBound=1)
    prob += lpSum(abs(x - 0.5))
    with pytest.raises(NonLinearError, match='maximised'):
        prob.solve()
    prob = LpProblem('c2')
    x = prob.add_variable_dicts('x', ix, lowBound=0, upBound=1)
    prob += lpSum(abs(x - 0.5)) >= 1, 'c'
    prob += lpSum(x)
    with pytest.raises(NonLinearError, match='pushed up'):
        prob.solve()
    with pytest.raises(NonLinearError, match='not convex'):
        lpPiecewise(lpSum(LpVariable.dicts('z', ix)), [0, 1, 2], [0, 2, 3])
    prob = LpProblem('c4', LpMaximize)
    x = prob.add_variable_dicts('x', ix, lowBound=0, upBound=1)
    prob.setObjective(worst=lpDot(ix.price, x, by=ix.ccy).min(), c=-lpSum(x))   # maximin
    assert LpStatus[prob.solve()] == 'Optimal'
    prob = LpProblem('c5')                                  # elementwise max of two dicts
    x = prob.add_variable_dicts('x', ix, lowBound=0, upBound=1)
    prob += lpSum(x) >= 3, 'some'
    prob += lpSum(lpMax(ix.price * x, 0.5 * x + 0.1))
    assert LpStatus[prob.solve()] == 'Optimal'


def test_goal_tiers_are_lexicographic():
    ix = bonds()
    prob = LpProblem('t', LpMaximize)
    x = prob.add_variable_dicts('x', ix, lowBound=0, upBound=10)
    prob += lpDot(ix.price, x) <= 20, 'budget'
    prob.addConstraint(lpDot(ix.price, x, by=ix.ccy) >= 15, 'goal1', tier=1)   # 30 > 20
    prob.addConstraint(lpDot(ix.dur, x) >= 300, 'goal2', tier=2)
    prob += lpDot(ix.carry, x), 'carry'
    prob.solve()
    t1, t2 = prob.solution.tiers
    assert t1['tier'] == 1 and abs(t1['penalty'] - 10.0) < 1e-6
    assert t2['penalty'] < 1e-6
    assert 'goal tier 1' in prob.solution.report()


def test_masks_defaults_names_and_rows():
    ix = bonds()
    prob = LpProblem('w', LpMaximize)
    x = prob.add_variable_dicts('x', ix, lowBound=0, upBound=5)
    value_ = ix.price * x
    low = (ix.rating == 'BBB') | (ix.rating == 'A')
    caps = defaultdict(lambda: 3.0, {'AAA': 8.0})
    g = prob.addConstraint(lpSum(value_, by=ix.rating) <= caps, 'caps')
    prob += lpSum(value_[low]) <= 2.5, 'lowgrade'
    prob += lpSum(value_[ix.ccy.isin(['EUR'])]) >= 1, 'eur'
    prob += lpDot(ix.carry, x)
    prob.solve()
    v = dict(zip(g.labels, value(lpSum(value_, by=ix.rating))))
    assert v['AAA'] <= 8 + 1e-9 and all(v[k] <= 3 + 1e-9 for k in v if k != 'AAA')
    assert value(lpSum(value_[low])) <= 2.5 + 1e-9
    assert isinstance(prob.constraints['caps'], LpConstraintGroup)
    assert prob.constraints['caps']['AAA'].slack == pytest.approx(8 - v['AAA'])
    assert len(prob.constraints['caps'].pi) == len(v)
    assert isinstance(prob.constraints['lowgrade'].pi, float)
    byi = prob.addConstraint(lpDot(ix.price, x, by=ix.issuer) <= 100, 'issuer')
    assert byi['2'].name == 'issuer[2]' and byi[2].name == 'issuer[2]'      # text or code
    txt = prob.show('caps')
    assert 'caps[AAA]' in txt and '<= 8' in txt
    # PuLP's element access on a dict of expressions
    post = 2.0 + x
    assert value(post[3]) == pytest.approx(2.0 + x[3].varValue)
    assert x[3].name == 'x_3' and x[3] in set(x.values()) and len(x) == ix.n


def test_lp_and_mps_files_round_trip_through_highs(tmp_path):
    ix = bonds()
    prob = LpProblem('lp', LpMinimize)
    x = prob.add_variable_dicts('x', ix, lowBound=0, upBound=5)
    prob += lpDot(ix.price, x).between(5, 20), 'budget'
    prob += lpDot(ix.price, x, by=ix.ccy) >= 2, 'ccy'
    prob += -lpDot(ix.carry, x), 'c'
    prob.solve()
    for f in (tmp_path / 'm.lp', tmp_path / 'm.mps'):
        (prob.writeLP if f.suffix == '.lp' else prob.writeMPS)(str(f))
        h = highspy.Highs()
        h.setOptionValue('output_flag', False)
        h.readModel(str(f))
        h.run()
        assert abs(h.getInfo().objective_function_value - value(prob.objective)) < 1e-9


def test_check_plan_and_report_terms():
    ix = bonds()
    prob = LpProblem('chk')
    x = prob.add_variable_dicts('x', ix, lowBound=0, upBound=5)
    prob += lpDot(ix.price, x) <= 10, 'budget'
    prob.addConstraint(lpDot(ix.dur, x) == 50, 'kr', penalty=0.1)
    prob.setObjective(cost=-lpDot(ix.carry, x))
    prob.solve()
    chk = prob.check({'x': value(x)})
    assert chk.ok and abs(chk.objective - value(prob.objective)) < 1e-7
    bad = prob.check({x: np.full(ix.n, 5.0)})
    assert not bad.ok and bad.by_group() == {'budget': 1}


def test_elastic_family():
    """PuLP's elastic sub-problem on a family of rows (one statement, all labels)."""
    ix = bonds()
    prob = LpProblem('el')
    x = prob.add_variable_dicts('x', ix, lowBound=0, upBound=1)
    con = lpDot(ix.price, x, by=ix.ccy) >= 100.0             # unreachable: 12 bonds <= 1.1
    from almopt.pulp import FixedElasticSubProblem
    sub = FixedElasticSubProblem(con, penalty=1.0)
    prob.extend(sub)
    prob += lpSum(x), 'units'
    assert LpStatus[prob.solve()] == 'Optimal'
    assert sub.isViolated()
    lhs = sub.findLHSValue()
    assert np.allclose(lhs, value(lpDot(ix.price, x, by=ix.ccy)))


# ------------------------------------------------------------------ round and repair

def test_round_and_repair_paths():
    ix = bonds(30, seed=3)
    for lot, mt, K, need in ((0.5, 1.0, 4, 8.0), (3.0, 2.0, 2, 9.99)):
        prob = LpProblem('r')
        x = prob.add_variable_dicts('x', ix, lowBound=0, upBound=5)
        prob += lpDot(ix.price, x) <= 10, 'budget'
        prob += lpDot(ix.price, x) >= need, 'need'
        prob += -lpDot(ix.carry, x)
        prob.discrete(x, lot=lot, minTicket=mt, maxNames=K, weight=ix.price)
        st = prob.solve(method='round')
        v = value(x)
        assert (v > 1e-9).sum() <= K
        if LpStatus[st] == 'Optimal':
            assert np.allclose(v / lot, np.round(v / lot))
            assert np.all((v == 0) | (v >= mt - 1e-9))
        else:
            assert prob.solution.relaxation[0][0] == 'need'


def test_integer_variables_go_to_highs():
    ix = bonds(8, seed=2)
    prob = LpProblem('mip', LpMaximize)
    x = prob.add_variable_dicts('x', ix, lowBound=0, upBound=3, cat='Integer')
    prob += lpDot(ix.price, x) <= 7.5, 'budget'
    prob += lpDot(ix.carry, x)
    assert LpStatus[prob.solve()] == 'Optimal' and prob.isMIP()
    v = value(x)
    assert np.allclose(v, np.round(v)) and v @ ix.columns['price'] <= 7.5 + 1e-9


# ------------------------------------------------------------------ sessions

def toy_build(data):
    ix, target, cap = data
    prob = LpProblem('s')
    x = prob.add_variable_dicts('x', ix, lowBound=0, upBound=5)
    prob += lpDot(ix.price, x) <= cap, 'budget'
    prob.addConstraint(lpDot(ix.dur, x) == target, 'dur', penalty=0.01)
    prob += lpDot(ix.price, x, by=ix.ccy) >= 1.0, 'ccy'
    prob.setObjective(c=-lpDot(ix.carry, x))
    prob.tieBreak(x, 1e-7 * np.arange(ix.n))
    prob.x = x
    return prob


def solved(prob):
    prob.solve()
    return prob.solution


def test_session_modes_reproduce_cold():
    ix = bonds(40, seed=4)
    seq = [(ix, 100 + 3 * k, 10 + 0.1 * k) for k in range(6)]
    seq.append((bonds(40, seed=5), 120, 10))
    seq.append((bonds(35, seed=6), 120, 10))
    ref = [solved(toy_build(d)) for d in seq]
    for mode, carry in (('cold', 'same'), ('reuse', 'same'), ('warm', 'same'),
                        ('warm', 'label')):
        s = Session(toy_build, mode=mode, carry=carry)
        sols = [s.solve(d) for d in seq]
        for a, b in zip(sols, ref):
            assert abs(a.objective - b.objective) < 1e-9
            if mode in ('cold', 'reuse'):
                assert np.array_equal(a.x, b.x)
            else:
                assert np.allclose(a.x, b.x, atol=1e-7)
            assert LpStatus[a.m.status] == 'Optimal'          # PuLP's view of the session
            assert np.allclose(value(a.m.x), a[a.m.x])
        if mode == 'warm':
            assert s.stats['hot'] >= 4 and (s.stats['by_label'] >= 1) == (carry == 'label')
    s = Session(toy_build, mode='warm')
    s.solve(seq[0], changing={'bond.price'})
    s.solve(seq[1], changing={'bond'})
    with pytest.raises(StructureChanged, match='not declared'):
        s.solve(seq[6], changing={'bond.price'})


def test_session_pricing_matches_full():
    ix = bonds(200, seed=7)
    seq = [(ix, 400 + 10 * k, 30) for k in range(4)]
    s = Session(toy_build, mode='warm')
    for d in seq:
        full = solved(toy_build(d))
        pr = s.solve(d, pricing={'x': dict(k0=20)})
        assert abs(full.objective - pr.objective) < 1e-9
    assert s.stats['by_label'] >= 1


def test_classic_and_pulp4_variables_mix():
    """A problem adopts classic (problem-less) variables wherever they appear, also inside
    an expression built from its own variables; the problem's own expressions skip the
    adoption walk (``Model.adopt``) but must still reach the same LP."""
    ix = bonds()
    lps = []
    for mode in ('pulp4', 'classic', 'mixed'):
        prob = LpProblem(mode, LpMaximize)
        x = prob.add_variable_dicts('x', ix, lowBound=0, upBound=2) if mode != 'classic' \
            else LpVariable.dicts('x', ix, lowBound=0, upBound=2)
        y = LpVariable.dicts('y', ix, lowBound=0, upBound=1) if mode != 'pulp4' \
            else prob.add_variable_dicts('y', ix, lowBound=0, upBound=1)
        z = prob.add_variable('z', lowBound=0, upBound=3)
        prob += lpDot(ix.price, x + y) + z <= 10, 'budget'
        prob += lpDot(ix.carry, x) + lpDot(ix.dur * 0.001, y) + 0.01 * z, 'carry'
        assert prob.solve().status == LpSolveStatus.Optimal
        lps.append(prob.compile())
        assert set(prob.blocks) == {'x', 'y', 'z'}
    for k in ('cost', 'col_lb', 'col_ub', 'row_lo', 'row_hi', 'A_indptr', 'A_indices', 'A_data'):
        assert all(np.array_equal(getattr(lps[0], k), getattr(o, k)) for o in lps[1:]), k
    other = LpProblem('other')                     # a problem's variables in another problem
    other += lpSum(x) >= 1, 'some'
    other += lpSum(x), 'units'
    assert other.solve().status == LpSolveStatus.Optimal and 'x' in other.blocks
