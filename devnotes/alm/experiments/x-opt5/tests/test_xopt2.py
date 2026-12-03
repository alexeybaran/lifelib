"""X-OPT2: the mandate written in the layer equals x-opt's hand-assembled LP; pricing from the
terms equals the full LP; a warm start reproduces the cold plan; round-and-repair equals
x-opt's; the selling rule is deterministic, order-free, never sells unsellable units and is
checked against the same named rows; a short portfolio run keeps the identities and the
independent replay."""
import os
import sys
from dataclasses import replace

import numpy as np
import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [ROOT, os.path.join(ROOT, 'portfolio')]
sys.path.append(os.path.join(os.path.dirname(ROOT), 'x-opt'))   # x-opt's optlib (reference)

from almopt import decision as dc, xmandate as xm, rules       # noqa: E402
from almopt.state import LiabTarget                              # noqa: E402
from xo import gen                                               # noqa: E402


@pytest.fixture(scope='module')
def xinst():
    i = gen.Instance(N=800, M=600)
    return i, i.state(), i.cands(), i.target(), i.mkt()


@pytest.fixture(scope='module')
def inst():
    i = dc.Instance(1500, 3000)
    prep = i.prepare()
    return i, prep, dc.evaluate_pool(prep, i.path, 0, i.edges), i.state(), i.target(), i.mkt()


@pytest.mark.parametrize('gran', ['unit', 'group'])
def test_layer_equals_xopt_assembler(xinst, gran):
    import optlib
    i, st, ca, lt, mk = xinst
    old = optlib.default_mandate(carry_weight=0.2,
                                 sell_granularity={'group': 'bucket', 'unit': 'unit'}[gran])
    p0 = optlib.solve(old, st, ca, lt, mk)
    p1 = xm.decide(xm.default_mandate(sell_granularity=gran, tiebreak_sells=False), st, ca, lt, mk)
    off = -0.2 * float(st.q @ st.ev.carry)                # x-opt leaves out the held carry
    assert p1.status == p0.status == 'optimal'
    assert abs((p1.objective - off) - p0.objective) < 1e-9
    assert p1.diagnostics['rows'] == p0.diagnostics['rows']
    assert p1.diagnostics['nnz'] == p0.diagnostics['nnz']
    assert np.array_equal(p0.buy_rows, p1.buy_rows)
    assert np.allclose(p0.buy_units, p1.buy_units, atol=1e-9)


def test_round_and_repair_equals_xopt(xinst):
    import optlib
    i, st, ca, lt, mk = xinst
    o = optlib.default_mandate(carry_weight=0.2, max_new_names=5, lots=True, min_ticket=True)
    p0 = optlib.solve(o, st, ca, lt, mk, method='round')
    p1 = xm.decide(xm.default_mandate(sell_granularity='unit', max_new_names=5, lots=True,
                                      min_ticket=True), st, ca, lt, mk, method='round')
    assert np.array_equal(p0.buy_rows, p1.buy_rows) and len(p1.buy_rows) <= 5
    assert np.allclose(p1.buy_units / 0.5, np.round(p1.buy_units / 0.5))      # lots of 0.5


@pytest.mark.parametrize('gran', ['group', 'unit'])
def test_pricing_equals_full_lp(inst, gran):
    i, prep, ca, st, lt, mk = inst
    md = xm.default_mandate(sell_granularity=gran)
    full = xm.decide(md, st, ca, lt, mk)
    pr = xm.decide(md, st, ca, lt, mk, pricing=100)
    assert abs(full.objective - pr.objective) < 1e-9 * max(1, abs(full.objective))
    assert np.array_equal(full.buy_rows, pr.buy_rows)
    if gran == 'group':
        assert pr.diagnostics['pricing']['active'] < pr.diagnostics['cols']


def test_warm_start_reproduces_cold(inst):
    i, prep, ca, st, lt, mk = inst
    md = xm.default_mandate()
    p1 = xm.decide(md, st, ca, lt, mk, pricing=100)
    lt2 = LiabTarget(value_ccy=lt.value_ccy, kr=lt.kr * 1.01, lad=lt.lad)
    cold = xm.decide(md, st, ca, lt2, mk, pricing=100)
    warm = xm.decide(md, st, ca, lt2, mk, pricing=100, warm=p1.diagnostics['pricing']['warm'])
    assert abs(cold.objective - warm.objective) < 1e-9
    assert np.array_equal(cold.buy_rows, warm.buy_rows)
    assert np.allclose(cold.buy_units, warm.buy_units, atol=1e-8)


def test_named_rows_and_duals(inst):
    i, prep, ca, st, lt, mk = inst
    p = xm.decide(xm.default_mandate(), st, ca, lt, mk, keep=True)
    m, V, D, sol = p.diagnostics['_model']
    names = {b[0].split('[')[0] for b in sol.binding(50)}
    assert names <= set(m.cons)
    kr = sol.row('kr')
    assert kr['labels'][0] == 'USD,2y' and len(kr['labels']) == 10
    assert all(lab.split(',')[1] in ('2y', '5y', '10y', '20y', '30y') for lab in kr['labels'])


@pytest.mark.parametrize('mode', ['priority', 'pro_rata'])
def test_rule_sells_and_is_checked(inst, mode):
    i, prep, ca, st, lt, mk = inst
    md = xm.default_mandate()
    Du = xm.decision_data(replace(md.params, sell_granularity='unit'), st, ca, lt, mk)
    p = rules.decide(md, st, ca, lt, mk, sale_mode=mode, D=Du)
    q = rules.decide(md, st, ca, lt, mk, sale_mode=mode, D=Du)
    assert xm.plan_digest(p) == xm.plan_digest(q)                    # deterministic
    assert len(p.sell_row) > 0                                       # it sells
    chk = rules.check(md, p, Du)
    lpc = rules.check(md, xm.decide(md.with_params(sell_granularity='unit'), st, ca, lt, mk), Du)
    assert lpc.violations == [] and lpc.kr_gap <= chk.kr_gap + 1e-6
    assert lpc.objective <= chk.objective + 1e-9                    # the LP is optimal
    groups = chk.by_group()
    assert set(groups) <= {'kr'}, groups           # cash, ladder, limits hold; only bands may not
    nr = rules.decide(md, st, ca, lt, mk, sale_mode=mode, rebalance=False, D=Du)
    assert rules.check(md, nr, Du).kr_gap >= chk.kr_gap - 1e-6   # rebalancing closes the gap


def test_rule_respects_unsellable(inst):
    i, prep, ca, st, lt, mk = inst
    md = xm.default_mandate()
    st2 = replace(st, free=np.where(np.arange(len(st.q)) % 3 == 0, 0.0, st.free))
    Du = xm.decision_data(replace(md.params, sell_granularity='unit'), st2, ca, lt, mk)
    p = rules.decide(md, st2, ca, lt, mk, D=Du)
    sold = p.diagnostics['sold']
    assert np.all(sold[np.arange(len(st.q)) % 3 == 0] == 0.0)
    assert np.all(sold <= st2.free + 1e-12)


def test_short_portfolio_run_identities_and_replay():
    pytest.importorskip('modelx')          # the portfolio is a modelx model
    import model
    import replay
    for method in ('lp', 'rule'):
        base = model.alive()                 # other tests' fixtures are not this run's
        m, s, _ = model.build(N=600, M=600, n_dec=10, method=method)
        rows, _ = model.run(s, T=120)
        assert max(r['id_cash'] for r in rows) < 1e-10
        assert max(r['id_units'] for r in rows) == 0.0
        assert min(r['short'] for r in rows) >= 0.0
        assert max(abs(r['id_value']) for r in rows) < 1e-9
        rep = replay.compare(s, 120)
        assert rep['cash_rel'] < 1e-12 and rep['units'] == 0.0
        ret = model.retained(s, base)
        assert ret['stray_books'] == 0 and ret['candidate_sets_alive'] == 0
        m.close()
