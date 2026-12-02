"""X-OPT tests: kernel against an independent per-flow loop, the builder, the LP decision and
its contract, infeasibility explanation, determinism, pricing = full LP, components = whole,
subset selection, rules, and a short portfolio run with identities and the independent replay."""
import math
import os
import sys
from dataclasses import replace

import numpy as np
import pytest
import scipy.sparse as sp

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.dirname(HERE), os.path.join(os.path.dirname(HERE), 'portfolio')]

import optlib                                          # noqa: E402
from optlib import rules                               # noqa: E402
from optlib.rules import plan_to_x                     # noqa: E402
from optlib.solve import check, highs_solve, solve_components  # noqa: E402
from optlib.problem import build, terms_hash, Candidates  # noqa: E402
from xo import gen, ue, market                         # noqa: E402
from xo.market import KEY_TENORS, keyrate_weight       # noqa: E402

MD = optlib.default_mandate(carry_weight=0.2)


@pytest.fixture(scope='module')
def inst():
    i = gen.Instance(N=600, M=400, ncur=2, B=12)
    return i, i.state(), i.cands(), i.target(), i.mkt()


# ---------------------------------------------------------------------------- kernel

def naive_value(book, path, a, unit, shock=None):
    """Per-flow loop on the NS formula directly; shock = (ccy, key) bumps the zero rate by
    w_key(tau) x 1bp (continuous)."""
    P = book.P.tocsr()
    tot = 0.0
    for e in range(P.indptr[unit], P.indptr[unit + 1]):
        l, r = P.indices[e], P.data[e]
        c = int(book.l_ccy[l])
        fx = path.fx[a, c]

        def df(k):
            tau = k / 12.0
            z = path.zero(a, c, np.array([tau]))[0]
            if shock is not None and shock[0] == c:
                z += keyrate_weight(np.array([tau]), KEY_TENORS, shock[1])[0] * 1e-4
            return math.exp(-z * tau) if k > 0 else 1.0
        if book.l_float[l]:
            v = 1.0 if book.l_fend[l] > a else 0.0
            # an FRN on a reset date is worth par on any curve
        else:
            v = 0.0
            for f in np.nonzero(book.f_leg == l)[0]:
                m = int(book.f_m[f])
                if m >= a:
                    k = m + 1 - a
                    v += book.f_amt[f] * df(k) * math.exp(-book.l_spread[l] * k / 12.0)
        tot += r * v * fx
    return tot


def test_kernel_against_naive_loop():
    path = market.Path(2, seed=3)
    uni = ue.Universe(2, seed=4)
    b = ue.make_pool(uni, path, 24, 30, swap_tenors=(2, 10), n_asw=3, seed=1)
    e = ue.evaluate(b, path, 24, gen.edges_for(12))
    for u in range(b.nu):
        assert abs(e.v[u] - naive_value(b, path, 24, u)) < 1e-12
        c = int(b.u_ccy[u])
        for j in (0, 2, 4):
            ref = naive_value(b, path, 24, u, (c, j)) - naive_value(b, path, 24, u)
            assert abs(e.kr[u, c * 5 + j] - ref) < 1e-13, (u, j)
    # par instruments: bonds at par on their spread curve, swaps and forwards at zero
    par_bond = (b.u_kind == 0) & np.isclose(e.v / path.fx[24, b.u_ccy], 1.0, atol=1e-12)
    assert par_bond.sum() >= 5
    assert np.all(np.abs(e.v[b.u_kind == 1]) < 1e-12)
    assert np.all(np.abs(e.v[b.u_kind == 3]) < 1e-12)


def test_receipts_no_lookahead_and_frn():
    path = market.Path(1, seed=3)
    uni = ue.Universe(1, seed=4)
    b = ue.make_pool(uni, path, 12, 5, swap_tenors=(2,), seed=1, netting_sets=1, fx_forwards=False)
    sw = np.nonzero(b.u_kind == 1)[0][0]
    q = np.zeros(b.nu); q[sw] = 1.0
    # the floating coupon paid in month 23 was fixed at 12 on the curve observed at 12
    r = ue.receipts(b, path, 23, q)
    df = path.df(12)
    fixed = b.f_amt[b.f_leg == b.P[sw].indices[0]][0]            # annual fixed coupon
    P = b.P.tocsr()
    ratio_fixed = P.data[P.indptr[sw]]
    expected = ratio_fixed * fixed - ratio_fixed * (1.0 / df[0, 12] - 1.0)
    assert abs(r[0] - expected) < 1e-14


# ---------------------------------------------------------------------------- builder

def test_builder_names_and_duplicates():
    lp = optlib.LPBuilder(4)
    x = lp.add_vars('x', 3, 0, 10, [1, 2, 3], labels=['a', 'b', 'c'])
    r = lp.add_rows('cap', 2, -np.inf, [5, 6], labels=lambda i: f'k{i}')
    lp.coo([r.start, r.start], [x.start, x.start], [1.0, 2.0])      # duplicates summed
    lp.dense(r, x, np.array([[0, 1, 1], [1, 0, 0]]))
    A = lp.matrix()
    assert A[0, 0] == 3.0 and A.nnz == 4
    assert lp.row_name(1) == 'cap[k1]' and lp.col_name(2) == 'x[c]'
    v = check(lp, lp.arrays(), A, np.array([2.0, 0.0, 0.0]))
    assert v and v[0][0] == 'cap[k0]'


# ---------------------------------------------------------------------------- the decision

def test_lp_decision_contract(inst):
    i, st, ca, lt, mk = inst
    p = optlib.solve(MD, st, ca, lt, mk)
    assert p.status == 'optimal'
    lp, arr, A, lay = p.diagnostics['_lp']
    assert check(lp, arr, A, plan_to_x(p, lp, lay, st), tol=1e-7) == []
    assert np.all(p.buy_units > 0) and np.all(p.sell_units >= 0)
    assert np.all(np.diff(p.buy_rows) > 0)
    q = st.q[p.sell_row]
    assert np.allclose(p.sell_dq, -np.sign(q) * p.sell_units)
    assert p.diagnostics['cash_residual'] < 1e-9
    # cash_delta rebuilt from the trade lines
    c = np.zeros(2)
    np.add.at(c, p.buy_ccy, -p.buy_units * p.buy_cash)
    np.add.at(c, p.sell_ccy, -p.sell_dq * p.sell_cash)
    np.add.at(c, p.fx_from, -p.fx_amount)
    np.add.at(c, p.fx_to, p.fx_amount * p.fx_rate * (1 - p.fx_cost_rate))
    assert np.allclose(c - p.cost, p.cash_delta, atol=1e-10)
    # binding rows are named in business terms
    assert all('[' in b[0] for b in p.diagnostics['binding'])
    # a basic solution: purchases strictly inside their bounds <= number of rows
    assert len(p.buy_rows) <= p.diagnostics['rows']


def test_infeasible_is_explained(inst):
    i, st, ca, lt, mk = inst
    md = replace(MD, min_cash_share=0.5, turnover_max=0.0, allow_sales=False)
    p = optlib.solve(md, st, ca, lt, mk)
    assert p.status == 'relaxed'
    names = [v[0] for v in p.diagnostics['relaxation']]
    assert any(n.startswith('mincash') or n.startswith('turnover') for n in names)


def test_deterministic_and_order_free(inst):
    i, st, ca, lt, mk = inst
    md = replace(MD, tiebreak='lex')
    p1 = optlib.solve(md, st, ca, lt, mk)
    p2 = optlib.solve(md, st, ca, lt, mk)
    assert np.array_equal(p1.buy_rows, p2.buy_rows) and np.array_equal(p1.buy_units, p2.buy_units)
    perm = np.random.default_rng(0).permutation(ca.book.nu)
    b = ue.take(ca.book, perm)
    c2 = Candidates(book=b, ev=ue.evaluate(b, i.path, i.a, i.edges), tiehash=terms_hash(b))
    p3 = optlib.solve(md, st, c2, lt, mk)
    t1 = sorted(ca.tiehash[p1.buy_rows]); t3 = sorted(c2.tiehash[p3.buy_rows])
    assert t1 == t3


def test_pricing_equals_full_lp(inst):
    i, st, ca, lt, mk = inst
    p = optlib.solve(MD, st, ca, lt, mk)
    q = optlib.solve(MD, st, ca, lt, mk, pricing=50)
    assert abs(p.objective - q.objective) < 1e-9 * max(1, abs(p.objective))
    assert q.diagnostics['pricing']['active'] < ca.book.nu


def test_components_equal_whole(inst):
    i, st, ca, lt, mk = inst
    lp, lay = build(MD, st, ca, lt, mk)
    A, arr = lp.matrix(), lp.arrays()
    A2 = sp.block_diag([A, A], format='csc')
    a2 = {k: np.concatenate([arr[k], arr[k]]) for k in arr}
    w = highs_solve(a2, A2)
    c = solve_components(a2, A2)
    assert len(solve_components.last_sizes) == 2
    assert abs(w.obj - c.obj) < 1e-9 * max(1, abs(w.obj))


@pytest.mark.parametrize('method', ['round', 'milp'])
def test_subset_selection(inst, method):
    i, st, ca, lt, mk = inst
    md = replace(MD, max_new_names=5, lots=True, min_ticket=True)
    p = optlib.solve(md, st, ca, lt, mk, method=method, time_limit=20)
    lp_ = optlib.solve(MD, st, ca, lt, mk)
    assert len(p.buy_rows) <= 5
    lot = ca.book.u_lot[p.buy_rows]
    assert np.allclose(p.buy_units / lot, np.round(p.buy_units / lot), atol=1e-6)
    assert np.all(p.buy_units >= ca.book.u_min[p.buy_rows] - 1e-9)
    assert p.objective >= lp_.objective - 1e-9


def test_rule_plan_is_consistent(inst):
    i, st, ca, lt, mk = inst
    p = rules.decide(MD, st, ca, lt, mk)
    c = np.zeros(2)
    np.add.at(c, p.buy_ccy, -p.buy_units * p.buy_cash)
    np.add.at(c, p.sell_ccy, -p.sell_dq * p.sell_cash)
    np.add.at(c, p.fx_from, -p.fx_amount)
    np.add.at(c, p.fx_to, p.fx_amount * p.fx_rate * (1 - p.fx_cost_rate))
    assert np.allclose(c - p.cost, p.cash_delta, atol=1e-10)


# ---------------------------------------------------------------------------- portfolio

@pytest.mark.parametrize('method', ['lp', 'rule'])
def test_portfolio_identities_replay_retention(method):
    import model
    import replay
    before = model.alive()
    m, s, i = model.build(N=400, M=300, n_dec=3, method=method)
    T = 12 * 3 + 1
    rows, wall = model.run(s, T=T, checks=True)
    scale = max(abs(x) for r in rows for x in r['cash']) + 1.0
    assert max(r['id_cash'] for r in rows) < 1e-12 * max(scale, 1e4)
    assert max(r['id_units'] for r in rows) == 0.0
    assert min(r['short'] for r in rows) >= 0.0
    assert max(abs(r['id_value']) for r in rows) < 1e-9
    rep = replay.compare(s, T)
    assert rep['cash_rel'] < 1e-12 and rep['units'] == 0.0 and rep['plan_cash_delta'] < 1e-10
    ret = model.retained(s, before)
    assert ret['stray_books'] == 0 and ret['pool_cached'] == 0 and ret['state_cached'] == 0
    assert ret['evals_alive'] == 0 and ret['candidate_sets_alive'] == 0
    m.close()
