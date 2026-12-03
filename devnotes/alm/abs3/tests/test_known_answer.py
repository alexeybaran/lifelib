"""Books with a known answer (gate).

1. A pool with no prepayment and no default of identical fixed level-pay loans behind one
   tranche with no fees, reserve, overcollateralisation or call: the tranche receives the level
   payment every month (closed form), its balance is the annuity's, and its value at every node
   is those flows discounted -- computed here in QuantLib (a ``ZeroCurve`` with its nodes at
   the flow dates, zero rates read from the core's context, the calibrated z-spread added with
   ``ZeroSpreadedTermStructure``), independently of the leg kernel and of the ABS code.
2. ABS-2's deal (four tranches, sequential then pro rata, OC, reserve, triggers, call) on the
   core's market: the waterfall's tranche cash and balances on the path, and the expected flows
   of a node's base view, reproduce ABS-2's independent plain-Python oracle
   (``experiments/abs2/tests/oracle.py``: loans and waterfall, lists and math only) fed the
   same observed / view rows.

Mutations (``bench/mutations.py``): the z-spread dropped from ``abslib.tranches.book`` and
every flow paid one month late (1 fails); the waterfall's pro-rata branch removed (2 fails);
the rate columns of K zeroed, or computed on the flows held (``test_risk_is_the_oracle_
revaluation`` fails).
"""
import sys

import numpy as np
import pytest

import abs3_path as AP_
from absmodel import build as B
from abslib import params as AP, pool as apool
from almcore.portfoliolib import RunSpec, StrategySpec

T = 24
RATE = 0.06
LEVEL_TERMS = dict(tr_names=('A',), tr_share=(1.0,), tr_float=(0,), tr_group=(0,),
                   tr_coupon=(RATE,), trustee_fee=0.0, reserve_pct=0.0, oc_target_pct=0.0,
                   oc_step_pct=0.0, oc_floor_pct=0.0, cumloss_limit=(1.0, 1.0, 1.0),
                   oc_trigger=0.0, call_pct=0.0)


@pytest.fixture(scope='module')
def level():
    specs = {0: RunSpec(horizon=T, strategy=StrategySpec('none'), label='hold')}
    tranche = dict(AP.TRANCHE, rating=('A',))
    absp = B.abs_params(T, specs, tranche=tranche, spread_mode='held',
                        behaviour=dict(prepay=dict(turnover=0.0, refi_max=0.0),
                                       default=dict(cdr_base=0.0)))
    tape = apool.level_pool(5, RATE)
    deals = B.make_deals(T, opening=((-1, 5, 0, (1.02,)),), tapes={-1: tape})
    m = B.build_model(horizon=T, specs=specs, liabilities='annuity', deals=deals,
                      abs_params_=absp, terms=LEVEL_TERMS)
    return m, m.Path[0].Supplier.flowbook(-1)


def test_level_pool_flows_and_balance(level):
    m, fb = level
    r = RATE / 12.0
    pay = r / (1.0 - (1.0 + r) ** -360)                  # per unit of face
    assert np.abs(fb.R[0] - pay).max() < 1e-13
    D = m.Path[0].Supplier.Deal[-1]
    P0 = 5 * 100_000.0
    for w in (1, 12, 120, 359, 360):
        ann = (1 + r) ** w - pay * ((1 + r) ** w - 1) / r     # balance per unit after w
        assert abs(D.Wf.bal(w, 0) / P0 - ann) < 1e-12, w
    assert abs(D.Wf.bal(360, 0)) < 1e-6
    for v in (0, 7, T - 1):
        e = fb.E[0, v, v:]
        assert np.abs(e - pay).max() < 1e-13


def test_level_pool_value_is_the_quantlib_npv(level):
    """V at every node = QuantLib NPV of the remaining level payments, at the z-spread
    calibrated to the opening price 1.02 (held)."""
    ql = pytest.importorskip('QuantLib')
    m, fb = level
    zs = fb.contracts[0]['zs']
    assert abs(fb.V[0, 0] - 1.02) < 1e-12
    r = RATE / 12.0
    pay = r / (1.0 - (1.0 + r) ** -360)
    info = m.Scenarios.set_info()
    k = info.role_index['USD.OIS']
    worst = 0.0
    for v in range(0, T + 1, 4):
        ctx = m.Path[0].Market[v, -1].context()
        d0 = ctx.date
        dates = [info.node_date(w) for w in range(v + 1, 361)]
        qd = lambda s: ql.Date(int(s))  # noqa: E731  (Excel serials are QuantLib's)
        today = qd(d0)
        ql.Settings.instance().evaluationDate = today
        zr = [ctx.zero_rate(k, (d - d0) / 365.0) for d in dates]
        curve = ql.ZeroCurve([today] + [qd(d) for d in dates], [zr[0]] + zr, ql.Actual365Fixed(),
                             ql.NullCalendar(), ql.Linear(), ql.Continuous, ql.NoFrequency)
        h = ql.YieldTermStructureHandle(curve)
        spread = ql.ZeroSpreadedTermStructure(h, ql.QuoteHandle(ql.SimpleQuote(zs)),
                                              ql.Continuous, ql.NoFrequency, ql.Actual365Fixed())
        leg = [ql.SimpleCashFlow(pay, qd(d)) for d in dates]
        npv = ql.CashFlows.npv(leg, ql.YieldTermStructureHandle(spread), False, today, today)
        worst = max(worst, abs(npv - fb.V[0, v]))
    assert worst < 1e-12, worst


# ------------------------------------------------------------------ ABS-2's oracle

@pytest.fixture(scope='module')
def oracle():
    for p in (str(AP_.ABS2), str(AP_.ABS2 / 'tests')):
        if p not in sys.path:
            sys.path.append(p)
    import oracle as O
    return O


def _loans(tape):
    keys = list(tape)
    return [{k: (tape[k][i].item() if hasattr(tape[k][i], 'item') else tape[k][i]) for k in keys}
            for i in range(len(tape['bal0']))]


def test_waterfall_on_the_path_reproduces_abs2_oracle(m, oracle):
    O = oracle
    D = m.Path[0].Supplier.Deal[-1]
    tape = D.tape()
    loans = _loans(tape)
    obs = D.obs_rows()
    mr, idx = list(obs[0]), list(obs[1])
    st0 = [(L['bal0'], L['cpn0'], 0.0, [0.0] * AP.LAG) for L in loans]
    rows, states = O.pool_rows(loans, 0, st0, mr, idx, O.Standard())
    P0 = sum(L['bal0'] for L in loans)
    cash, wst = O.waterfall(rows, 0, O.closing_state(P0), P0, idx)
    worst_c = worst_b = 0.0
    for w in range(1, 361):
        for j in range(4):
            worst_c = max(worst_c, abs(D.Wf.cash(w, j) - cash[j][w]) / P0)
            worst_b = max(worst_b, abs(D.Wf.bal(w, j) - wst[w]['bal'][j]) / P0)
        if D.Wf.called(w):
            break
    assert worst_c < 1e-12 and worst_b < 1e-12, (worst_c, worst_b)
    branches = dict(called=any(D.Wf.called(w) for w in range(1, 361)),
                    prorata=any(D.Wf.prorata(w) for w in range(37, 200) if not D.Wf.called(w - 1)))
    assert branches['prorata'], branches


@pytest.mark.parametrize('a', [12, 29])
def test_node_view_reproduces_abs2_oracle(m, oracle, a):
    """The base view of node a: the oracle restarts the loans and the deal from their states
    on the path at a and projects them on the view's rows."""
    O = oracle
    D = m.Path[0].Supplier.Deal[-1]
    tape = D.tape()
    loans = _loans(tape)
    obs = D.obs_rows()
    st0 = [(L['bal0'], L['cpn0'], 0.0, [0.0] * AP.LAG) for L in loans]
    _, states = O.pool_rows(loans, 0, st0, list(obs[0]), list(obs[1]), O.Standard())
    P0 = sum(L['bal0'] for L in loans)
    path_rows, _ = O.pool_rows(loans, 0, st0, list(obs[0]), list(obs[1]), O.Standard())
    _, wst = O.waterfall(path_rows, 0, O.closing_state(P0), P0, list(obs[1]))
    N = D.Node[a]
    vw = N.views()[0]
    sa = [O.state_of(s, a) for s in states]
    rows, _ = O.pool_rows(loans, a, sa, list(vw[0]), list(vw[1]), O.Standard(), want_states=False)
    cash, _ = O.waterfall(rows, a, wst[a], P0, list(vw[1]))
    ci, cp = N.cash(0)
    worst = 0.0
    for j in range(4):
        f = AP.DEAL['tr_share'][j] * P0
        for w in range(a + 1, 361):
            worst = max(worst, abs((ci[j, w] + cp[j, w]) * f - cash[j][w]) / P0)
    assert worst < 1e-12, worst


@pytest.mark.parametrize('label', ['par.USD', 'kr10y.USD', 'kr2y.USD'])
def test_risk_is_the_oracle_revaluation(m, oracle, label):
    """K of a rate column = the oracle's flows re-projected on the shocked view (loans from
    their states at a, the waterfall from its state at a), discounted in plain Python on the
    shocked context (tranche role, calibrated z-spread), less the same on the base view."""
    O = oracle
    a = 12
    D = m.Path[0].Supplier.Deal[-1]
    N = D.Node[a]
    tape = D.tape()
    loans = _loans(tape)
    obs = D.obs_rows()
    st0 = [(L['bal0'], L['cpn0'], 0.0, [0.0] * AP.LAG) for L in loans]
    path_rows, states = O.pool_rows(loans, 0, st0, list(obs[0]), list(obs[1]), O.Standard())
    P0 = sum(L['bal0'] for L in loans)
    _, wst = O.waterfall(path_rows, 0, O.closing_state(P0), P0, list(obs[1]))
    sa = [O.state_of(s, a) for s in states]
    info = m.Scenarios.set_info()
    zs = D.zs()
    roles = [info.role_index[AP.TRANCHE['role'][r]] for r in AP.TRANCHE['rating']]
    labels = list(m.Path[0].Supplier.k_labels())
    x = 1 + labels.index(label)                     # views: base, then the rate shocks in order

    def value(xv):
        vw = N.views()[xv]
        rows, _ = O.pool_rows(loans, a, sa, list(vw[0]), list(vw[1]), O.Standard(), want_states=False)
        cash, _ = O.waterfall(rows, a, wst[a], P0, list(vw[1]))
        ctx = N.ctx(xv)
        out = []
        for j in range(4):
            f = AP.DEAL['tr_share'][j] * P0
            tot = 0.0
            for w in range(a + 1, 361):
                if cash[j][w]:
                    days = info.node_date(N.v() - a + w) - ctx.date
                    tot += cash[j][w] / f * ctx.df_day(roles[j], days) * np.exp(-zs[j] * days / 365.0)
            out.append(tot)
        return np.array(out)

    k_oracle = value(x) - value(0)
    k = N.risk()[:, labels.index(label)]
    assert np.abs(k - k_oracle).max() < 1e-10, (k, k_oracle)
    assert np.abs(k_oracle).max() > 1e-6
