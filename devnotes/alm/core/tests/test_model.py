"""Model tests (CORE-1): every decision of the milestone has at least one test that fails if
it is not implemented.  One exported model (``model_fixture``) with all run variants, T = 36."""
import math
from pathlib import Path

import numpy as np
import pytest

import model_fixture as F
from almcore import assetlib
from almcore.portfoliolib import decision as dec  # noqa: E402

T = F.T


@pytest.fixture(scope='module')
def m():
    return F.get()


def rows(m, r, s=0):
    R = m.Path[s].Run[r]
    return [R.month_row(t) for t in range(R.v0(), R.last() + 1)]


def _bal(rs):
    return max(abs(x['value']) for x in rs if not math.isnan(x['value']))


# ------------------------------------------------------------------ 1. conventions

def test_market_key_and_shared_shocks(m):
    """Market[s, v, shock] (ARCHITECTURE 2.1 names); one shock list for assets and
    liabilities: key rates per currency, continuous by default."""
    import inspect
    from model import build
    assert tuple(inspect.signature(build._key_none).parameters) == ('s', 'v', 'shock')
    assert m.Path[0].Market[3, -1].context().as_of == 3
    sl = m.Scenarios.shock_list
    kr = [x for x in sl if x.kind == 'keyrate']
    assert {x.ccy for x in kr} == {'USD', 'EUR'} and len(kr) == 10
    assert all(x.compounding == 'continuous' for x in kr)
    assert m.Path.Liabilities.kr_cols == tuple(range(5)) and all(sl[j].ccy == 'USD' for j in range(5))
    L = m.Path[0].Liabilities
    assert L.sensitivity(11, 1) == L.value(11, 1) - L.value(11, -1)
    c0 = m.Path[0].Market[12, -1].context()
    c1 = m.Path[0].Market[12, 10].context()                       # parallel USD bump
    assert np.array_equal(np.asarray(c0.fxq), np.asarray(c1.fxq))   # FX quote held fixed


# ------------------------------------------------------------------ 2. names on books

def test_cohorts_checked_on_creation(m):
    """New cohorts are attached (names resolved) when created: they carry the set's labels."""
    R = m.Path[0].Run[0]
    for d in R.qty(T - 1):
        b = R.cohort(d)
        assert b.key == m.Scenarios.set_info().key and b.pk_netting is not None


# ------------------------------------------------------------------ 3. a projection from anywhere

def test_forward_view_from_node(m):
    """Run 14 opens at node 12 of path FWD (the forward view of path 0 from node 12) from
    the outer run's state after month 11; history before the node is path 0's."""
    R0 = m.Path[0].Run[0]
    R = m.Path[F.FWD].Run[14]
    assert R.v0() == 12
    op = R.opening()
    assert np.array_equal(R.cash(11), R0.cash(11))
    assert set(op['q']) == set(R0.qty(11))
    for d in op['q']:
        assert np.array_equal(op['q'][d], R0.qty(11)[d])
    p0, pf_ = m.Path[0].scen_path(), m.Path[F.FWD].scen_path()
    assert np.array_equal(p0.zero[:13], pf_.zero[:13])
    # on a stochastic path the forward view keeps the history and replaces the future by the
    # forward-implied one (path 0 is itself forward-implied, so it cannot show the difference)
    from model import views
    p1, f1 = m.Path[1].scen_path(), m.Path[views.forward_id(1, 12)].scen_path()
    assert np.array_equal(p1.zero[:13], f1.zero[:13])
    assert not np.allclose(p1.zero[20], f1.zero[20], rtol=0, atol=1e-6)
    rs = rows(m, 14, F.FWD)
    assert len(rs) == T - 12 and all(abs(x['shortfall']) < 1e-6 * _bal(rs) for x in rs)


def test_explicit_position_and_supplier_rows(m):
    """Run 15 opens from an explicit Position: units by book (the opening book and rows of the
    Cell-modelled supplier), cash by currency name; encumbered units are never sold."""
    R = m.Path[0].Run[15]
    op = R.opening()
    assert op['cash'].tolist() == [1.0e5, 2.0e4]
    assert R.cohort(-2).book.kind == 'flows'
    # the supplier's receipts arrive in the portfolio's cash
    r = R.receipts_detail(0)[0]
    parts = [R.pf.receipts_ccy(R.cohort(d), R.cohort_R(d), R.qty(-1)[d], 0, 2)[0]
             for d in R.qty(-1)]
    sup = R.pf.receipts_ccy(R.cohort(-2), R.cohort_R(-2), R.qty(-1)[-2], 0, 2)[0]
    assert sup[0] > 0 and np.allclose(r, np.sum(parts, axis=0), rtol=0, atol=1e-9)
    enc0 = R.enc(-1)[0]
    for t in range(T):
        pl = R.trades(t)['plan']
        for c, row, u in zip(pl.sell_cohort, pl.sell_row, pl.sell_units):
            if int(c) == 0:
                free = R.qty(t - 1)[0][row] - R.enc(t - 1).get(0, np.zeros(1))[row] \
                    if 0 in R.enc(t - 1) else R.qty(t - 1)[0][row]
                assert u <= free + 1e-9
    assert np.all(R.enc(T - 1).get(0, enc0) <= enc0 + 1e-12)


def test_scaled_amount_opening(m):
    """A funding trial's opening (run 22: Scaled amount b = 2e6, part of it in cash): the net
    opening value is b exactly and the run is computed as any other.  The derived trial Space
    itself is built in tests/test_live.py (an exported model cannot derive Spaces)."""
    R = m.Path[0].Run[22]
    assert R.value(-1) == pytest.approx(2.0e6, rel=1e-12)
    assert float(R.opening_cash()[R.REP]) >= 1.0e5               # stated cash + collateral cash
    assert R.shortfall(T - 1) >= 0.0 and np.isfinite(R.value(T - 1))


# ------------------------------------------------------------------ 4. aggregation

def test_reduce_across_paths():
    from almcore import aggregate
    ind = {0: {'x': {0: 1.0, 1: 2.0}}, 1: {'x': {0: 3.0, 1: -1.0}}}
    assert aggregate.reduce(ind, 'x', 'mean') == {0: 2.0, 1: 0.5}
    assert aggregate.reduce(ind, 'x', 'max') == {0: 3.0, 1: 2.0}
    assert aggregate.reduce(ind, 'x', 'min') == {0: 1.0, 1: -1.0}
    assert aggregate.reduce(ind, 'x', ('quantile', 0.5)) == {0: 2.0, 1: 0.5}
    assert aggregate.reduce(ind, 'x', 'max', blocks={'a': (0,), 'b': (1,)}) == \
        {'a': {0: 1.0, 1: 2.0}, 'b': {0: 3.0, 1: -1.0}}


# ------------------------------------------------------------------ 5. universe, decisions, merging

def test_decision_child_released_and_cohorts(m):
    """The decision is a child Space; its pool is evaluated once and only the bought rows
    survive as the new cohort (with its stable origin ids and the price paid)."""
    R = m.Path[0].Run[0]
    d = R.decision(23)
    assert d['n_offered'] > 200
    if d['book']:
        b = d['book']
        assert np.all(b.pk_origin[:, 0] == 24) and np.all(np.isfinite(b.pk_cost))
        assert b.npkg == len(d['units']) <= d['n_offered']


def test_merging_same_results(m):
    """Cohort merging at decisions (run 3) changes nothing but the blocking: cash, value and
    collateral equal the unmerged run (4) month by month; ids stay stable."""
    a, b = rows(m, 3), rows(m, 4)
    bal = _bal(b)
    # equal to the summation order of merged cohorts (2.3e-10 on ~1e6), not bit for bit
    for x, y in zip(a, b):
        assert np.allclose(x['cash'], y['cash'], rtol=0, atol=1e-14 * bal)
        assert abs(x['value'] - y['value']) <= 1e-14 * bal
        assert x['units_sold'] == pytest.approx(y['units_sold'], abs=1e-6)
    R3 = m.Path[0].Run[3]
    assert any(d >= R3.pf.MERGE_BASE for d in R3.qty(T - 1))
    assert max(x['cohorts'] for x in a) < max(x['cohorts'] for x in b)


# ------------------------------------------------------------------ 6. valuation modes

def test_selective_valuation_same_results(m):
    """Mode 'selective' (run 2) gives the same cash, units and collateral every month as
    'all' (run 0), and the same value wherever it values; other months are NaN."""
    a, b = rows(m, 0), rows(m, 2)
    bal = _bal(a)
    nan = 0
    for x, y in zip(a, b):
        assert x['cash'] == y['cash'] and x['coll'] == y['coll']
        if math.isnan(y['value']):
            nan += 1
        else:
            assert abs(x['value'] - y['value']) <= 1e-12 * bal
    assert nan > 0


# ------------------------------------------------------------------ 7. collateral and the buffer

def _stress_month(m, s):
    p = m.Path[s].scen_path()
    p0 = m.Path[0].scen_path()
    for i in range(len(p.months)):
        if not np.array_equal(p.zero[i], p0.zero[i]):
            return int(p.months[i]) - 1          # the jump is seen at the close of this month
    raise AssertionError


@pytest.mark.parametrize('s', [9001])
def test_margin_call_met_from_buffer(m, s):
    """On a stress path the net margin call is met from the buffer (sales in the stress month
    are smaller by the call), and forces sales without it.  Runs 5 (no buffer) and 6 (buffer
    from named stresses, net) hold their positions (strategy 'none')."""
    t = _stress_month(m, s)
    Rn, Rb = m.Path[s].Run[5], m.Path[s].Run[6]
    call = float(Rb.call_pre(t).sum())
    assert call < 0                       # a call (the down stress on the payer swap)
    # the buffer held since the last decision covers the call (the stress is a named one)
    assert Rb.held_buffer(t) >= -call * 0.999
    # with the buffer the call is paid from cash: liquidity after it stays >= 0, no sale for it
    assert Rb.liquidity_pre(t) >= -1e-6 * abs(call)
    assert Rb.trades(t)['plan'].diagnostics.get('raised', 0.0) <= 1e-6 * abs(call)
    # without it the same call forces sales in the stress month
    assert Rn.liquidity_pre(t) < 0 and Rn.trades(t)['plan'].diagnostics.get('raised', 0.0) > 0


@pytest.mark.parametrize('r', [5, 20, 21])
def test_margin_call_in_a_decision_month_is_funded(m, r):
    """Review finding 1: a margin call landing on a decision month is part of the decision's
    cash (``DecisionInputs.cash`` is after the call), and the funding rule runs after the
    decision plan when liquidity is still below the floor.  Hedged position, no margin buffer;
    strategies none (5), rule (20), mandate (21).  On 30e0f88 the call was ignored: no sale,
    a shortfall of ~1.1e6."""
    s = F.STRESS_DEC_ID
    t = _stress_month(m, s)
    R = m.Path[s].Run[r]
    assert R.is_decision(t)
    call = float(R.call_pre(t).sum())
    assert call < -1.0e5                               # a large call at the decision
    # the decision sees the cash after the call
    D = R.Decision[t]
    assert float(D.inputs().cash @ m.Path[s].fxv(t)) == pytest.approx(
        float(R.cash_pre(t) @ m.Path[s].fxv(t)) + call, rel=1e-9, abs=1e-6)
    # it is funded: no borrowing, liquidity at or above the cash floor, units sold
    assert R.shortfall(t) <= 1e-6 * abs(call)
    lq = float(R.cash(t) @ m.Path[s].fxv(t))
    assert lq >= R.cash_floor(t) - 1e-6 * abs(call)
    assert float(np.sum(R.trades(t)['plan'].sell_units)) > 0
    # the same jump one month later (not a decision) was always funded: same outcome
    assert m.Path[9001].Run[r].shortfall(_stress_month(m, 9001)) <= 1e-6 * abs(call)


@pytest.mark.parametrize('r', [0, 1])
def test_foreign_currency_csa_swept_after_margin(m, r):
    """Review finding 5: CPTY3's CSA is in EUR (not the reporting currency).  Its variation
    margin moves EUR cash; the sweep runs after the margin, so at every month end the foreign
    cash is zero (no false shortfall from a negative EUR balance next to positive USD cash)
    and the month's FX cost is the one sweep's.  On 30e0f88 (sweep before the margin) EUR
    balances were left at month end and swept again the next month."""
    R = m.Path[0].Run[r]
    eur = m.Path.Scenarios.set_info().currencies.index('EUR')
    ns = m.Universe.csas.index('CPTY3')
    assert R.csa_ccy()[ns] == eur
    moved = 0
    for t in range(R.v0(), R.last() + 1):
        v = R.vm(t)
        moved += abs(v[ns, eur]) > 0
        c = R.cash(t)
        assert c[eur] == 0.0
        assert R.shortfall(t) == pytest.approx(max(0.0, -c[R.REP]), abs=1e-9)
        # the FX cost of the month: the plan's conversions and one sweep of the foreign cash
        pre = R.cash_pre(t) + R.trades(t)['cash'] + v.sum(axis=0)
        x = pre[eur] * m.Path[0].fxv(t)[eur]
        assert R.sweep(t)[1] == pytest.approx(abs(x) * R.param('fx_cost'), rel=1e-12, abs=1e-12)
    assert moved > 0                                    # the EUR CSA did see margin


@pytest.mark.parametrize('r', [0, 1, 12, 23])
def test_one_cash_floor_every_month(m, r):
    """Review finding 6 (model side): one cash floor -- the operating cash ``max(min_cash,
    operating_cash x asset_base(t))`` (owner, 2026-12-02) -- is the decision's
    ``DecisionInputs.floor``, the
    level the funding rule restores after a decision and the level funding months keep: at
    the end of every month the reporting liquidity is at or above it, unless every free unit
    is sold (run 23: an operating cash of 100% of the assets, binding by design).  On
    30e0f88 funding months kept only ``min_cash`` (0) and decisions read another floor."""
    R = m.Path[0].Run[r]
    f = m.Path[0].fxv
    for t in range(R.v0(), R.last() + 1):
        fl = R.cash_floor(t)
        assert fl == max(R.param('min_cash'), R.param('operating_cash') * R.operating_base(t))
        lq = float(R.cash(t) @ f(t))
        if lq < fl * (1 - 1e-9) - 1e-6:          # only when nothing free is left to sell
            free = sum(float(np.sum((np.maximum(u, 0.0) - R.enc(t).get(d, 0.0))
                                    * (R.val(d, t).pvc > 0))) for d, u in R.qty(t).items())
            assert free <= 1e-9, (t, lq, fl, free)
        if R.is_decision(t):
            assert R.Decision[t].inputs().floor == fl


def test_buffer_used_as_cash_between_decisions(m):
    """Owner (2026-12-02), buffer option B (default ``buffer_use='cash'``): the stress buffer
    sized at a decision is ordinary cash until the next decision rebuilds it -- one liquidity
    measure, one floor.  Hedged position, rule, stress buffer: run 27 (B) against run 28 (the
    buffer reserved for margin calls, setting ``'margin'``)."""
    f0 = m.Path[0].fxv
    B, Rv = m.Path[0].Run[27], m.Path[0].Run[28]
    sold = lambda R, t: float(np.sum(R.plan(t).sell_units)) > 0
    # (a) a liability outflow the buffer covers causes no sale under B; the reserved setting
    # sells to keep the buffer intact
    months = [t for t in range(B.v0(), B.last() + 1) if not B.is_decision(t)
              and sold(Rv, t) and not sold(B, t)]
    assert months, 'no month where the reserved buffer forced a sale'
    for t in months:
        assert B.liquidity_pre(t) >= B.cash_floor(t)
        # second review N4: a real check -- the month paid liabilities beyond its receipts
        # (the buffer covered a net outflow)
        assert float(m.Path[0].liab_payment(t) @ f0(t)) > float(B.receipts(t) @ f0(t))
    # (b) on the stress path the jump's margin call is met from the buffer cash (no sale);
    # a later call in the same period, the buffer spent, forces a sale
    S = m.Path[9001].Run[27]
    tj = _stress_month(m, 9001)
    assert float(S.call_pre(tj).sum()) < 0 and not sold(S, tj)
    later = [u for u in range(tj + 1, S.last() + 1) if not S.is_decision(u)
             and float(S.call_pre(u).sum()) < 0 and sold(S, u)]
    assert later and all(S.liquidity_pre(u) < S.cash_floor(u) for u in later)
    # (c) the next decision rebuilds it, as far as the free units allow: a jump between the
    # decisions of 11 and 23 spends the buffer; the decision of 23 sells to restore floor +
    # buffer, and reports the gap when every free unit is sold (this toy book cannot cover
    # the stressed swap's buffer)
    M = m.Path[F.STRESS_MID_ID].Run[27]
    fm = m.Path[F.STRESS_MID_ID].fxv
    t = 23
    need = M.cash_floor(t) + M.buffer_after(t)
    pl = M.plan(t)
    assert M.liquidity_pre(t) < need and float(np.sum(pl.sell_units)) > 0
    after = float(M.cash(t) @ fm(t))
    assert after > M.liquidity_pre(t)
    free = sum(float(np.sum(np.maximum(u, 0.0) * (M.val(d, t).pvc > 0)))
               for d, u in M.qty(t).items())
    assert after >= need * (1 - 1e-6) or (pl.diagnostics['floor_gap'] > 0 and free <= 1e-9)
    # the gap reported, in the model's measure (foreign cash at the sweep rate): the
    # strategy's own diagnostic and the model's ``floor_gap`` of the month agree
    assert M.floor_gap(t) > 0
    assert pl.diagnostics['floor_gap'] == pytest.approx(M.floor_gap(t), rel=1e-4)


@pytest.mark.parametrize('r', [29, 30])
def test_monthly_reinvestment_in_the_saa(m, r):
    """Owner (2026-12-02): monthly reinvestment with a target cash allocation, in the SAA of
    the latest decision (runs 29: rule annually, 30: LP annually; ``between='reinvest'``).
    Every month without a decision: liquidity above the target is invested, so cash returns to
    the target but for what the limits leave unplaced (reported); purchases split in the SAA
    proportions over the buckets the month's pool offers (computed here from the SAA, not
    from the plan's own split); nothing before the first decision."""
    R = m.Path[0].Run[r]
    f = m.Path[0].fxv
    first = next(t for t in range(R.v0(), R.last() + 1) if R.is_decision(t))
    n = 0
    for t in range(R.v0(), R.last() + 1):
        if R.is_decision(t):
            continue
        pl = R.plan(t)
        if t < first:
            assert pl.method != 'reinvest'
            continue
        tgt = R.cash_target(t)
        tol = max(R.param('reinvest_min_ticket'), R.param('reinvest_tol') * tgt)
        if pl.method == 'reinvest' and len(pl.buy_rows):
            n += 1
            own_vm = float((R.vm(t) - R.vm_pre(t)).sum(axis=0) @ f(t))
            left = pl.diagnostics['unplaced']
            assert float(R.cash(t) @ f(t)) == pytest.approx(tgt + own_vm + left, rel=1e-4)
            # the bucket split from the SAA itself, over the buckets the pool offers
            pool = R.reinvest_pool(t)
            from almcore.portfoliolib import saa as SAA
            keys = set(SAA.bucket_keys(pool, R.ctx(t).date, tuple(R.param('saa_edges')),
                                       tuple(R.param('saa_attrs'))))
            saa = R.saa(R.last_decision(t))
            offered = {k: w for k, w in saa.items() if k in keys and w > 0}
            want = {('|'.join(map(str, k))): w / sum(offered.values()) for k, w in offered.items()}
            # what was actually bought per bucket (units x price), not the plan's own split
            kp = SAA.bucket_keys(pool, R.ctx(t).date, tuple(R.param('saa_edges')),
                                 tuple(R.param('saa_attrs')))
            px = pl.buy_price
            got = {}
            fc = R.param('fx_cost')
            hs = R.strategy().half_spreads({0: pool}, (0,))[0]       # each row's bid-offer
            # a package's derivative part (struck off-mid) posts its bid-offer as margin
            pvd = assetlib.values(pool, R.ctx(t)).pvd
            for p_, u_, x_ in zip(pl.buy_rows, pl.buy_units, px):
                k_ = '|'.join(map(str, kp[p_]))
                per = (1.0 / (1.0 - fc) if int(pool.pk_ccy[p_]) != R.REP else 1.0) + hs[p_]
                post = max(-pvd[p_], 0.0) if pool.book.pk_has_deriv[p_] else 0.0
                got[k_] = got.get(k_, 0.0) + u_ * (x_ * per + post)   # reporting cash spent
            assert set(got) <= set(want)
            if pl.diagnostics['unplaced'] <= 1e-9 * pl.diagnostics['budget']:
                tot = sum(got.values())
                for k_ in want:
                    assert got.get(k_, 0.0) / tot == pytest.approx(want[k_], rel=1e-6)
        elif pl.method == 'reinvest':                          # all clipped: left in cash
            assert pl.diagnostics['unplaced'] == pytest.approx(pl.diagnostics['budget'])
        elif pl.method != 'fund':
            assert R.liquidity_pre(t) <= tgt + tol + 1e-6        # nothing left to invest
        assert 0.0 <= R.saa_drift(t) <= 1.0
    assert n >= {29: 1, 30: 1}[r]       # the LP invests to target at decisions: less left over


def test_rule_decision_does_not_leave_cash_idle(m):
    """Second review N2(d): the rule at decision 11 of run 0 sold 360k to rebalance, bought
    nothing (the 25% turnover was spent on the sales) and left 883,501 of cash against a cash
    target of ~23k on 28867b9.  With no turnover cap (owner, 2026-12-03: trading is charged
    its bid-offer, not capped) it reinvests: cash after the decision exceeds
    floor + buffer by less than 10% of the assets (98k against 23k at 11; at 23 the buffer
    itself is 131k).  At 11 it buys a spread of bonds; at 23 (fifth review F1) the decision
    sells only for its swaps' margin and the liquidity need, so it buys no bond with that
    cash -- and still leaves none idle."""
    R = m.Path[0].Run[0]
    f = m.Path[0].fxv
    for t in (11, 23):
        cash = float(R.cash(t) @ f(t))
        need = R.cash_floor(t) + R.buffer_after(t)
        assert cash <= need + 0.10 * R.value(t), (t, cash, need)
    assert len(R.plan(11).buy_rows) >= 10


def test_reinvest_with_sparse_supplier_nodes_fails_at_build():
    """Second review N8: monthly reinvestment with supplied rows and a supplier whose
    expectations exist only at yearly nodes is refused at build with a clear message (on
    28867b9 it raised late, inside a projection)."""
    from model import build
    from almcore.portfoliolib import RunSpec, StrategySpec
    specs = {0: RunSpec(horizon=12, strategy=StrategySpec('rule', (('between', 'reinvest'),)))}
    with pytest.raises(ValueError, match="node_every"):
        build.check_reinvest_supplier(specs, build.STRATEGY, dict(build.SUPPLIER, node_every=12),
                                      True)
    build.check_reinvest_supplier(specs, build.STRATEGY, dict(build.SUPPLIER, node_every=1), True)
    fund = {0: RunSpec(horizon=12, strategy=StrategySpec('rule'))}
    build.check_reinvest_supplier(fund, build.STRATEGY, dict(build.SUPPLIER, node_every=12), True)
    # third review m5: a run opening from another run's state that holds supplied rows (a
    # forward view starts this way) is refused too, even without flow candidates
    from almcore.portfoliolib import Position, FromRun
    held = Position(books=((-2, 'supplier'),), units=(np.ones(2),))
    chain = {0: RunSpec(horizon=24, opening=held),
             1: RunSpec(horizon=24, v0=12, opening=FromRun(0, 0, 11),
                        strategy=StrategySpec('rule', (('between', 'reinvest'),)))}
    with pytest.raises(ValueError, match=r"runs \[1\]"):
        build.check_reinvest_supplier(chain, build.STRATEGY, dict(build.SUPPLIER, node_every=12),
                                      False)
    clean = {0: RunSpec(horizon=24), 1: chain[1]}
    build.check_reinvest_supplier(clean, build.STRATEGY, dict(build.SUPPLIER, node_every=12), False)


def test_limit_breaches_from_drift_reported(m):
    """Third review m3: limit breaches that arise between decisions (the base shrinks with
    liability outflows; reinvestment never buys above a cap) are reported every month
    (``Run.limit_breaches``, in the month's row) and not sold for: on faaac4e rating BBB
    reached 28.8% (run 29, month 35) against 25%, unreported."""
    R = m.Path[0].Run[29]
    f = m.Path[0].fxv
    seen = 0
    for t in range(12, R.last() + 1):
        br = R.limit_breaches(t)
        sh, base = _shares(R, t, f)
        for nm, x in sh['rating'].items():
            if nm == 'BBB' and x > 0.25 * (1 + 1e-6):
                assert br.get('rating:BBB') == pytest.approx(x, rel=1e-6)
                seen += 1
        for k, x in br.items():
            assert x > 0
    assert seen >= 1
    assert 'limit_breaches' in R.month_row(R.last())
    # fourth review m7: minimum shares and the currency limit too (run 25 holds less than the
    # 40% USD minimum), on the mandate's base
    R = m.Path[0].Run[25]
    for t in range(R.v0(), R.last() + 1):
        br = R.limit_breaches(t)
        if 'ccy:0:min' in br:
            usd = sum(float(np.asarray(u, float)[np.asarray(R.cohort(d).pk_ccy) == 0]
                            @ np.asarray(R.val(d, t).pvc)[np.asarray(R.cohort(d).pk_ccy) == 0])
                      for d, u in R.qty(t).items())
            base = sum(float(np.asarray(u, float) @ np.asarray(R.val(d, t).pvc))
                       for d, u in R.qty(t).items()) + float(R.cash(t) @ f(t))
            assert br['ccy:0:min'] == pytest.approx(usd / base, rel=1e-9) and usd / base < 0.40
            break
    else:
        raise AssertionError('run 25 reports no currency minimum breach')


@pytest.mark.parametrize('r', [38])
def test_reinvestment_unplaced_left_in_cash(m, r):
    """Third review m7: with an issuer limit that exempts no one (run 38) the clips leave cash
    unplaced; ``unplaced`` = the amount less the reporting cash actually spent (so the FX
    sizing's leftover counts too), and the cash after the month is the target plus it."""
    R = m.Path[0].Run[r]
    f = m.Path[0].fxv
    pos = 0
    for t in range(R.v0(), R.last() + 1):
        pl = R.plan(t)
        if R.is_decision(t) or pl.method != 'reinvest':
            continue
        d = pl.diagnostics
        assert d['amount'] - d['spent'] == pytest.approx(d['unplaced'], abs=1e-6)
        if d['unplaced'] > 1.0:
            pos += 1
            own_vm = float((R.vm(t) - R.vm_pre(t)).sum(axis=0) @ f(t))
            assert float(R.cash(t) @ f(t)) == pytest.approx(R.cash_target(t) + own_vm
                                                             + d['unplaced'], rel=1e-4)
    assert pos >= 1


def _shares(R, t, f):
    """{attr: {name: share of assets}} after month t (cash-instrument value / (that value +
    cash), reporting), computed here from the units and values."""
    q = R.qty(t)
    inv = {'issuer': {}, 'rating': {}}
    tot = 0.0
    for d, u in q.items():
        con = R.cohort(d).contracts
        x = np.maximum(u, 0.0) * np.maximum(R.val(d, t).pvc, 0.0)
        tot += float(x.sum())
        for p in np.nonzero(x)[0]:
            for a in inv:
                nm = con[p].get(a)
                inv[a][nm] = inv[a].get(nm, 0.0) + float(x[p])
    base = tot + float(R.cash(t) @ f(t))
    return {a: {k: v / base for k, v in d.items()} for a, d in inv.items()}, base


@pytest.mark.parametrize('r', [29, 30, 43, 44])
def test_reinvestment_within_limits(m, r):
    """Second review N2: monthly reinvestment spreads each bucket over several issuers and
    clips every purchase by the mandate's issuer (3%, UST/BUND exempt) and rating (BBB 25%,
    A 50%) limits on the current holdings.  Over 24 months of reinvestment: no issuer or rating
    a reinvestment bought is above its limit after the purchase, and every non-exempt issuer's
    share stays within its limit but for the passive drift of a falling asset base since the
    latest decision.  On 28867b9 issuer A003 reached 46.5% (run 29) and 19.7% (run 30)."""
    R = m.Path[0].Run[r]
    f = m.Path[0].fxv
    cap = {('issuer', None): 0.03, ('rating', 'BBB'): 0.25, ('rating', 'A'): 0.50}
    exempt = ('UST', 'BUND')
    n = 0
    for t in range(12, R.last() + 1):
        sh, base = _shares(R, t, f)
        d = R.last_decision(t)
        drift = max(_shares(R, d, f)[1] / base, 1.0)
        for nm, x in sh['issuer'].items():
            if nm not in exempt:
                assert x <= 0.03 * drift * 1.02, (t, nm, x)
        pl = R.plan(t)
        if pl.method != 'reinvest' or not len(pl.buy_rows):
            continue
        n += 1
        pool = R.reinvest_pool(t)
        for p in pl.buy_rows:
            iss, rt = pool.contracts[p].get('issuer'), pool.contracts[p].get('rating')
            if iss not in exempt:
                assert sh['issuer'][iss] <= cap[('issuer', None)] * (1 + 2e-3), (t, iss)
            if ('rating', rt) in cap:
                assert sh['rating'][rt] <= cap[('rating', rt)] * (1 + 2e-3), (t, rt)
        # the pool offers several issuers per bucket (the most room first)
        assert len({c.get('issuer') for c in pool.contracts}) >= 3
    # (fourth round: the rule closes key-rate gaps with swaps instead of selling bonds, so it
    # holds less cash above the target -- three reinvestment months in run 29, four before)
    # (fourth review M2: the target reserves the next decision's requirement, so the rule
    # reinvests in two months of run 29)
    assert n >= {29: 1, 30: 1, 43: 1, 44: 1}[r]


def test_reinvestment_merged_equals_unmerged(m):
    """Monthly cohorts with merging above 3 (run 31; 12 is the W1 setting, never reached in 36
    months) give the results of the unmerged run (32) to the summation order."""
    a, b = rows(m, 31), rows(m, 32)
    bal = _bal(b)
    for x, y in zip(a, b):
        assert np.allclose(x['cash'], y['cash'], rtol=0, atol=1e-12 * bal)
    R31, R32 = m.Path[0].Run[31], m.Path[0].Run[32]
    assert max(len(R31.qty(t)) for t in range(T)) <= 4 < max(len(R32.qty(t)) for t in range(T))


def test_buffer_ignores_derivative_settlements(m):
    """Owner's buffer, test (iii): the payer swap alone (run 33).  Its settlements within the 12
    months do not enter the buffer: the cash-flow part is the liability payments alone (no
    assets), and the buffer is that net outflow offset by the worst instantaneous stressed
    change of the swap's value (a gain included); the operating cash is 2% of the total
    portfolio (cash + the swap's MTM - the collateral held)."""
    R = m.Path[0].Run[33]
    f = m.Path[0].fxv
    for t in (11, 23):
        q = R.qty(t - 1)
        lad = {d: R.expected_receipts(d, t) for d in q}
        assert all(np.allclose(x, 0.0, atol=1e-9) for x in lad.values())   # no asset legs
        cf = R.buffer_cf(t, False)
        # independent of the code under test: the liability payments the run actually makes in
        # months t+1 .. t+12 (path 0: the product model's expectation is realised)
        paid = np.array([float(m.Path[0].liab_payment(u) @ f(u)) for u in range(t + 1, t + 13)])
        assert np.allclose(cf, -paid, rtol=1e-9, atol=1e-6)
        worst = float(R.stress_dmtm(t).sum(axis=1).min())
        assert R.buffer(t) == pytest.approx(max(0.0, -(float(cf.sum()) + worst)), rel=1e-12)
        assert R.cash_floor(t) == pytest.approx(max(0.0, 0.02 * R.value_pre(t)), rel=1e-12)


def test_buffer_derivative_gain_offsets(m):
    """Owner (2026-12-02, amendment): a gain of the derivatives under every named stress
    offsets the cash-flow shortfall.  Run 34: a tenth of the payer swap alone with the one stress
    under which it gains (rates up); at the decision of 23 the window's liabilities are a net
    outflow, and the buffer is that outflow LESS the gain.  On 28867b9 the gain counted as 0
    and the buffer was the whole outflow."""
    R = m.Path[0].Run[34]
    for t in (23,):
        gain = R.stress_dmtm(t).sum(axis=1)
        assert gain.shape == (1,) and gain[0] > 0.0              # a gain under every stress
        short = -float(R.buffer_cf(t, False).sum())
        assert short > gain[0] > 0.0
        assert R.buffer(t) == pytest.approx(short - gain[0], rel=1e-12)
        assert R.buffer(t) < short - 0.5 * gain[0]               # visibly below the outflow


def test_operating_cash_on_total_portfolio(m):
    """Owner (2026-12-02, amendment): the 2% operating cash is of the TOTAL portfolio, cash
    included -- positions at market value (derivatives' MTM included) + cash - the collateral
    held (``value_pre``) -- recomputed every month under ``valuation='all'``.  Run 0 holds
    material cash, so the base differs visibly from the positions alone (the base on 28867b9)."""
    R = m.Path[0].Run[0]
    f = m.Path[0].fxv
    seen = 0
    for t in range(R.v0(), R.last() + 1):
        q = R.qty(t - 1)
        pos = sum(float(q[d] @ R.val(d, t).pv) for d in q)
        cash = float(R.cash_pre(t) @ f(t))
        coll = float((R.coll_pre(t) @ f(t)).sum())
        total = pos + cash - coll
        assert R.value_pre(t) == pytest.approx(total, rel=1e-12)
        assert R.cash_floor(t) == pytest.approx(0.02 * total, rel=1e-12)
        if cash > 0.05 * pos:
            seen += 1
            assert R.cash_floor(t) > 0.02 * pos * 1.04         # visibly above 2% of positions
    assert seen >= 6
    # the setting for selective valuation: the base held from the latest decision
    S = m.Path[0].Run[35]
    assert S.run_spec().valuation == 'selective' and S.param('operating_base') == 'decision'
    held = 0
    for t in range(S.v0(), S.last() + 1):
        d = S.last_decision(t)
        if S.is_decision(t):
            assert S.operating_base(t) == S.value_pre(t)
        elif d >= 0:
            assert S.operating_base(t) == S.value(d)
            held += 1
    assert held > 0


@pytest.mark.parametrize('s', [0, F.STRESS_DEC_ID])
def test_decision_holds_the_post_trade_buffer(m, s):
    """Second review N1: under the default buffer (the cash-flow bracket) a decision leaves
    liquidity >= floor + the buffer of the book it ENDS with -- the model's own revaluation of
    the post-trade cohorts (``buffer_after``: their window receipts and stressed changes), not
    the strategy's linear sum -- or reports the gap; and the strategy's post-trade buffer
    (``diagnostics['buffer_after']``, from the per-unit columns) equals the model's.  The
    per-unit columns reproduce the model's pre-trade buffer.  On 28867b9 path 9003 run 30
    (LP + reinvestment, 10 derivative purchases) left 44,920 below floor + post-trade buffer
    and reported floor_gap = 0."""
    P = m.Path[s]
    for r in (0, 1, 29, 30, 37):          # 37: the linear margin estimate in the bracket
        R = P.Run[r]
        for t in (11, 23):
            pl = R.plan(t)
            D = R.Decision[t]
            inp = D.inputs()
            assert inp.window is not None and len(inp.stresses) == 2
            hq = inp.held.q if inp.held is not None else np.zeros(0)
            assert dec.post_buffer(inp, hq, np.zeros(inp.cand.n)) == pytest.approx(
                R.buffer(t), rel=1e-9, abs=1e-6)
            post = R.buffer_after(t)
            liq = float(R.cash(t) @ P.fxv(t))
            need = R.cash_floor(t) + post
            gap = pl.diagnostics.get('floor_gap', 0.0)
            assert liq >= need - gap - 1e-5 * need - 1.0, (s, r, t, liq, need, gap)   # funding tol
            if '+fund' not in pl.method and pl.method != 'none':
                # the per-unit columns reproduce the model's revaluation of the book left
                # when purchased gains count; the plan holds the buffer with them excluded
                # (third review F3, the default), never less
                from dataclasses import replace as _rp
                hq, cq = dec.post_units(inp, pl)
                full = dec.post_buffer(_rp(inp, purchase_gains=True), hq, cq)
                assert full == pytest.approx(post, rel=1e-9, abs=1e-6)
                assert pl.diagnostics['buffer_after'] == pytest.approx(
                    dec.post_buffer(inp, hq, cq), rel=1e-9, abs=1e-6)
                assert pl.diagnostics['buffer_after'] >= post * (1 - 1e-9) - 1e-6


def test_foreign_csa_stressed_call_excludes_translation(m):
    """Second review N7: the stressed margin call of a CSA in a foreign currency (CPTY3, EUR)
    is the change of the value in EUR paid at the stressed rate; the translation of the
    existing value is not a call.  Under a pure EUR FX stress (run 36) the EUR swaps' EUR
    value does not move, so CPTY3's call is nil -- on 28867b9 it was the MTM x 1% -- while
    the USD-CSA set holding the FX legs (CPTY1) has a real call."""
    R = m.Path[0].Run[36]
    names = list(m.Universe.csas.names)
    k3, k1 = names.index('CPTY3'), names.index('CPTY1')
    for t in (11, 23):
        mtm = R.mtm(t, False)
        d = R.stress_dmtm(t)[0]
        assert abs(mtm[k3]) > 1.0e3                          # a EUR CSA position is held
        assert abs(d[k3]) <= 1e-9 * abs(mtm[k3]) + 1e-6
        assert abs(d[k1]) > 1.0e2


def _relief_left(R, t):
    """Reporting value a sale of the free units left after month t could still add to
    liquidity less the window receipts it would give up (computed here: cash-instrument value
    net of cost, sale haircut and the sweep's FX cost, less the units' window receipts)."""
    out = 0.0
    q, en = R.qty(t), R.enc(t)
    for d, u in q.items():
        free = np.maximum(np.asarray(u, float) - (en[d] if d in en else 0.0), 0.0)
        pvc = np.maximum(np.asarray(R.val(d, t).pvc, float), 0.0)
        h = np.broadcast_to(R.haircut_rates(d, t, 'sales'), pvc.shape)
        b = R.cohort(d)
        fxc = np.where(np.asarray(b.pk_ccy) != R.REP, R.param('fx_cost'), 0.0) \
            if getattr(b, 'kind', 'legs') == 'legs' else 0.0
        rel = pvc * (1.0 - R.param('bond_cost') - h - fxc)
        if R.param('buffer_method') == 'cashflow':
            rel = rel - np.asarray(R.window_receipts(d, t), float)
        out += float(free @ np.maximum(rel, 0.0))
    return out


@pytest.mark.parametrize('s', [0, 1, 9001, F.STRESS_DEC_ID, F.STRESS_MID_ID, F.FWD])
def test_every_decision_holds_floor_and_post_buffer_or_reports_gap(m, s):
    """Third review F1 (the reviewer's scan_n1 as a test): at every decision of every fixture
    run, liquidity after the month (after the decision, the funding rule, the post-trade
    margin call and the sweep) is at least the cash floor + the buffer of the book left
    (``buffer_after``, the model's revaluation), or the difference is reported
    (``Run.floor_gap``) and no free unit is left whose sale would still add relief.  On
    faaac4e path 9003 run 36 month 23 was 12,080 short with 936,901 of free units left and no
    gap reported."""
    P = m.Path[s]
    n = 0
    for r in sorted(F.specs()):
        R = P.Run[r]
        for t in range(R.v0(), R.last() + 1):
            if not R.is_decision(t) or R.param('buffer_method') == 'none':
                continue
            n += 1
            liq = float(R.mh.liquidity(R.cash(t), P.fxv(t), R.REP, R.param('fx_cost')))
            need = R.cash_floor(t) + R.buffer_after(t)
            gap = R.floor_gap(t)
            tol = 1e-5 * max(need, 1.0) + 1.0
            if gap > tol:
                assert _relief_left(R, t) <= tol, (s, r, t, gap, _relief_left(R, t))
            # fourth review m1 (in place of an assertion true by floor_gap's definition): the
            # funding after a decision is sized exactly -- it never sells beyond the need
            if 'fund' in R.plan(t).method and gap <= tol:
                assert liq - need <= tol, (s, r, t, liq - need)
    assert n >= 40


@pytest.mark.parametrize('s', [0, 1, F.STRESS_DEC_ID])
def test_funding_after_decision_counts_package_gains_given_up(m, s):
    """Fourth review m1: the reviewer's suspected undersell, constructed (run 45): the
    funding after decision 23 sells asset swaps whose payer swap gains under the worst stress
    (a receiver swap makes rates-up the worst), so each sale raises the buffer by its window
    receipts and that gain.  The sale is sized on both, re-measured on the book left: the
    requirement (floor + the buffer after) is met exactly, neither short nor oversold."""
    from almcore.portfoliolib import decision as dec
    R, P, t = m.Path[s].Run[45], m.Path[s], 23
    pl = R.plan(t)
    assert 'fund' in pl.method
    inp = R.Decision[t].inputs()
    slack, k = dec.post_bracket(inp, *dec.post_units(inp, R.decision(t)['plan']))
    key = {(int(c), int(w)): i for i, (c, w) in enumerate(zip(inp.held.cohort, inp.held.row))}
    gain = sum(u * inp.held.dvd[key[(int(c), int(w))], k]
               for c, w, u in zip(pl.sell_cohort, pl.sell_row, pl.sell_units))
    assert k is not None and gain > 1000.0            # gains under the worst stress sold
    liq = float(R.mh.liquidity(R.cash(t), P.fxv(t), R.REP, R.param('fx_cost')))
    need = R.cash_floor(t) + R.buffer_after(t)
    assert R.floor_gap(t) == 0.0
    assert abs(liq - need) <= 1e-6 * need + 1.0, (liq, need)


@pytest.mark.parametrize('s', [0, 1, F.STRESS_DEC_ID])
def test_turnover_reported_and_optional_cap(m, s):
    """Owner, 2026-12-03: turnover = the matched part of a decision's trades, min(sales,
    purchases) ("20$ sales with 15$ purchases means $15 turnover"), reported in every rule and
    LP plan with sales, purchases and the bid-offer paid (shares of the base); no cap by
    default -- the bid-offer restrains trading.  The optional cap (runs 39 rule, 40 LP:
    ``turnover_max`` 0.25, the linear form) holds in both strategies alike: discretionary
    sales + purchases <= cap (forced sales to floor + buffer exempt); on faaac4e the rule sold
    31.8% of the base at path 0 run 0 month 11 with a 25% cap."""
    P = m.Path[s]
    n = {'rule': 0, 'lp': 0}
    for r in sorted(F.specs()):
        R = P.Run[r]
        for t in range(R.v0(), R.last() + 1):
            if not R.is_decision(t):
                continue
            pl = R.decision(t)['plan']
            if pl.method not in ('rule', 'lp'):
                continue
            tv = pl.diagnostics['turnover']
            assert tv['turnover'] == pytest.approx(min(tv['sales'], tv['purchases']))
            assert tv['turnover_share'] == pytest.approx(tv['turnover'] / tv['base'])
            assert tv['bidoffer_bonds'] >= 0 and tv['bidoffer_derivs'] >= 0
            if r in (39, 40):
                relaxed = pl.status == 'relaxed' and any(
                    'turnover' in str(b[0]) for b in pl.diagnostics.get('binding', ()))
                assert tv['cap'] == pytest.approx(0.25 * tv['base'])
                if not relaxed:
                    assert (tv['discretionary_sales'] + tv['purchases']
                            <= tv['cap'] * (1 + 1e-6) + 1e-6), (s, r, t, tv)
            else:
                assert tv['cap'] == float('inf')
            n[pl.method] += 1
    assert n['rule'] >= 10 and n['lp'] >= 10, n


def test_rule_rebalancing_sales_capped(m):
    """Third review F2(a), under the optional cap (run 39, ``turnover_max`` 0.25): the rule's
    rebalancing sales are limited by it (path 0 month 11: 31.8% of the base on faaac4e); its
    shortfall sales (to floor + buffer) are exempt and reported as forced."""
    pl = m.Path[0].Run[39].decision(11)['plan']
    tv = pl.diagnostics['turnover']
    assert tv['discretionary_sales'] + tv['purchases'] <= tv['cap'] * (1 + 1e-9)
    assert tv['sales'] == pytest.approx(tv['discretionary_sales'] + tv['forced_sales'])


def test_relaxed_decision_purchased_gains_under_each_setting(m):
    """Fourth review M1 / fifth review F3 (the owner's choice, pending): what a relaxed
    decision does with purchased derivatives' stressed gains, under each setting -- documented,
    not asserted as correct.  Feasible decisions at the default (runs 1 and 30, month 23,
    paths 0 and 9003) buy no derivatives that gain under every named stress.

    (a) ``relaxed_purchase_gains='clip'`` acts only on a decision relaxed on the cash
    requirement (rows ``mincash`` / ``vm.*``): run 25 at month 23 is relaxed on the currency
    and issuer limits alone (floor gap 0) and is bit-identical under both settings.

    (b) The reviewer's 90% variant of run 25 (month 23) is relaxed on ``mincash``:
    'count' (default): the least relaxation buys derivatives gaining under both stresses
    (about +12.2k / +16.2k), which lower the measured shortfall to about 44.9k at the price
    of about 6.2M of key-rate breach.  'clip' re-decides with the post-trade book's stressed
    term capped at no gain (``cap_gains``) -- not per unit: a purchased hedge still offsets a
    held derivative's loss, up to zero -- so the purchases gain under one stress and lose under
    the other (+19.9k / -20.1k), the shortfall is about 57.8k and no key rate is breached
    (the per-unit clip of the fourth round breached 1.08M).

    (c) The bid-offer multiplier moves neither: over the plans phase 2 may choose from (the
    minimisers of the weighted relaxation; ``solve.relaxed_range``) the bid-offer ranges by
    less than 1e-3 of itself (1.4e-7 in the 90% cases, 2.3e-4 at run 25 as it is: the
    relaxation's tolerance) -- the minimiser is unique up to that tolerance,
    so a weight on the bid-offer has nothing to choose between (the plans at multipliers
    1 and 5 differ in a row or two of equal value, the same bid-offer)."""
    from dataclasses import replace
    from almcore.portfoliolib import StrategySpec, strategy as pfs
    from almcore.mandate import xmandate, solve

    def gains(inp, pl):
        hq, cq = dec.post_units(inp, pl)
        return [float(cq @ inp.cand.dvd[:, k]) for k in range(inp.cand.dvd.shape[1])]

    def make(how, mult=1.0):
        return pfs.make(StrategySpec('mandate', (('operating_cash', 0.70),
                                                 ('relaxed_purchase_gains', how),
                                                 ('bidoffer_mult', mult))), m.Strategy.defaults)
    for s, r in ((0, 1), (0, 30), (F.STRESS_DEC_ID, 30)):
        R = m.Path[s].Run[r]
        inp = R.Decision[23].inputs()
        assert inp.purchase_gains                        # the default: gains count
        assert min(gains(inp, R.decision(23)['plan'])) <= 1.0, (s, r)
    R = m.Path[0].Run[25]
    inp = R.Decision[23].inputs()
    # (a)
    pa, pb = make('count').decide(inp), make('clip').decide(inp)
    assert pa.status == 'relaxed' and not pfs.cash_relaxed(pa)
    assert {n.split('[')[0] for n, _, _ in pa.diagnostics['relaxation']} == {'limit.ccy',
                                                                             'limit.issuer'}
    for f in ('buy_rows', 'buy_units', 'sell_cohort', 'sell_row', 'sell_units', 'cash_delta'):
        assert np.array_equal(getattr(pa, f), getattr(pb, f)), f
    assert 'relaxed_clip' not in pb.diagnostics
    # (b)
    i90 = replace(inp, floor=0.9 * R.value_pre(23))
    out = {}
    for how in ('count', 'clip'):
        for mult in (1.0, 5.0):
            pl = make(how, mult).decide(i90)
            assert pl.status == 'relaxed' and pfs.cash_relaxed(pl)
            rel = pl.diagnostics['relaxation']
            tv = pl.diagnostics['turnover']
            out[how, mult] = dict(gains=gains(i90, pl),
                                  short=sum(v for n, _, v in rel if n.startswith('mincash')),
                                  kr=sum(v for n, _, v in rel if n.startswith('kr[')),
                                  bo=tv['bidoffer_bonds'] + tv['bidoffer_derivs'])
    c, k = out['count', 1.0], out['clip', 1.0]
    assert min(c['gains']) > 1.0e4 and c['short'] == pytest.approx(44_900, rel=0.01)
    assert c['kr'] == pytest.approx(6.2e6, rel=0.02)
    assert min(k['gains']) < -1.0e4 < 1.0e4 < max(k['gains'])     # a hedge, not a free gain
    assert k['short'] == pytest.approx(57_790, rel=0.01) and k['kr'] == 0.0
    # (c)
    for how in ('count', 'clip'):
        assert out[how, 1.0]['short'] == pytest.approx(out[how, 5.0]['short'], rel=1e-6)
        assert out[how, 1.0]['bo'] == pytest.approx(out[how, 5.0]['bo'], rel=1e-6)
    sp = make('count')
    for x in (i90, replace(i90, cap_gains=True), inp):
        pl = xmandate.decide(sp.mandate(x.settings.codes), *dec.to_mandate_objects(x),
                             pricing=0, keep=True)
        mm, _, _, sol = pl.diagnostics['_model']
        bo = sum(sol.lp.obj_vec[t] for t in ('bidoffer_bonds', 'bidoffer_derivs', 'fx_cost'))
        lo, hi = solve.relaxed_range(mm, sol.lp, bo)
        assert pl.status == 'relaxed' and hi - lo <= 1e-3 * hi, (lo, hi)


def test_swap_bought_off_mid_value_margin_no_fee(m):
    """Owner, 2026-12-03: the bid-offer of a derivative is not paid in cash; it is in the
    terms.  A swap bought at a decision (path 0, run 1, month 11) is struck at the dealer's
    side: at mid it is worth -h x DV01 on the trade date (h = ``swap_cost_bp_yr`` bp of rate;
    DV01 computed here by repricing the template row's fixed rate), no fee is paid for it (the
    plan's fees are the cash instruments' and the sales' alone), and that day-one value is
    what the month's margin posts (``entry_cost``, in the value identity)."""
    from almcore import assetlib
    P = m.Path[0]
    R = P.Run[1]
    t = 11
    D = R.Decision[t]
    pl = R.decision(t)['plan']
    pool = D.pool()
    sel = pl.buy_rows < pool.npkg
    rows, units = pl.buy_rows[sel], pl.buy_units[sel]
    do = dec.deriv_only(pool)[rows]
    assert do.sum() >= 3
    h = R.param('swap_cost_bp_yr')
    tpl = m.Universe.template(t)
    info, csas, ctx = m.Scenarios.set_info(), m.Universe.csas, P.ctx(t)
    vnew = R.val(t + 1, t).pv
    entry = 0.0
    for k in np.nonzero(do)[0]:
        one = assetlib.take(tpl, np.array([rows[k]]))
        v = [assetlib.values(assetlib.attach(assetlib.reprice(one, [x]), info, csas), ctx).pv[0]
             for x in (0.0, 1.0)]
        dv01 = abs(v[1] - v[0]) * 1e-4
        assert vnew[k] == pytest.approx(-h * dv01, rel=1e-6)      # -h x DV01 at mid
        entry += units[k] * h * dv01
    tr = R.trades(t)
    assert tr['entry_cost'] == pytest.approx(entry, rel=1e-6)
    q = R.new_cohorts(t)[t + 1]
    assert float(q[do] @ R.dval(t + 1, t)[do]) == pytest.approx(-entry, rel=1e-6)  # posted
    inp = D.inputs()
    f, cand, held = inp.fx, inp.cand, inp.held
    fee = np.zeros(len(f))
    for p_, u_ in zip(np.searchsorted(cand.row, pl.buy_rows), pl.buy_units):
        if not cand.deriv_only[p_]:
            fee[cand.ccy[p_]] += u_ * cand.cost[p_] / f[cand.ccy[p_]]
    key = {(int(c), int(r)): i for i, (c, r) in enumerate(zip(held.cohort, held.row))}
    for c_, r_, u_ in zip(pl.sell_cohort, pl.sell_row, pl.sell_units):
        i = key[(int(c_), int(r_))]
        fee[held.ccy[i]] += u_ * held.cost[i] / f[held.ccy[i]]
    assert np.allclose(np.asarray(pl.cost, float), fee, rtol=1e-9, atol=1e-9)   # no swap fee
    assert abs(R.id_value(t)) < 1e-6 * abs(R.value(t))


def test_every_family_pays_a_bid_offer(m):
    """Owner, 2026-12-03: all trading incurs its bid-offer, for every instrument family -- a
    package's cash part its half-spread on price (by rating), its derivative part by type
    (``decision.deriv_cost``): an interest-rate swap bp x DV01, an FX forward points x
    notional, a cross-currency swap (the hedged EUR bond's) basis bp x notional x years.  On
    the fixture's decision candidates and holdings every family is charged, and a funding sale
    of a package unwinds its derivative part at that cost too."""
    P = m.Path[0]
    seen = {}
    for r in (1, 2, 4, 30):
        R = P.Run[r]
        for t in (11, 23):
            if not R.is_decision(t):
                continue
            D = R.Decision[t]
            c, pool = D.inputs().cand, D.pool()
            for i, row in enumerate(c.row):
                if row < pool.npkg:
                    f = str(pool.pk_family[row])
                    seen.setdefault(f, []).append((c.cost_cash[i], c.cost_deriv[i], c.deriv[i],
                                                   bool(pool.pk_has_deriv[row]),
                                                   abs(c.vcash[i]) > 0))
            h = D.inputs().held
            for i in range(h.n):
                b = R.cohort(int(h.cohort[i]))
                if getattr(b, 'kind', 'legs') == 'legs':
                    w = int(h.row[i])
                    bk, dt = b.book, int(R.ctx(t).date)       # derivative flows left
                    alive = any(bool(bk.lg_deriv[l]) and
                                bk.a['cf_date'][bk.a['cf_lo'][l]:bk.a['cf_lo'][l + 1]].max() > dt
                                for l in bk.pk_leg[bk.pk_lo[w]:bk.pk_lo[w + 1]])
                    seen.setdefault(str(b.pk_family[w]), []).append(
                        (h.cost_cash[i], h.cost_deriv[i], h.deriv[i],
                         bool(b.pk_has_deriv[w]) and alive, abs(h.vcash[i]) > 0))
    assert {'BOND', 'FRN', 'IRS', 'FXFWD', 'HEDGED_FX_BOND', 'FX_FWD_BOND',
            'ASSET_SWAP'} <= set(seen), sorted(seen)
    for f, xs in seen.items():
        for cc, cd, _, has_d, has_c in xs:
            if not (has_c or has_d):
                continue                  # nothing left to trade (a matured unit)
            assert cc + cd > 0, f
            if has_d:
                assert cd > 0, f          # the derivative part is charged
            if has_c:
                assert cc > 0, f          # the cash part is charged
    # a funding sale's rate on the cash value includes the derivative part's unwind
    R = P.Run[1]
    t = 11
    pool = R.Decision[t].pool()
    hsb = R.strategy().half_spreads({0: pool}, (0,))[0]
    uv = assetlib.values(pool, R.ctx(t))
    hsd = R.strategy().half_spreads({0: pool}, (0,), {0: uv}, P.fxv(t), t, ctx=R.ctx(t))[0]
    fam = np.array([str(x) for x in pool.pk_family])
    pkg = (fam == 'HEDGED_FX_BOND') | (fam == 'ASSET_SWAP')
    assert pkg.any() and np.all(hsd[pkg] > hsb[pkg])
    assert np.allclose(hsd[fam == 'BOND'], hsb[fam == 'BOND'])
    # fourth review m2: one measure of a derivative's bid-offer -- the strike's cost at entry
    # (``pool_dcost``), the unwind's (``deriv_annuity_cost``, the unit tables') and a funding
    # sale's (the rate on the cash value) agree on every derivative candidate
    st = R.Decision[t].settings()
    st = st if not isinstance(st, dict) else dec.Settings(**st)
    one = dec.deriv_annuity_cost(pool, R.ctx(t), st)
    dc = R.Decision[t].pool_dcost()
    hd = np.asarray(pool.book.pk_has_deriv, bool)
    assert hd.sum() >= 10 and np.all(one[hd] > 0)
    assert one[hd] == pytest.approx(dc[hd], rel=1e-9)
    pvc = np.abs(np.asarray(uv.pvc, float))
    assert ((hsd - hsb) * pvc)[pkg] == pytest.approx(one[pkg], rel=1e-9)


def test_package_derivative_struck_off_mid(m):
    """Fourth round (a): a package's derivative part is treated as a standalone derivative --
    struck off-mid on its quoted spread (an asset swap's received spread, a cross-currency
    swap's basis), worth -its bid-offer at mid on the trade date, no fee in cash, the cost
    posted as variation margin; only the cash part's bid-offer is in the package's cash
    price.  (1) On one asset swap and one hedged EUR bond struck on the fixture's market:
    cash at trade = the bond's value only, the derivative part's value = -cost.  (2) In the
    model (run 37 buys a hedged EUR bond at month 11): its day-one derivative value is -its
    cost, the plan's fee holds the cash part's bid-offer only, the margin posts the cost
    (``entry_cost``), and identities and the monthly replay close."""
    from model import helpers as mh, universe as U, replay
    from almcore import portfoliolib as pf
    from almcore.assetlib import books as BK
    P = m.Path[0]
    t = 11
    ctx = P.Run[1].ctx(t)
    eff = U.spot_date(U.node_date(t + 1))
    asw = dict(U.asset_swap(eff, 10, 0.0, 0.0), par=('leg0', 1.0))
    tpl = BK.prepare([asw, U.hedged_eur_bond(eff, 10, 0.0, 0.0, 1.08)], U.conventions())
    info, csas = m.Scenarios.set_info(), m.Universe.csas
    pool, cost = mh.struck_pool(tpl, ctx, info, csas, U.par_rates, 0.2, 0.0003, 0.5)
    u = assetlib.values(pool, ctx)
    C = len(info.currencies)
    assert np.all(cost > 0)
    assert u.pvd == pytest.approx(-cost, rel=1e-9, abs=1e-15)      # struck: -cost at mid
    assert [c.get('struck_spread_shift', 0.0) != 0.0 for c in pool.contracts] == [True, True]
    q = np.ones(2)
    fxv = P.fxv(t)
    cash, _ = pf.trade_cash(pool, q, u, C, entry=True)
    assert float(cash @ fxv) == pytest.approx(-float(u.pvc.sum()), rel=1e-12)   # bond only
    # (2) in the model
    R = P.Run[37]
    pl = R.decision(t)['plan']
    D = R.Decision[t]
    dpool, dcost = D.pool(), D.pool_dcost()
    fam = np.array([str(x) for x in dpool.pk_family])
    sel = pl.buy_rows < dpool.npkg
    rows, units = pl.buy_rows[sel], pl.buy_units[sel]
    hk = np.nonzero(fam[rows] == 'HEDGED_FX_BOND')[0]
    assert len(hk) == 1
    k = int(hk[0])
    new = R.new_cohorts(t)[t + 1]
    vnew = R.val(t + 1, t)
    assert vnew.pvd[k] == pytest.approx(-dcost[rows[k]], rel=1e-9)
    hd = np.asarray(R.cohort(t + 1).book.pk_has_deriv, bool)
    assert R.trades(t)['entry_cost'] == pytest.approx(-float(new[hd] @ vnew.pvd[hd]), rel=1e-12)
    assert units[k] * dcost[rows[k]] > 0
    inp = D.inputs()
    ci = int(np.searchsorted(inp.cand.row, rows[k]))
    assert inp.cand.cost_deriv[ci] == pytest.approx(dcost[rows[k]])
    fee = np.zeros(C)
    for p_, u_ in zip(np.searchsorted(inp.cand.row, pl.buy_rows), pl.buy_units):
        fee[inp.cand.ccy[p_]] += u_ * inp.cand.cost_cash[p_] / inp.fx[inp.cand.ccy[p_]]
    hk_ = {(int(c), int(w)): i for i, (c, w) in enumerate(zip(inp.held.cohort, inp.held.row))}
    for c_, w_, u_ in zip(pl.sell_cohort, pl.sell_row, pl.sell_units):
        i = hk_[(int(c_), int(w_))]
        fee[inp.held.ccy[i]] += u_ * inp.held.cost[i] / inp.fx[inp.held.ccy[i]]
    assert np.allclose(np.asarray(pl.cost, float), fee, rtol=1e-9, atol=1e-9)
    assert abs(R.id_value(t)) < 1e-6 * abs(R.value(t))
    assert np.max(np.abs(R.id_cash(t))) < 1e-6 * abs(R.value(t))
    out = replay.replay(replay.trade_log(R))
    assert out['monthly_cash_rel'] < 1e-12 and out['monthly_units_abs'] < 1e-9
    assert out['monthly_coll_rel'] < 1e-12


@pytest.mark.parametrize('t', [11, 23])
def test_rule_key_rates_by_swaps(m, t):
    """Fourth round (b), owner: "key rates are cheap to match with rate swaps".  By default
    (``kr_rebalance='swaps'``) the rule does not sell bonds to bring key-rate risk back
    inside its band: payer / receiver swaps close the gap before any purchase, within the
    notional limit and the margin room (selling only what the swaps' margin needs); bonds
    are sold for key rates only for what the swaps cannot close, reported.  Against the
    earlier rule (``'bonds'``, a setting) on path 0 run 0: far less sold for key rates, and
    less bid-offer paid by the whole decision, the floor + buffer held in both."""
    from almcore.portfoliolib import StrategySpec, strategy as pfs
    R = m.Path[0].Run[0]
    inp = R.Decision[t].inputs()
    keep = tuple((k, v) for k, v in R.strategy().params.items()
                 if k in pfs.MANDATE_KEYS or k in ('sale_mode', 'rebalance'))
    res = {}
    for mode in ('swaps', 'bonds'):
        pl = pfs.make(StrategySpec('rule', keep + (('kr_rebalance', mode),)),
                      m.Strategy.defaults).decide(inp)
        res[mode] = pl.diagnostics
        assert pl.diagnostics.get('floor_gap', 0.0) <= 1e-6
    d = R.decision(t)['plan'].diagnostics['kr_rebalance']       # the model's default
    assert d['mode'] == 'swaps' and d['swap_notional'] > 0
    sw, bd = res['swaps']['kr_rebalance'], res['bonds']['kr_rebalance']
    assert sw['bond_sales'] <= 0.01 * bd['bond_sales'] and bd['bond_sales'] > 0
    bo = {k: v['turnover']['bidoffer_bonds'] + v['turnover']['bidoffer_derivs']
          for k, v in res.items()}
    assert bo['swaps'] < 0.8 * bo['bonds']


def test_reinvestment_happens_and_is_not_force_sold(m):
    """Fifth review F2, sixth check m4 (the measure in the model, ``Run.reinvest_sold``, in the
    reporting currency; bounds by principle, not tuned).  (i) The monthly reinvestment happens:
    the LP every 6 months (run 62, the reviewer's case) spends on it between decisions on
    every path, the rule annually under 'at_next_decision' (run 47) on some path.  (Under the
    default 'next_decision' with annual decisions -- runs 29, 30 -- it reinvests nothing on the
    fixture: the target reserves the receipts the window will need before the next decision;
    reported in REPORT.)  (ii) Under the targets that hold the next decision's requirement
    ('next_decision', 'at_next_decision': runs 29, 47, 62, 64) the next decision force-sells
    at most 5% of what the reinvestment bought since the previous one (measured: 0-3%; the LP
    every 6 months sells 53k of 84k at month 17 for a need of 685 -- discretionary, reported
    by source in REPORT); under 'current' (this month's buffer: runs 46, 48, 63) it force-sells
    more than that on every path (15-75%): the assertion separates the targets (seventh check
    m4: the earlier bound, forced <= forced need, held by definition).  (iii) Where nothing is reinvested (LP
    annually, run 30, path 1) every month's liquidity is within the reinvestment's tolerance of
    its target: the target absorbed the receipts, which is reported, not hidden."""
    spent, forced = {}, {}
    for s in (0, 1, F.STRESS_DEC_ID):
        for r in (29, 47, 62, 64, 46, 48, 63):
            R = m.Path[s].Run[r]
            for t in range(R.v0(), R.last() + 1):
                if not R.is_decision(t):
                    continue
                x = R.reinvest_sold(t)
                spent[s, r] = spent.get((s, r), 0.0) + x['reinvested']
                forced[s, r] = forced.get((s, r), 0.0) + x['forced']
                if r in (29, 47, 62, 64):
                    assert x['forced'] <= 0.05 * x['reinvested'] + 1e-9, (s, r, t, x)
    for s in (0, 1, F.STRESS_DEC_ID):
        for r in (46, 48, 63):
            assert forced[s, r] > 0.05 * spent[s, r] > 0.0, (s, r)
    assert max(spent[s, 47] for s in (0, 1, F.STRESS_DEC_ID)) > 0.0
    assert min(spent[s, 62] for s in (0, 1, F.STRESS_DEC_ID)) > 0.0
    R = m.Path[1].Run[30]
    for t in range(R.v0(), R.last() + 1):
        if R.is_decision(t):
            assert R.reinvest_sold(t)['reinvested'] == 0.0
            continue
        if R.last_decision(t) < 0:
            continue
        tgt = R.cash_target(t)
        assert R.liquidity_pre(t) - tgt <= max(R.param('reinvest_min_ticket'),
                                               R.param('reinvest_tol') * tgt) + 1e-9


@pytest.mark.parametrize('r', [47, 49, 64])
def test_at_next_decision_target_holds_the_rolling_buffer(m, r):
    """Sixth check m3: 'at_next_decision' is this month's rolling-window buffer (the owner's
    rule), the requirement at the next decision date as projected now, and the floor alone for
    the months between -- never below the owner's rule (it was the next decision's term alone:
    run 47 on path 1 reinvested while about 27k below floor + this month's buffer; run 64
    reinvested at month 12 and sold for the floor at months 13 and 14)."""
    from almcore.portfoliolib import buffers as bf
    for s in (0, 1):
        R = m.Path[s].Run[r]
        H = R.param('buffer_months')
        checked = 0
        for t in range(R.v0(), R.last() + 1):
            if R.is_decision(t) or R.last_decision(t) < 0:
                continue
            tb = R.target_buffer(t)
            assert tb >= R.buffer_on(t, False) - 1e-9 * max(tb, 1.0), (s, t)
            nd = R.run_spec().next_decision(t)
            K = max(0, min(nd - t, R.receipts_months() - H)) if nd >= 0 else 0
            if K:
                cf = R.cf_extended(t, H + K)
                sc = R.stressed_change(t, False)
                br = lambda k: bf.bracket(cf[k:k + H], sc, R.param('buffer_mode'),
                                          R.param('buffer_cap_gains')) - float(cf[:k].sum())
                want = max([br(0), br(K)] + [-float(cf[:k].sum()) for k in range(1, K)] + [0.0])
                assert tb == pytest.approx(want, rel=1e-12, abs=1e-9), (s, t)
                checked += 1
        assert checked >= 5
    if r == 64:
        # the reviewer's round trip: reinvested at month 12, sold for the floor at 13 and 14
        R = m.Path[0].Run[64]
        for t in (13, 14):
            assert float(np.sum(R.plan(t).sell_units)) == 0.0, t


def test_kr_gap_left_in_the_month_row(m):
    """Sixth check: the key-rate risk the rule's overlay left beyond its band (the derivative
    notional limit: USD 2y at month 23 of run 0) is a model output (``Run.kr_gap_left``, in
    the month's row), equal to the plan's diagnostic."""
    for s in (0, F.STRESS_DEC_ID):
        R = m.Path[s].Run[0]
        g = R.kr_gap_left(23)
        assert g == R.decision(23)['plan'].diagnostics['kr_rebalance']['gap_left']
        assert R.month_row(23)['kr_gap_left'] == g
        assert g.get('0:24', 0.0) > 0.0
        assert R.kr_gap_left(22) == {}


def test_limits_by_integer_codes_match_names(m):
    """Fifth review F8: ``limit_breaches`` matched a limit's keys to the contracts' labels, so
    a limit given by integer codes (as the constraint builder reads them: rating BBB = 4) never
    reported.  Run 67 is run 29 with its limits by codes: the same plans and the same
    breaches, labelled by name (rating BBB reaches 28.8% between decisions)."""
    for s in (0, F.STRESS_DEC_ID):
        A, B = m.Path[s].Run[29], m.Path[s].Run[67]
        seen = 0
        for t in range(A.v0(), A.last() + 1):
            assert A.limit_breaches(t) == B.limit_breaches(t), t
            seen += len(A.limit_breaches(t))
            if A.is_decision(t):
                pa, pb = A.decision(t)['plan'], B.decision(t)['plan']
                assert np.array_equal(pa.buy_rows, pb.buy_rows)
                assert np.array_equal(pa.buy_units, pb.buy_units)
                assert np.array_equal(pa.sell_units, pb.sell_units)
        assert seen >= 1
    assert any('rating:BBB' in m.Path[0].Run[67].limit_breaches(t)
               for t in range(12, m.Path[0].Run[67].last() + 1))


@pytest.mark.parametrize('r', [29, 30, 31, 32, 41, 42, 43, 44])
def test_reinvestment_target_is_the_decision_requirement(m, r):
    """Fourth review M2: the monthly reinvestment's target and a decision's requirement are
    one function -- floor + the cash-flow bracket on the book held -- and the target
    reserves, with the month's information, the requirement of every month up to the next
    decision (``reinvest_target='next_decision'``).  (1) At a decision m the forced need is
    exactly floor + bracket on the book held - liquidity.  (2) The target at m - 1 projects
    the requirement at m; the actual requirement differs from that projection only by the
    month's information: the floor, the window's cash flows (the liability valuation close
    when a close falls at m; the receipts expected -- the month's trades and fixings) and the
    stressed change, with R_act - R_proj = dfloor - (dsum cf + dworst) exactly where both
    brackets bind and |R_act - R_proj| <= |dfloor| + |dsum cf| + |dworst| always; without a
    new close the window's flows move by less than 5% of the requirement."""
    from almcore.portfoliolib import buffers as BF
    R = m.Path[0].Run[r]
    H = R.param('buffer_months')
    mode, capg = R.param('buffer_mode'), R.param('buffer_cap_gains')

    def worst(sc):
        return float(BF.value_change(sc, mode).min()) if np.size(sc) else 0.0
    checked = 0
    for t in range(R.v0() + 1, R.last() + 1):
        if not R.is_decision(t):
            continue
        tv = R.decision(t)['plan'].diagnostics['turnover']
        req = R.cash_floor(t) + R.buffer_on(t, False)
        assert tv['forced_need'] == pytest.approx(max(0.0, req - R.liquidity_pre(t)),
                                                  rel=1e-9, abs=1e-6)
        u = t - 1
        if R.is_decision(u) or u < R.v0() or R.param('reinvest_target') != 'next_decision':
            continue
        cf_p = R.cf_extended(u, H + 1)
        sc_p, sc_a = R.stressed_change(u, False), R.stressed_change(t, False)
        b_p = BF.bracket(cf_p[1:H + 1], sc_p, mode, capg)
        b_a = R.buffer_on(t, False)
        r_proj = R.cash_floor(u) + b_p
        r_act = R.cash_floor(t) + b_a
        # the k = 1 term of the target at u is this projection, less the month's flow
        assert R.target_buffer(u) >= b_p - float(cf_p[0]) - 1e-6
        dfloor = R.cash_floor(t) - R.cash_floor(u)
        cf_a = R.buffer_cf(t, False)
        dsum = float(cf_a.sum() - cf_p[1:H + 1].sum())
        dworst = worst(sc_a) - worst(sc_p)
        if b_p > 0 and b_a > 0:
            assert r_act - r_proj == pytest.approx(dfloor - (dsum + dworst), rel=1e-9, abs=1e-6)
        assert abs(r_act - r_proj) <= abs(dfloor) + abs(dsum) + abs(dworst) + 1e-6
        if R.floor_close(u) == R.floor_close(t):     # no new close: receipts and fixings only
            assert abs(dsum) <= 0.05 * max(r_act, 1.0), (t, dsum, r_act)
        checked += 1
    assert checked >= 1 or R.param('reinvest_target') != 'next_decision'
    # the decision no longer raises by selling what the month's reinvestment bought: the LP
    # with monthly reinvestment force-sells as much as without it (run 1)
    if r == 30:
        for s in (0, 1, F.STRESS_DEC_ID):
            a = m.Path[s].Run[30].decision(23)['plan'].diagnostics['turnover']
            b = m.Path[s].Run[1].decision(23)['plan'].diagnostics['turnover']
            assert a['forced_need'] == pytest.approx(b['forced_need'], rel=1e-6, abs=1e-6)


@pytest.mark.parametrize('s', [0, F.STRESS_DEC_ID])
def test_rule_swap_margin_raised_exactly_and_swaps_netted(m, s):
    """Fifth review F1 / F1b, the reviewer's case (run 0, month 23): the rule's margin room is
    the cash above the floor -- the target is max(ladder, floor + buffer) -- so the sale for the
    swaps' margin is their buffer increase, not ladder + buffer (it sold 101,139 for a 6.4k
    need and bought 90,644 of bonds with the excess: the whole 7.30% turnover).  Now: a
    sale for margin is at most the margin the swaps add (with fees) and no bond is bought in
    a decision that sold for margin; and before striking a swap at a key the rule unwinds
    held swaps at that key whose risk runs the other way (no new swap is bought while an
    opposite one at the same key could still be unwound)."""
    R = m.Path[s].Run[0]
    t = 23
    pl = R.decision(t)['plan']
    k = pl.diagnostics['kr_rebalance']
    tv = pl.diagnostics['turnover']
    assert k['mode'] == 'swaps' and k['swap_notional'] > 0
    if k['margin_sales'] > 0:
        assert tv['purchases'] <= 1e-6 * tv['base'], tv['purchases']
    assert k['margin_sales'] <= 15_000.0                     # was 101,139 / 103,674
    assert tv['turnover_share'] < 0.001                       # was 7.30% / 7.69%
    # netting, over every rule decision of the run
    from almcore.mandate import rules as RU
    for u in range(R.v0(), R.last() + 1):
        if not R.is_decision(u):
            continue
        inp = R.Decision[u].inputs()
        p_ = R.decision(u)['plan']
        h, c = inp.held, inp.cand
        if h is None or not h.n:
            continue
        sold = np.zeros(h.n)
        key = {(int(a), int(b)): i for i, (a, b) in enumerate(zip(h.cohort, h.row))}
        for a, b, x in zip(p_.sell_cohort, p_.sell_row, p_.sell_units):
            sold[key[(int(a), int(b))]] += x
        near_h = np.argmin(np.abs(np.maximum(h.last - u, 0)[:, None] - RU.KEY_MONTHS[None, :]), 1)
        for r_, x in zip(p_.buy_rows, p_.buy_units):
            ci = int(np.searchsorted(c.row, r_))
            if c.kind[ci] != 1 or not c.deriv[ci]:
                continue
            j = int(np.argmin(np.abs(RU.KEY_MONTHS - c.tenor[ci])))
            col = int(c.ccy[ci]) * 5 + j
            for i in np.nonzero(h.deriv & (h.kind == 1) & (h.ccy == c.ccy[ci]) & (near_h == j))[0]:
                sgn = 1.0 if h.q[i] >= 0 else -1.0
                opposite = np.sign(-sgn * h.krd[i, col]) == np.sign(c.krd[ci, col]) != 0
                if opposite:
                    assert h.free[i] - sold[i] <= 1e-6 * max(h.free[i], 1.0), (u, r_, i)


def test_rule_unwinds_opposite_swap_before_sizing_sales(m):
    """Fifth review F1b on the hedged fixture position (a 4M USD payer, 20y): with the default
    key-rate band the rule unwinds the payer where its risk runs against the gap -- less
    notional, its stressed margin released -- and does so before the liquidity sales are
    sized, so it neither sells for the buffer the unwind removes nor leaves that cash idle
    (sized after the sales, the first version held 1.21M of cash against floor + buffer of
    99k).  Runs 27 / 28 keep the payer (no key-rate band) as buffer devices."""
    from almcore.portfoliolib import StrategySpec, strategy as pfs
    R = m.Path[0].Run[27]
    inp = R.Decision[11].inputs()
    keep = tuple((k, v) for k, v in R.strategy().params.items()
                 if (k in pfs.MANDATE_KEYS or k in ('sale_mode', 'rebalance', 'buffer_use'))
                 and k != 'kr_tol_rel')
    pl = pfs.make(StrategySpec('rule', keep), m.Strategy.defaults).decide(inp)
    k = pl.diagnostics['kr_rebalance']
    h = inp.held
    payer = int(np.argmax(np.where(h.deriv, np.abs(h.q) * h.notional, 0.0)))
    assert k['swap_unwound'] >= 0.5 * abs(h.q[payer]) * h.notional[payer]
    hq, cq = dec.post_units(inp, pl)
    liq = float((np.asarray(inp.cash, float) + np.asarray(pl.cash_delta, float)) @ inp.fx)
    need = float(inp.floor) + dec.post_buffer(inp, hq, cq)
    assert pl.diagnostics.get('floor_gap', 0.0) <= 1e-6
    assert need <= liq <= need + 0.10 * R.value_pre(11), (liq, need)


@pytest.mark.parametrize('s', [0, 1, F.STRESS_DEC_ID, F.STRESS_MID_ID])
def test_lp_plan_independent_of_solver_noise(m, s):
    """Sixth check: plans must not depend on noise below the solver's tolerance.  The
    perturbation tie-break (1e-6 a unit) sat at HiGHS's tolerance, so among plans it could not
    tell apart its pivoting picked one (W1 run 11 moved with HiGHS's seed and between
    machines).  The lexicographic pass (``solve.lex_pass``) orders the optimal face by stable
    keys: every LP decision of runs 1, 30, 62, 25 and 10 (their decisions at a 70% operating
    cash, or with no BBB eligible, are relaxed), on all four paths, gives the same plan under
    HiGHS seeds 0, 7 and 13 and with every input column scaled by 1 + 1e-12 N(0, 1) (two
    draws); the objective it gives up is below 1e-6 of the base.  A relaxed decision is solved
    in phases, each over the previous phase's optimal face (eighth check m-2: phase 2 capped
    the relaxation at its solved value, whose noise moved 12 of 16 relaxed plans by up to
    4e-3 units): the same positions, units within 1e-5 (measured: 1.4e-6).  (Seventh check
    m11: run 2, listed before, is a rule run; eighth check m-2: paths 1 and 9004 and run 10
    added.)"""
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'bench'))
    import tiebreak as TB
    seen = relaxed = 0
    try:
        for r in (1, 30, 62, 25, 10):
            R = m.Path[s].Run[r]
            for t in range(R.v0(), R.last() + 1):
                if not R.is_decision(t) or R.decision(t)['plan'].method == 'rule':
                    continue
                inp, params = R.Decision[t].inputs(), dict(R.strategy().params)
                pl, _, z, base = TB._solve(inp, params, 0, {})
                k = TB._plan_key(pl)
                rel = pl.status == 'relaxed'

                def same(q):
                    if not rel:
                        return TB._same(k, TB._plan_key(q))
                    b = TB._plan_key(q)
                    return all(set(x) == set(y) and all(abs(x[i] - y[i]) <= 1e-5 + 1e-6 * abs(x[i])
                                                        for i in x) for x, y in zip(k, b))
                for sd in (7, 13):
                    assert same(TB._solve(inp, params, sd, {})[0]), (r, t, sd)
                for draw in (1, 2):
                    assert same(TB._solve(TB._perturb(inp, 1e-12, draw), params, 0, {})[0]), \
                        (r, t, draw)
                seen += 1
                if pl.status == 'relaxed':
                    relaxed += 1
                    continue
                _, _, z0, _ = TB._solve(inp, params, 0, {'tiebreak_lex': False})
                assert z - z0 <= 1e-6 * base, (r, t, z - z0)
                assert pl.diagnostics['lex']['status'] == 'Optimal'
    finally:
        TB.LPM.DEFAULT_OPTIONS['random_seed'] = 0
    assert seen >= 8 and relaxed >= 1


def test_lp_warm_plan_within_value_bound_of_cold(m):
    """Seventh check m5: a decision solved warm (the model's column-generation session, from
    the previous decision's basis) and cold (a one-shot solve) both end on the keyed optimum,
    but at a near-degenerate vertex the solver's primal tolerance (1e-9) leaves the units a
    hair apart -- run 16 month 23 by up to 1e-3 units of a 2,513-unit position, with no pass
    iteration in either.  The bound: the units' difference, valued at their price, is at most
    1e-9 of the decision's base on runs 1, 16 and 62 (paths 0, 1, 9003, 9004); 'exact'
    reproducibility (run 18: every decision cold) gives the cold plan itself."""
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'bench'))
    import tiebreak as TB
    worst = 0.0
    for r in (1, 16, 62, 18):
        for s in (0, 1, F.STRESS_DEC_ID, F.STRESS_MID_ID):
            R = m.Path[s].Run[r]
            for t in range(R.v0(), R.last() + 1):
                if not R.is_decision(t) or R.decision(t)['plan'].method == 'rule':
                    continue
                inp, params = R.Decision[t].inputs(), dict(R.strategy().params)
                cold, _, _, base = TB._solve(inp, params, 0, {})
                a, b = TB._plan_key(R.decision(t)['plan']), TB._plan_key(cold)
                if r == 18:
                    assert TB._same(a, b), (s, r, t)
                    continue
                c, h = inp.cand, inp.held
                hix = {(int(x), int(y)): i for i, (x, y) in enumerate(zip(h.cohort, h.row))}
                dv = sum(abs(a[0].get(k, 0.0) - b[0].get(k, 0.0))
                         * abs(float(c.v[int(np.searchsorted(c.row, k))]))
                         for k in set(a[0]) | set(b[0]))
                dv += sum(abs(a[1].get(k, 0.0) - b[1].get(k, 0.0)) * abs(float(h.v[hix[k]]))
                          for k in set(a[1]) | set(b[1]))
                worst = max(worst, dv / base)
                assert dv <= 1e-9 * base, (s, r, t, dv, base)
    assert worst > 0.0


def test_every_lp_name_resolves_with_opening_derivatives(m):
    """Eighth check m-1: a held derivative's sale group is keyed by its origin cohort and row;
    an opening-book derivative has a negative origin cohort, and the key (DERIV0 + (cohort <<
    24) + row) fell below DERIV0 and decoded as a bond group: naming the column raised
    IndexError (``Model.to_lp``, the explanation of an unbounded decision).  The cohort is now
    offset inside the key: every column and row of decision (path 0, run 21, month 11) -- 16 of
    its sellable derivatives come from the opening book -- has a name, and ``to_lp`` writes."""
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'bench'))
    import tiebreak as TB
    R = m.Path[0].Run[21]
    inp, params = R.Decision[11].inputs(), dict(R.strategy().params)
    assert (np.asarray(inp.held.cohort)[np.asarray(inp.held.deriv, bool)] < 0).any()
    pl = TB._solve(inp, params, 0, {})[0]
    mm, _, _, sol = pl.diagnostics['_model']
    names = [sol.lp.col_name(j) for j in range(sol.lp.ncol)]
    assert any(n_.startswith('sell[deriv c-') for n_ in names), names[:5]
    for i in range(sol.lp.nrow):
        sol.lp.row_name(i)
    assert len(mm.to_lp()) > 0


def _swap_directions(R, t):
    """{(currency, key): directions} of the swaps a rule decision unwound (the held position's
    own risk direction at its key) and bought (the bought position's), as the plan sold and
    bought them."""
    from almcore.mandate import rules as RU
    inp, pl = R.Decision[t].inputs(), R.decision(t)['plan']
    h, c = inp.held, inp.cand
    unw, bou = {}, {}
    if h is not None and h.n:
        key = {(int(a), int(b)): i for i, (a, b) in enumerate(zip(h.cohort, h.row))}
        for a, b, u in zip(pl.sell_cohort, pl.sell_row, pl.sell_units):
            i = key[(int(a), int(b))]
            if h.deriv[i] and h.kind[i] == 1 and u > 1e-9:
                j = int(np.argmin(np.abs(RU.KEY_MONTHS - max(h.last[i] - t, 0))))
                col = int(h.ccy[i]) * 5 + j
                unw.setdefault(col, set()).add(np.sign(h.q[i] * h.kr[i, col]))
    for r_, u in zip(pl.buy_rows, pl.buy_units):
        ci = int(np.searchsorted(c.row, r_))
        if c.deriv[ci] and c.kind[ci] == 1 and u > 1e-9:
            j = int(np.argmin(np.abs(RU.KEY_MONTHS - c.tenor[ci])))
            col = int(c.ccy[ci]) * 5 + j
            bou.setdefault(col, set()).add(np.sign(u * c.kr[ci, col]))
    return unw, bou


def test_rule_overlay_one_direction_per_key_and_margin_sized_on_the_plan(m):
    """Sixth check m1 / m2, over every rule decision of the fixture (paths 0, 1, 9003, 9004):
    (m1) at no (currency, key) does a decision unwind a held swap and buy a new one with the
    same risk (it re-struck what it had just unwound: 93 decisions, run 15 month 23 USD 2y
    291,454 unwound and 90,296 re-struck), nor buy swaps in both directions (43 decisions;
    run 0 month 11 EUR 2y 30,735 against 988) -- the overlay nets against its own trades at
    the key, one direction per decision; (m2) where it sold for margin, the cash left above
    the requirement is at most 1e-6 of the base (it was 3,365 of 7,525 sold, the margin
    sized on the first swaps alone), and no decision sells for margin after buying (run 15
    month 23 bought 152k, then sold 8,171)."""
    specs = F.specs()
    runs = [r for r, sp in sorted(specs.items()) if sp.strategy.kind == 'rule']
    seen = sold = 0
    for s in (0, 1, F.STRESS_DEC_ID, F.STRESS_MID_ID):
        for r in runs:
            R = m.Path[s].Run[r]
            for t in range(R.v0(), R.last() + 1):
                if not R.is_decision(t) or R.decision(t)['plan'].method != 'rule':
                    continue
                seen += 1
                unw, bou = _swap_directions(R, t)
                for col, ds in unw.items():
                    assert not (ds & bou.get(col, set())), (s, r, t, col)
                for col, ds in bou.items():
                    assert len(ds) == 1, (s, r, t, col)
                d = R.decision(t)['plan'].diagnostics
                k, tv = d.get('kr_rebalance', {}), d['turnover']
                if k.get('margin_sales', 0.0) > 0:
                    sold += 1
                    assert k['margin_excess'] <= 1e-6 * tv['base'], (s, r, t, k['margin_excess'])
                    assert tv['purchases'] <= 1e-6 * tv['base'], (s, r, t)
                    # measured independently of the rule (seventh check m9): the liquidity the
                    # model carries after the decision above the floor and the post-trade
                    # buffer is within the rule's safety factors (1e-4 of floor + buffer, in
                    # ``targets`` / ``room``) -- not the cash of a sale beyond the margin
                    req = float(R.cash_floor(t)) + float(R.buffer_after(t))
                    idle = float(R.liquidity_after_decision(t)) - req
                    assert idle <= 2e-4 * req + 1e-6 * tv['base'], (s, r, t, idle, req)
    assert seen >= 200 and sold >= 10


# the gap the rule left beyond the band at month 11 at a50f502 (before the sixth check's
# margin sizing; bench/rule_gaps.py, results/seventh_check/gaps_a50f502.jsonl)
GAP_A50F502 = {(0, 15): 57650.7, (0, 24): 667167.0, (0, 38): 159.0, (1, 15): 63122.7,
               (1, 24): 655962.5, (1, 38): 157.8}


def test_rule_closes_key_rate_gaps_before_buying(m):
    """Seventh check M1: the purchases spent the margin room, the bonds they bought moved the
    key rates, and the overlay that followed had its swaps capped to nothing for want of a few
    units of margin -- run 15 month 11 left 2.3M of key-rate gap (a50f502: 58k).  Now the
    margin of that overlay is held back from the purchases (``hold_back``: this decision's own
    purchases undone, no sale).  Over every rule decision of the fixture (paths 0, 1, 9003,
    9004): no key-rate gap is left for the margin room while the decision keeps bond
    purchases; a gap left otherwise has a cause the overlay cannot pass (the ladder, the
    derivative notional limit, no swap at the key); and at month 11 of runs 15 / 24 / 38 (same
    inputs as at a50f502) the gap not explained by the ladder or the notional limit is at most
    a50f502's."""
    specs = F.specs()
    runs = [r for r, sp in sorted(specs.items()) if sp.strategy.kind == 'rule']
    seen = 0
    for s in (0, 1, F.STRESS_DEC_ID, F.STRESS_MID_ID):
        for r in runs:
            R = m.Path[s].Run[r]
            for t in range(R.v0(), R.last() + 1):
                if not R.is_decision(t) or R.decision(t)['plan'].method != 'rule':
                    continue
                seen += 1
                k = R.decision(t)['plan'].diagnostics['kr_rebalance']
                gl, why = k['gap_left'], k['gap_cause']
                assert set(gl) == set(why), (s, r, t)
                # every gap has a cause (eighth check m-4: 13 keys of run 13 were 'other'),
                # and the hold-back converged before its safety cap
                assert 'other' not in why.values(), (s, r, t, why)
                assert not k['hold_back_capped'], (s, r, t)
                if 'margin room' in why.values():
                    assert k['bond_purchases_kept'] <= 1e-9, (s, r, t, why, k['bond_purchases_kept'])
                assert R.kr_gap_left(t) == gl
                if t == 11 and r in (15, 24, 38):
                    free = sum(v for key, v in gl.items() if why[key] not in ('ladder', 'notional'))
                    ref = GAP_A50F502[1 if s == 1 else 0, r]   # 9003 / 9004 share 0 to 11
                    assert free <= ref + 1.0, (s, r, free, ref, gl, why)
    assert seen >= 200


def test_buffer_no_lookahead(m):
    """Owner's buffer, test (iv): paths 0 and 9001 share the history up to the jump (month 29),
    so the buffers at the decisions of 11 and 23 are bit-identical although the window of 23
    spans the jump (expectations as of the node; the stress at the node)."""
    for r in (0, 29, 33):
        for t in (11, 23):
            assert m.Path[0].Run[r].buffer(t) == m.Path[9001].Run[r].buffer(t)
            assert np.array_equal(m.Path[0].Run[r].buffer_cf(t, False),
                                  m.Path[9001].Run[r].buffer_cf(t, False))


def test_buffer_policies(m):
    """Net (default) <= gross; the linear estimate times a multiplier is a setting."""
    t = 11
    net = m.Path[0].Run[6].buffer(t)
    gross = m.Path[0].Run[7].buffer(t)
    lin = m.Path[0].Run[8].buffer(t)
    assert 0 <= net <= gross and gross > 0 and lin > 0 and m.Path[0].Run[5].buffer(t) == 0.0
    st = m.Path[0].Run[6].stress_dmtm(t)
    assert st.shape == (2, m.Path.NS)


def test_collateral_position_vector(m):
    """Collateral is held per netting set in its CSA's currency, equal to the derivative MTM
    of that netting set recomputed here from the books (units x package ratio x derivative leg
    value x FX), not from the model's MTM Cells."""
    R = m.Path[0].Run[0]
    t = 12
    c = R.coll(t)
    f = m.Path[0].fxv(t)
    ccy = R.csa_ccy()
    mtm = np.zeros(m.Path.NS)
    for d, q in R.qty(t).items():
        b = R.cohort(d)
        bk = b.book
        if bk.kind != 'legs':
            continue
        lv = R.val(d, t).lv
        for p in np.nonzero(q)[0]:
            for e in range(bk.pk_lo[p], bk.pk_lo[p + 1]):
                l = bk.pk_leg[e]
                if bk.lg_deriv[l]:
                    mtm[b.pk_netting[p]] += q[p] * bk.pk_ratio[e] * lv[l] * f[b.lg_ccy[l]]
    assert np.count_nonzero(mtm) >= 2
    for n in range(m.Path.NS):
        assert c[n, ccy[n]] * f[ccy[n]] == pytest.approx(mtm[n], rel=1e-12, abs=1e-6)
        assert np.all(np.delete(c[n], ccy[n]) == 0.0)


# ------------------------------------------------------------------ 9. generic mechanisms

def test_haircuts_in_the_run(m):
    """Run 13: 10% of BBB receipts are not received; sale proceeds lose 2% within 12 months of
    purchase and 5% on BBB; identities and replay still close."""
    R, R0 = m.Path[0].Run[13], m.Path[0].Run[0]
    assert sum(R.receipts_detail(t)[1][0] for t in range(T)) > 0
    got, lost = R.receipts_detail(5)
    q = R.qty(4)[0]
    b = R.cohort(0)
    hc = R.haircut_rates(0, 0, 'receipts')
    assert np.all(hc[[i for i, c in enumerate(b.contracts) if c.get('rating') == 'BBB']] == 0.10)
    gross = R.pf.receipts_ccy(b, R.cohort_R(0), q, 5, 2)[0]
    assert np.allclose(got + lost, gross)
    hl = sum(float(R.trades(t)['haircut'] @ R.P.fxv(t)) for t in range(T))
    assert hl > 0
    bal = _bal(rows(m, 13))
    assert max(max(abs(v) for v in x['id_cash']) for x in rows(m, 13)) < 1e-9 * bal


def test_eligibility_both_strategies(m):
    """Runs 9 (rule) and 10 (mandate) exclude BBB from the candidates: none is ever bought."""
    for r in (9, 10):
        R = m.Path[0].Run[r]
        for d in R.qty(T - 1):
            if 0 < d < R.mh.FLOW_BASE:
                assert all(c.get('rating') != 'BBB' for c in R.cohort(d).contracts)
    bought = [c.get('rating') for d in m.Path[0].Run[0].qty(T - 1) if 0 < d < 10**5
              for c in m.Path[0].Run[0].cohort(d).contracts]
    assert bought                    # the unrestricted rule does buy


def test_liability_discount_role_setting(m):
    assert m.Scenarios.liab_disc_role == 'USD.OIS'
    assert m.Scenarios.liab_curve() == m.Scenarios.set_info().role_index['USD.OIS']


# ------------------------------------------------------------------ 10. strategy

def _after_plan(D, pl):
    """Liquidity after a decision's plan (cash by currency at fx) and its buffer, computed
    here on the post-plan positions: the cash-flow bracket (default; window + per-unit window
    cash flows + the worst named stress, net), the stressed buffer alone without a window, the
    inputs' fixed buffer without either."""
    inp = D.inputs()
    liq = float((inp.cash + pl.cash_delta) @ inp.fx)
    h, c = inp.held, inp.cand
    q = h.q.copy()
    pos = {(int(a), int(b)): i for i, (a, b) in enumerate(zip(h.cohort, h.row))}
    for a, b, d in zip(pl.sell_cohort, pl.sell_row, pl.sell_dq):
        q[pos[(int(a), int(b))]] += d
    u = np.zeros(c.n)
    np.add.at(u, np.searchsorted(c.row, pl.buy_rows), pl.buy_units)
    S = h.dvd.shape[1]
    worst = min((q @ h.dvd[:, k] + u @ c.dvd[:, k] for k in range(S)), default=0.0)   # net
    if inp.window is not None:       # the cash-flow bracket of the post-plan book
        cf = inp.window + q @ h.wcf + u @ c.wcf
        return inp, liq, max(0.0, -(cf + worst))
    if S == 0:                       # no stress columns: the fixed buffer of the inputs
        return inp, liq, float(inp.buffer)
    return inp, liq, max(0.0, -worst)


@pytest.mark.parametrize('base,high', [(0, 24), (1, 25)])
def test_operating_cash_changes_the_plan(m, base, high):
    """Finding 6: ``operating_cash`` sets the decision's floor (max(min_cash, share x the
    total portfolio, cash included; excluding the buffer), and both strategies honour it.  At
    70% (runs 24 rule, 25 mandate; the T = 36 book is cash-rich; 80-90% of a total that includes
    the cash plus the buffer would exceed the portfolio at 23) the floor binds: the plans differ
    from the 2% default (runs 0, 1) and leave liquidity >= floor + the buffer, and the funding
    month before the decision kept its own floor (one floor, its base that month's total)."""
    for t in (11, 23):
        a, b = m.Path[0].Run[base].plan(t), m.Path[0].Run[high].plan(t)
        assert not (np.array_equal(a.buy_rows, b.buy_rows) and np.allclose(a.buy_units, b.buy_units)
                    and np.isclose(a.sell_units.sum(), b.sell_units.sum()))
        R = m.Path[0].Run[high]
        inp, liq, buf = _after_plan(R.Decision[t], b)
        assert inp.floor == pytest.approx(0.70 * R.value_pre(t))
        f = m.Path[0].fxv
        assert float(R.cash(t - 1) @ f(t - 1)) >= R.cash_floor(t - 1) * (1 - 1e-9)
        assert liq >= inp.floor + buf - 1e-5 * (inp.floor + buf) - 1.0   # the funding tolerance
        assert b.diagnostics['floor_gap'] == 0.0
        ia = m.Path[0].Run[base].Decision[t].inputs()      # the default run (2%), its own floor
        assert ia.floor == pytest.approx(0.02 * m.Path[0].Run[base].value_pre(t))
        assert ia.floor < inp.floor


def _idle(inp, pl, ladder_buffer=0.10):
    """Liquidity after the plan above what the mandate needs: floor + post-plan buffer, and
    the cash the liquidity ladder still needs (1.1 x outflows less the receipts of the
    post-plan positions within the bucket), reporting."""
    from almcore.portfoliolib import decision as dec
    chk = dec.liquidity_after(inp, pl)
    hq, cq = dec.post_units(inp, pl)
    lad = hq @ inp.held.lad[:, :, 0] + cq @ inp.cand.lad[:, :, 0]
    ladder = float(np.maximum((1 + ladder_buffer) * inp.liab_lad[:, 0] - lad, 0.0) @ inp.fx)
    return chk['liquidity'] - max(chk['required'], ladder)


def test_lp_reinvests_idle_cash(m):
    """Question 1: the mandate charges liquidity kept after the plan (``cash_drag``, default
    0.005), so the LP reinvests what floor, buffer and ladder do not need even when nothing
    else rewards buying (``carry_weight`` 0, where trading costs alone would leave the cash
    idle): with the turnover limit out of the way the idle cash after the LP's plan is nil at
    both decisions of the T = 36 run, and is not without the term at the first (the second
    finds no idle cash: the first invested it).  In the run itself
    (turnover 25% binding) the LP never leaves more idle cash than it found."""
    from almcore.portfoliolib import StrategySpec, strategy as pfs
    R = m.Path[0].Run[1]
    assert R.strategy().params['cash_drag'] == 0.005
    for t in (11, 23):
        inp = R.Decision[t].inputs()
        base = float(inp.held.q @ inp.held.v + inp.cash @ inp.fx)
        idle = {}
        for drag in (0.0, 0.005):
            s = pfs.make(StrategySpec('mandate', (('cash_drag', drag), ('turnover_max', 10.0),
                                                  ('carry_weight', 0.0))),
                         m.Strategy.defaults)
            idle[drag] = _idle(inp, s.decide(inp))
        assert abs(idle[0.005]) <= 1e-5 * base       # ladder at fx, liquidity at the sweep rate
        if t == 11:      # cash arrives idle at the first decision only (23: invested at 11)
            assert idle[0.0] > 0.02 * base
        from types import SimpleNamespace
        z, zi = np.zeros(0), np.zeros(0, np.int64)
        nothing = SimpleNamespace(cash_delta=np.zeros(len(inp.fx)), sell_units=z, sell_dq=z,
                                  sell_cohort=zi, sell_row=zi, buy_rows=zi, buy_units=z)
        assert _idle(inp, R.plan(t)) <= max(_idle(inp, nothing), 0.0) + 1e-5 * base


def test_strategy_registered_by_a_framework(m):
    """Finding 8: a framework registers its own strategy kind with the model
    (``build_model(strategies=...)`` -> ``Strategy.registry``, the runs' ``pfs``) without
    changing a module global.  Run 26 uses the Bermuda layer's kind 'llsba' (the core's rule,
    sale mode from the LLSBA code 'P'): its plans are those of the pro-rata rule (run 12)."""
    from almcore.portfoliolib import StrategySpec, strategy as pfs
    from frameworks import bermuda_sba
    assert 'llsba' in m.Strategy.registry.kinds and 'llsba' not in pfs.IMPLEMENTATIONS
    R22, R12 = m.Path[0].Run[26], m.Path[0].Run[12]
    assert isinstance(R22.strategy(), bermuda_sba.LLSBAStrategy)
    assert R22.strategy().params['sale_mode'] == 'pro_rata'
    for t in (11, 23):
        a, b = R22.plan(t), R12.plan(t)
        assert np.array_equal(a.sell_row, b.sell_row) and np.allclose(a.sell_units, b.sell_units)
    with pytest.raises(ValueError):
        pfs.make(StrategySpec('llsba'), m.Strategy.defaults)        # not a core kind
    reg = pfs.Registry({'other': bermuda_sba.LLSBAStrategy})
    assert set(reg.kinds) == set(pfs.IMPLEMENTATIONS) | {'other'}


def test_strategy_interface_plans(m):
    """One interface: rule and mandate both return a TradePlan at decisions; the funding rule
    returns one in other months; per-unit sells and pro-rata funding are settings."""
    for r, method in ((0, 'rule'), (1, 'lp'), (11, 'lp'), (12, 'rule')):
        pl = m.Path[0].Run[r].plan(11)
        assert type(pl).__name__ == 'TradePlan' and pl.method == method
    assert m.Path[0].Run[11].strategy().params['sell_granularity'] == 'unit'


# ------------------------------------------------------------------ 13. verification

@pytest.mark.parametrize('r', [0, 1, 3, 13, 15, 29, 30, 31, 68, 69, 70])
def test_identities(m, r):
    rs = rows(m, r)
    bal = _bal(rs)
    # every month's cash, its identity, units finite (ninth check M2: a NaN plan left cash NaN
    # to the end of the run, and the identities' max() did not see it)
    for x in rs:
        assert np.all(np.isfinite(np.asarray(x['cash'], float))), (r, x)
        assert np.all(np.isfinite(np.asarray(x['id_cash'], float))), (r, x)
        assert math.isfinite(x['id_units']), (r, x)
    assert max(max(abs(v) for v in x['id_cash']) for x in rs) < 1e-9 * bal
    assert max(abs(x['id_value']) for x in rs if not math.isnan(x['id_value'])) < 1e-9 * bal
    assert max(x['id_units'] for x in rs) < 1e-9
    assert abs(m.Path[0].Run[r].id_opening()) < 1e-9 * bal


@pytest.mark.parametrize('r', [0, 5, 15])
def test_opening_net_value_is_stated(m, r):
    """Review finding 2: the net opening value (positions + cash - collateral owed) equals the
    stated amount -- the collateral's cash is held with it.  Run 0 (Scaled: ratio x liability
    value), 5 (explicit Position with a payer swap, collateral not stated), 15 (Position with
    supplied rows, encumbrance, two currencies).  On 30e0f88 Scaled opened at target - MTM."""
    R = m.Path[0].Run[r]
    st = R.opening()['stated']
    assert abs(R.value(R.v0() - 1) - st) < 1e-9 * abs(st)
    if r == 0:
        assert st == pytest.approx(1.05 * m.Path[0].liab_value(-1), rel=1e-12)
    # collateral held is matched by its cash: positions + free cash = net value
    o = R.opening()
    mv = R.mv(R.v0() - 1)[0]
    assert float(o['cash'] @ m.Path[0].fxv(R.v0() - 1)) + mv == pytest.approx(st, rel=1e-12)


@pytest.mark.parametrize('s,r', [(0, r) for r in (0, 1, 3, 5, 13, 14, 15, 21, 29, 30, 31)]
                         + [(0, 43), (0, 44)]
                         + [(9001, 1), (9001, 27), (9001, 30), (F.FWD, 0), (F.FWD, 1)]
                         + [(0, 68), (9001, 68), (0, 69), (0, 70), (9001, 70)])
def test_replay_exact(m, s, r):
    """The independent replay rebuilds cash, units and collateral from the trade log and
    the market and agrees with the model EVERY month (second review N6: not only the closing
    state), on path 0, the stress path 9001 (large margin calls) and a forward view."""
    from model import replay
    out = replay.replay(replay.trade_log(m.Path[s].Run[r]))
    R = m.Path[s].Run[r]
    assert out['months_checked'] == R.last() - R.v0() + 1
    assert out['monthly_cash_rel'] < 1e-12 and out['monthly_units_abs'] < 1e-9
    assert out['monthly_coll_rel'] < 1e-12
    assert out['cash_rel'] < 1e-12 and out['units_abs'] < 1e-9 and out['coll_rel'] < 1e-12
    # the opening as stated, no short cash instrument, no sale beyond the free units
    assert out['open_rel'] < 1e-12
    assert out['short_min'] >= -1e-9 and out['oversold_max'] <= 1e-9


def test_no_lookahead_on_stress_path(m):
    """Every month closing before the jump is bit-identical on the stress path and path 0."""
    t = _stress_month(m, 9001)
    a, b = m.Path[0].Run[0], m.Path[9001].Run[0]
    for u in range(t):
        assert np.array_equal(a.cash(u), b.cash(u))
        assert a.value(u) == b.value(u)
    assert not np.array_equal(a.cash(t + 1), b.cash(t + 1))


@pytest.mark.parametrize('r', [15, 16])
def test_no_lookahead_on_supplied_rows(m, r):
    """Review finding 7: rows of a path-dependent supplier (prepayment depends on the realised
    rate, ``cpr_beta`` = 4) hand over expected receipts and values as of each node; a decision
    never reads realised receipts ahead.  Paths 0 and 9001 share the history up to the jump:
    every month closing before it is bit-identical for a run holding supplied rows (15) and
    one buying them (16), and so is everything the supplier hands over at those nodes -- while
    its realised receipts after the jump differ (the dependence is real)."""
    t = _stress_month(m, 9001)
    a, b = m.Path[0].Run[r], m.Path[9001].Run[r]
    for u in range(t):
        assert np.array_equal(a.cash(u), b.cash(u))
        assert a.value(u) == b.value(u)
    fa, fb = m.Path[0].Supplier.flowbook(-1), m.Path[9001].Supplier.flowbook(-1)
    for node in range(1, t + 1):
        assert np.array_equal(fa.V[:, node], fb.V[:, node])
        if not np.isnan(fa.E[:, node, node:]).any():
            assert np.array_equal(fa.E[:, node], fb.E[:, node])
    assert not np.array_equal(fa.R[:, t + 1:], fb.R[:, t + 1:])


def test_flow_candidates_bought(m):
    """Item 12: rows of the Cell-modelled supplier offered as candidates are bought like any
    candidate (run 16: only the supplied tranches and derivatives are eligible); they become a
    flow cohort whose receipts reach cash, and the replay still closes."""
    from model import replay
    R = m.Path[0].Run[16]
    got = [t for t in (11, 23) if R.decision(t)['flow_book']]
    assert got
    t = got[0]
    d = R.mh.FLOW_BASE + t + 1
    assert R.cohort(d).book.kind == 'flows' and d in R.qty(t)
    assert any(R.receipts_detail(u)[0][0] != 0 for u in range(t + 1, T))
    out = replay.replay(replay.trade_log(R))
    assert out['cash_rel'] < 1e-12 and out['units_abs'] < 1e-9


def test_projection_on_prescribed_paths(m):
    """Framework calls 1 + 2: the nine SBA paths registered by the framework layer (data on
    the core's generic shifted-set mechanism) are ordinary path ids; the same run projects on
    them.  Rates up (path c_up) lowers the liability value against the base path."""
    base, up = F.SBA_FIRST, F.SBA_FIRST + 2
    assert m.Path[up].Liabilities.value(11, -1) < m.Path[base].Liabilities.value(11, -1)
    rs = rows(m, 0, up)
    bal = _bal(rs)
    assert max(max(abs(v) for v in x['id_cash']) for x in rs) < 1e-9 * bal
    assert not np.array_equal(m.Path[up].Run[0].cash(T - 1), m.Path[base].Run[0].cash(T - 1))


def test_optimiser_selection_policy(m):
    """Owner, 2026-12-02, through X-OPT4's predicate interface: ``use_optimiser`` is a preset
    -- 'optimiser' (run 1, kind 'mandate'), 'rule' (run 0, kind 'rule'), 'first_of_trial'
    (run 17) -- or a predicate (trial, k, as_of) -> bool (run 19: the rule first, the optimiser
    after); the model supplies ``trial`` (the run id) and ``k`` (the decision's index).  Every
    decision returns a TradePlan.  Reproducibility 'exact' (run 18: every decision solved cold)
    and 'fast' (run 1: the second decision warm from the first) give the same plans to ~1e-8."""
    methods = lambda r: [m.Path[0].Run[r].plan(t).method for t in (11, 23)]
    assert methods(17) == ['lp', 'rule'] and methods(19) == ['rule', 'lp']
    assert methods(1) == ['lp', 'lp'] and methods(0) == ['rule', 'rule']
    R = m.Path[0].Run[19]
    assert (R.trial_id(), R.decision_index(11), R.decision_index(23)) == (19, 0, 1)
    assert R.decision(23)['plan'].diagnostics['k'] == 1
    for t in (11, 23):
        a, b = m.Path[0].Run[1].plan(t), m.Path[0].Run[18].plan(t)
        assert np.array_equal(a.buy_rows, b.buy_rows)
        assert np.allclose(a.buy_units, b.buy_units, rtol=1e-8, atol=1e-6)
        # second review N6: sells and FX too
        ka = sorted(zip(a.sell_cohort, a.sell_row, a.sell_units))
        kb = sorted(zip(b.sell_cohort, b.sell_row, b.sell_units))
        assert [x[:2] for x in ka] == [x[:2] for x in kb]
        assert np.allclose([x[2] for x in ka], [x[2] for x in kb], rtol=1e-8, atol=1e-6)
        assert np.array_equal(a.fx_from, b.fx_from) and np.array_equal(a.fx_to, b.fx_to)
        assert np.allclose(a.fx_amount, b.fx_amount, rtol=1e-8, atol=1e-6)
    s = m.Path[0].Run[1].strategy()
    assert s.decisions(m.Universe.codes).loop.decider.mode == "warm"
    assert m.Path[0].Run[18].strategy().decisions(m.Universe.codes).loop.decider.mode == "cold"
    from almcore.portfoliolib import StrategySpec, strategy as pfs
    for bad in (('use_optimiser', 'sometimes'), ('reproducibility', 'quick')):
        with pytest.raises(ValueError):
            pfs.make(StrategySpec("mandate", (bad,)), m.Strategy.defaults).decisions(m.Universe.codes)


def test_owner_reinvestment_defaults(m):
    """Owner (2026-12-03): the monthly reinvestment's source defaults to 'hybrid' (the
    decision's purchases first, the SAA representatives for the rest), its target to
    'next_decision'; the fixture's runs measured with 'saa' keep it explicitly."""
    d = dict(m.Strategy.defaults)
    assert d['reinvest_source'] == 'hybrid' and d['reinvest_target'] == 'next_decision'
    assert m.Path[0].Run[62].param('reinvest_source') == 'saa'
    assert m.Path[0].Run[66].param('reinvest_source') == 'hybrid'


def test_strategy_written_outside_the_core(m):
    """Eighth check (owner: a prototype flexible enough for other strategies): the example in
    tests/example_strategy.py -- 30 lines, a subclass of ``Strategy`` returning
    ``plan_from_units(inputs, buy, sell)`` -- runs through the model like the core's: it
    trades at its decisions (buys equally over the eligible pool), the model holds floor +
    buffer after it (its funding rule tops up what the plan leaves short: ``floor_gap``), and
    its identities and replay hold (``test_identities[68]``, ``test_replay_exact[0-68]``)."""
    for s in (0, 1, F.STRESS_DEC_ID):
        R = m.Path[s].Run[68]
        bought = 0
        for t in range(R.v0(), R.last() + 1):
            R.cash(t)
            if R.is_decision(t):
                pl = R.decision(t)['plan']
                assert pl.method == 'equal_weight'
                bought += len(pl.buy_rows)
                assert R.floor_gap(t) <= 1e-6 * max(abs(R.value_pre(t)), 1.0), (s, t)
        assert bought > 0, s


def test_user_strategy_derivative_bid_offer_charged_once(m):
    """Ninth check M1: a purchase's derivative part is struck off-mid and its bid-offer posted
    through the margin on the day-one value (the model's entry cost); the fee in ``cost`` is the
    cash part's bid-offer alone -- ``plan_from_units`` charged the whole bid-offer, the
    derivative's twice (reviewer: 1,081.72 for 960.21).  Run 70 (barbell + par swaps): at every
    decision the model's cost equals sum(units x cost_cash) + the entry cost, the purchases
    include swaps, and the entry cost is their bid-offer."""
    for s in (0, 1):
        R = m.Path[s].Run[70]
        swaps = 0
        for t in range(R.v0(), R.last() + 1):
            R.cash(t)
            if not R.is_decision(t):
                continue
            inp = R.Decision[t].inputs()
            c, pl = inp.cand, R.decision(t)['plan']
            pos = np.searchsorted(c.row, pl.buy_rows)
            bu = np.asarray(pl.buy_units, float)
            fee = float((bu * c.cost_cash[pos] / inp.fx[c.ccy[pos]]) @ inp.fx[c.ccy[pos]])
            der = float(bu @ c.cost_deriv[pos])
            tr = R.trades(t)
            swaps += int((c.deriv[pos] & (c.kind[pos] == 1)).sum())
            assert float(np.asarray(pl.cost) @ inp.fx) == pytest.approx(fee, rel=1e-12, abs=1e-9)
            # the helper's own cost agrees with the core's (no 'cost_supplied' recorded)
            assert 'cost_supplied' not in pl.diagnostics, (s, t)
            assert tr['entry_cost'] == pytest.approx(der, rel=1e-6, abs=1e-6), (s, t)
            if pl.method == 'barbell_swap' and not len(R.plan(t).sell_units):
                assert tr['cost_rep'] == pytest.approx(fee + der, rel=1e-9, abs=1e-6), (s, t)
        assert swaps > 0, s


# ------------------------------------------------------------------ the model's checks on a plan
# ninth check M2: every plan the model takes is checked (``portfoliolib.plancheck``); a plan
# that would corrupt the state raises PlanError naming the strategy, run, month, unit, amount

def _base(m):
    from almcore import portfoliolib as pf
    inp = m.Path[0].Run[68].Decision[23].inputs()
    h, c = inp.held, inp.cand
    buy = np.zeros(c.n)
    ok = np.nonzero(c.eligible & ~c.deriv & (c.vcash > 0))[0][:2]
    buy[ok] = 10.0
    sell = np.zeros(h.n)
    i = int(np.nonzero((h.free > 1.0) & ~h.deriv)[0][0])
    sell[i] = 1.0
    return pf, inp, pf.plan_from_units(inp, buy, sell), i


def _raises(pf, inp, pl, match):
    with pytest.raises(pf.PlanError, match=match):
        pf.check_decision_plan(inp, pl, 'test')


def test_plan_check_accepts_a_valid_plan(m):
    pf, inp, pl, _ = _base(m)
    cost = pf.check_decision_plan(inp, pl, 'test')
    assert np.allclose(cost, pl.cost)


def test_plan_check_oversell(m):
    from dataclasses import replace
    pf, inp, pl, i = _base(m)
    k = list(pl.sell_row).index(inp.held.row[i])
    u = np.array(pl.sell_units, float)
    u[k] = 1.5 * inp.held.free[i]
    dq = -np.sign(inp.held.q[i]) * u
    _raises(pf, inp, replace(pl, sell_units=u, sell_dq=dq), 'free')


def test_plan_check_sale_of_unit_not_held(m):
    from dataclasses import replace
    pf, inp, pl, _ = _base(m)
    _raises(pf, inp, replace(pl, sell_cohort=np.full(len(pl.sell_cohort), 999_999)), 'not held')


def test_plan_check_sell_dq_against_the_holding(m):
    from dataclasses import replace
    pf, inp, pl, _ = _base(m)
    _raises(pf, inp, replace(pl, sell_dq=-np.asarray(pl.sell_dq)), 'does not reduce')


def test_plan_check_nan_and_inf(m):
    from dataclasses import replace
    pf, inp, pl, _ = _base(m)
    _raises(pf, inp, replace(pl, buy_units=np.array([np.nan] + list(pl.buy_units[1:]))),
            'not finite')
    _raises(pf, inp, replace(pl, cost=np.array([np.inf] + list(pl.cost[1:]))), 'cost')


def test_plan_check_negative_units(m):
    from dataclasses import replace
    pf, inp, pl, _ = _base(m)
    _raises(pf, inp, replace(pl, buy_units=-np.asarray(pl.buy_units)), '< 0')
    _raises(pf, inp, replace(pl, sell_units=-np.asarray(pl.sell_units),
                             sell_dq=-np.asarray(pl.sell_dq)), '< 0')


def test_plan_check_misaligned_vectors(m):
    from dataclasses import replace
    pf, inp, pl, _ = _base(m)
    _raises(pf, inp, replace(pl, buy_units=np.asarray(pl.buy_units)[:-1]), 'buy_units has')
    _raises(pf, inp, replace(pl, sell_dq=np.zeros((len(pl.sell_dq), 2))), 'not a vector')


def test_plan_check_rows_outside_the_pool_or_twice(m):
    from dataclasses import replace
    pf, inp, pl, _ = _base(m)
    _raises(pf, inp, replace(pl, buy_rows=np.asarray(pl.buy_rows) + 10_000_000), 'not in the pool')
    rows = np.asarray(pl.buy_rows).copy()
    rows[1] = rows[0]
    _raises(pf, inp, replace(pl, buy_rows=rows), 'twice')


def test_plan_check_fx(m):
    from dataclasses import replace
    pf, inp, pl, _ = _base(m)
    _raises(pf, inp, replace(pl, fx_from=np.array([0]), fx_to=np.array([7]),
                             fx_amount=np.array([1.0]), fx_rate=np.array([1.0])), 'unknown')
    _raises(pf, inp, replace(pl, fx_cost_rate=1.5), 'fx_cost_rate')


def test_plan_cost_is_the_cores(m):
    """A strategy does not supply the cost: zero or negative costs are replaced by the core's
    (the supplied one kept in ``diagnostics['cost_supplied']``)."""
    from dataclasses import replace
    pf, inp, pl, _ = _base(m)
    for f in (0.0, -5.0):
        taken = pf.take_plan(inp, replace(pl, cost=f * np.asarray(pl.cost)), 'test')
        assert np.allclose(taken.cost, pl.cost) and 'cost_supplied' in taken.diagnostics


def test_plan_check_where_applied_encumbered_and_flip(m):
    """Where the model applies a plan: against its own holdings less encumbrance (run 15 opens
    with encumbered units), a sale that flips a holding, a sale from a cohort not held."""
    from dataclasses import replace
    from almcore import portfoliolib as pf
    R = m.Path[0].Run[15]
    t = 11
    q, e = R.qty(t - 1), R.enc(t - 1)
    d = next(d for d in e if np.any(np.asarray(e[d]) > 0))
    i = int(np.argmax(np.asarray(e[d])))
    base = pf.empty_plan(t, 2)
    sold = float(q[d][i]) - 0.5 * float(e[d][i])          # into the encumbered units
    pl = replace(base, sell_cohort=np.array([d]), sell_row=np.array([i]),
                 sell_units=np.array([sold]), sell_dq=np.array([-np.sign(q[d][i]) * sold]))
    with pytest.raises(pf.PlanError, match='encumbered'):
        pf.check_applied(pl, q, e, {}, 2, 'test')
    pl2 = replace(pl, sell_units=np.array([2 * abs(q[d][i])]),
                  sell_dq=np.array([-2 * q[d][i]]))
    with pytest.raises(pf.PlanError, match='more than held'):
        pf.check_applied(pl2, q, {}, {}, 2, 'test')
    with pytest.raises(pf.PlanError, match='does not hold'):
        pf.check_applied(replace(pl, sell_cohort=np.array([999_999])), q, e, {}, 2, 'test')
    # a whole holding sold with the rounding of a solver's units is not a flip (W1 run 7, month
    # 287: 200.10114906531166 held, 200.10114906531172 sold)
    whole = abs(float(q[d][i])) * (1 + 3e-16) + 1e-14
    pf.check_applied(replace(pl, sell_units=np.array([whole]),
                             sell_dq=np.array([-np.sign(q[d][i]) * whole])), q, {}, {}, 2, 'test')


def test_plan_check_on_the_models_path(m):
    """The checks sit where the model takes a plan: a strategy whose plan oversells raises
    PlanError naming the strategy and the month (path 9004, run 69 -- used by no other test)."""
    from dataclasses import replace
    from almcore import portfoliolib as pf
    R = m.Path[F.STRESS_MID_ID].Run[69]
    st = R.strategy()
    orig = st.decide

    def bad(inp, trial=0, k=0):
        pl = orig(inp, trial, k)
        h = inp.held
        i = int(np.nonzero(h.free > 0)[0][0])
        u = np.array([3.0 * h.free[i]])
        return replace(pl, sell_cohort=h.cohort[[i]], sell_row=h.row[[i]], sell_units=u,
                       sell_dq=-np.sign(h.q[[i]]) * u)
    st.decide = bad
    try:
        with pytest.raises(pf.PlanError, match=r"strategy 'barbell'.*month 11.*free"):
            R.Decision[11].plan()
    finally:
        st.decide = orig


def test_rule_new_paths_exercised(m):
    """Ninth check m3: the rule's paths added at the eighth check, each with an assertion its
    removal fails.
    (a) A key the last plan gave no reason for gets the cap binding on the final book
        (``cause_now``): with the final overlay cut to one round ('bonds' run 13, which plans one
        pass) such keys exist, and those where the margin room binds are labelled so (5 keys at
        month 11 on paths 0 / 1; without ``cause_now`` they are 'other').
    (b) The give-back: cash held back that the re-made overlay does not need is bought again --
        given back somewhere, and in every hold-back decision the cash above floor + post-trade
        buffer is at most 1e-3 of it (without the give-back: 3.4e-3, path 1 run 15 month 23).
    (c) Unwinds of held swaps are capped by the ladder: path 1, runs 3 / 4, month 11 leave a
        USD 2y gap of 3,201 at the ladder (without the cap: closed, the ladder 8.0 short).
    (d) The final overlay stops when a round trades less than 1e-8 of the base (ninth check m2):
        no fixture decision ends at the cap of 6 rounds; run 24, month 23 (6 rounds of 0.001
        units before) stops after its first.
    (e) A key the last plan closed on its simulated book through swaps at other keys, which the
        execution then cut for the margin room, is left for the margin room (ninth check: W1
        run 0, month 35, key 1:24 was 'other'): path 0, run 28, month 11 with the floor raised
        by 90% of the room above it -- keys 1:24 and 1:60."""
    from almcore.portfoliolib import StrategySpec, strategy as pfs
    keep = lambda R: tuple((k, v) for k, v in R.strategy().params.items()
                           if k in pfs.MANDATE_KEYS or k in ('sale_mode', 'rebalance'))
    # (a)
    n_margin = n_keys = 0
    for s in (0, 1):
        R = m.Path[s].Run[13]
        for t in range(R.v0(), R.last() + 1):
            if not R.is_decision(t):
                continue
            sp = pfs.make(StrategySpec('rule', keep(R) + (('overlay_rounds', 1),)),
                          m.Strategy.defaults)
            k = sp.decide(R.Decision[t].inputs()).diagnostics['kr_rebalance']
            n_keys += len(k['gap_cause'])
            n_margin += sum(v == 'margin room' for v in k['gap_cause'].values())
    assert n_keys > 0 and n_margin >= 5, (n_keys, n_margin)
    # (b)
    given, worst = 0.0, 0.0
    runs = [r for r, sp in sorted(F.specs().items()) if sp.strategy.kind == 'rule']
    for s in (0, 1, F.STRESS_DEC_ID, F.STRESS_MID_ID):
        for r in runs:
            R = m.Path[s].Run[r]
            for t in range(R.v0(), R.last() + 1):
                if not R.is_decision(t) or R.decision(t)['plan'].method != 'rule':
                    continue
                k = R.decision(t)['plan'].diagnostics['kr_rebalance']
                given += k['purchases_given_back']
                assert not k['overlay_capped'], (s, r, t, k['overlay_rounds'])     # (d)
                if k['purchases_held_back'] > 0:
                    req = R.cash_floor(t) + R.buffer_after(t)
                    worst = max(worst, (R.liquidity_after_decision(t) - req) / req)
    assert given > 0 and worst <= 1e-3, (given, worst)
    # (c)
    for r in (3, 4):
        k = m.Path[1].Run[r].decision(11)['plan'].diagnostics['kr_rebalance']
        # the unwind stops at the ladder (unwound 23,045; uncapped 25,656 and the ladder 8.0
        # short, the gap closed); the 0.8 left short is from the decision's other trades
        assert 'ladder' in k['gap_cause'].values() and k['ladder_short'] < 1.0, (r, k)
    # (e)
    from dataclasses import replace
    from almcore.portfoliolib import liquidity
    R = m.Path[0].Run[28]
    inp = R.Decision[11].inputs()
    tight = replace(inp, floor=inp.floor + 0.9 * (liquidity(inp, inp.cash) - inp.floor))
    k = R.strategy().decide(tight).diagnostics['kr_rebalance']
    assert {'1:24', '1:60'} <= set(k['closed_by_cut_keys']), k['closed_by_cut_keys']
    assert all(k['gap_cause'][a] == 'margin room' for a in k['closed_by_cut_keys'])
    # (d)
    for s in (0, 1, F.STRESS_DEC_ID, F.STRESS_MID_ID):
        k = m.Path[s].Run[24].decision(23)['plan'].diagnostics['kr_rebalance']
        assert 1 <= k['overlay_rounds'] <= 2, (s, k['overlay_rounds'])


def test_strategy_env_finds_a_strategy_in_a_package(tmp_path):
    """Ninth check m4: the compiler's subprocess imports a registered strategy by its module's
    dotted name -- a strategy in a package (``mypkg.strat``) needs the directory above the
    package on the path, not the module's own directory."""
    import subprocess
    import sys
    from model import compile as cmp
    pkg = tmp_path / 'mypkg_ninth'
    pkg.mkdir()
    (pkg / '__init__.py').write_text('')
    (pkg / 'strat.py').write_text('class Mine:\n    kind = "mine"\n')
    sys.path.insert(0, str(tmp_path))
    try:
        import importlib
        mod = importlib.import_module('mypkg_ninth.strat')
        env = cmp.strategy_env({'mine': mod.Mine})
        assert env['PYTHONPATH'].split(':')[0] == str(tmp_path.resolve())
        out = subprocess.run([sys.executable, '-c', 'import mypkg_ninth.strat as s; print(s.Mine.kind)'],
                             env=env, capture_output=True, text=True, cwd='/')
        assert out.returncode == 0 and out.stdout.strip() == 'mine', out.stderr
    finally:
        sys.path.remove(str(tmp_path))


def test_bind_sets_data_references_only():
    """One compiled model per structure (owner, 2026-12-03): ``model.compile.bind`` gives a
    compiled model the inputs of an exported one -- every Reference holding data, on every static
    Space, recursively -- and leaves References to Spaces, modules and classes alone (the
    compiled model keeps its own).  On W1: ``bench/w1_bound.py`` (bit-equal over 600 months)."""
    import types
    from model import compile as cmp

    class Src:
        __slots__ = ('horizon', 'book', 'np', 'cls', 'Child', '_mx_spaces', '_private')

    class Tgt:
        pass

    child_s, child_t = Src(), Tgt()
    child_s.horizon, child_s.book, child_s.np, child_s.cls = 600, (1, 2), types, int
    child_s.Child, child_s._mx_spaces, child_s._private = None, {}, 'x'
    child_t.horizon, child_t.book, child_t.np, child_t.cls = 36, (), 'mine', float
    top_s, top_t = Src(), Tgt()
    top_s.horizon, top_s.book, top_s.np, top_s.cls = 600, 'w1', types, int
    top_s.Child, top_s._mx_spaces, top_s._private = child_s, {'Child': child_s}, 'y'
    top_t.horizon, top_t.book, top_t.np, top_t.cls, top_t.Child = 36, 'small', 'mine', float, child_t
    model_s = types.SimpleNamespace(_mx_spaces={'Top': top_s}, Top=top_s)
    model_t = types.SimpleNamespace(Top=top_t)
    n = cmp.bind(model_t, model_s)
    assert n == 4                                     # horizon and book, on both Spaces
    assert (top_t.horizon, top_t.book, child_t.horizon, child_t.book) == (600, 'w1', 600, (1, 2))
    assert (top_t.np, top_t.cls, child_t.np, child_t.cls) == ('mine', float, 'mine', float)
    assert top_t.Child is child_t                     # a Space is not replaced
    assert not hasattr(top_t, '_private')


def test_decision_pool_shared_per_path(m):
    """S3 (orchestrator, 2026-12-03): the struck candidate pool of a decision month is computed
    once per path (``Path.pool_struck(dm, key)``) and read by every run on the path with the
    same strike costs -- a trial of a funding solve no longer re-prices it; runs with other
    costs get their own; the plans are those of the unshared pool (the fixture's identities and
    replay, W1 trading bit-identical, REPORT)."""
    from model import helpers as mh
    P = m.Path[0]
    cost = lambda R: tuple(R.param(k) for k in ('swap_cost_bp_yr', 'fx_cost', 'xccy_cost_bp_yr'))
    runs = [r for r in sorted(F.specs()) if P.Run[r].is_decision(11)]
    same = [r for r in runs if cost(P.Run[r]) == cost(P.Run[runs[0]])]
    assert len(same) >= 2
    a, b = (P.Run[r].Decision[11].pool() for r in same[:2])
    assert a is b
    k0 = mh.pool_key(*cost(P.Run[same[0]]))
    k1 = mh.pool_key(cost(P.Run[same[0]])[0] * 2, *cost(P.Run[same[0]])[1:])
    assert k1 != k0 and mh.pool_costs(k1)[0] == 2 * cost(P.Run[same[0]])[0]
    other = P.pool_struck(11, k1)[0]
    assert other is not a and other.npkg == a.npkg


# ------------------------------------------------------------------ tenth check: the economics are the core's
# a strategy's FX rate / cost, a funding or reinvestment plan's cost, its post-plan buffer: each
# is the core's or the plan is refused (MAJOR-1, m-4); each test patches one run's strategy
# object and releases the path afterwards (the patched results are not left in the cache)

def _patched(m, s, r, name, fn):
    try:                                     # a fresh path: nothing of it computed before
        del m.Path[s]
    except (KeyError, ValueError):
        pass
    R = m.Path[s].Run[r]
    st = R.strategy()
    orig = getattr(st, name)
    setattr(st, name, fn(orig))
    return R, st, name, orig


def _restore(m, s, st, name, orig):
    setattr(st, name, orig)
    del m.Path[s]


def _run_all(R):
    for t in range(R.v0(), R.last() + 1):
        R.cash(t)


@pytest.mark.parametrize('how', ['rate x10', 'no cost'])
def test_fx_conversion_at_the_market_rate_and_cost(m, how):
    """MAJOR-1(a): an FX conversion is at fx[from] / fx[to] and the model's fx_cost (the
    reviewer: 10,000 at 10x the market rate, zero cost, created 181,641 of value)."""
    from dataclasses import replace
    from almcore import portfoliolib as pf
    s = 1

    def wrap(orig):
        def decide(inp, trial=0, k=0):
            pl = orig(inp, trial, k)
            f = np.asarray(inp.fx, float)
            rate = f[0] / f[1] * (10.0 if how == 'rate x10' else 1.0)
            return replace(pl, fx_from=np.array([0]), fx_to=np.array([1]),
                           fx_amount=np.array([1.0e4]), fx_rate=np.array([rate]),
                           fx_cost_rate=0.0 if how == 'no cost' else pl.fx_cost_rate)
        return decide
    R, st, name, orig = _patched(m, s, 0, 'decide', wrap)
    try:
        with pytest.raises(pf.PlanError, match=r"month 11.*(not the market's|not the model's)"):
            R.trades(11)
    finally:
        _restore(m, s, st, name, orig)


def test_funding_plan_cost_is_the_cores(m):
    """MAJOR-1(b): a ``fund`` override with a negative cost (the reviewer: +61,946 of value,
    path 9001, run 15) is refused."""
    from dataclasses import replace
    from almcore import portfoliolib as pf
    s = 9001

    def wrap(orig):
        def fund(*a, **k):
            fp = orig(*a, **k)
            return replace(fp, cost=-5.0 * np.asarray(fp.cost, float)) if len(fp.sell_units) else fp
        return fund
    R, st, name, orig = _patched(m, s, 15, 'fund', wrap)
    try:
        with pytest.raises(pf.PlanError, match=r'funding plan at month .*not the core'):
            _run_all(R)
    finally:
        _restore(m, s, st, name, orig)


def test_funding_plan_sales_match_the_holding_change(m):
    """Final review M-1: a ``fund`` override returning the core's plan with ``sell_units`` x 0
    and cost x 0, ``sell_dq`` kept, sold with no bid-offer (end value 1,090,104.5143 against the
    rule's 1,090,103.9289) -- refused: each sale's ``sell_dq`` is ``-sign(q) x sell_units``."""
    from dataclasses import replace
    from almcore import portfoliolib as pf
    s = 9001

    def wrap(orig):
        def fund(*a, **k):
            fp = orig(*a, **k)
            if not len(fp.sell_units):
                return fp
            return replace(fp, sell_units=0.0 * np.asarray(fp.sell_units, float),
                           cost=0.0 * np.asarray(fp.cost, float))
        return fund
    R, st, name, orig = _patched(m, s, 15, 'fund', wrap)
    try:
        with pytest.raises(pf.PlanError, match=r'funding plan at month .*sell_dq .* is not '
                           r'-sign\(held'):
            _run_all(R)
    finally:
        _restore(m, s, st, name, orig)


@pytest.mark.parametrize('how', ['cost', 'row -1'])
def test_reinvestment_plan_cost_and_rows_are_checked(m, how):
    """MAJOR-1(c), m-5: a ``reinvest`` override with a negative cost (the reviewer: +172,867,
    path 9001, run 31) or a row outside the pool (it failed with 'zero-size array') is
    refused, naming the month."""
    from dataclasses import replace
    from almcore import portfoliolib as pf
    s = 9001

    def wrap(orig):
        def reinvest(*a, **k):
            pl = orig(*a, **k)
            if not len(pl.buy_rows):
                return pl
            if how == 'cost':
                return replace(pl, cost=-5.0 * np.asarray(pl.cost, float))
            return replace(pl, buy_rows=np.where(np.arange(len(pl.buy_rows)) == 0, -1, pl.buy_rows))
        return reinvest
    R, st, name, orig = _patched(m, s, 31, 'reinvest', wrap)
    try:
        with pytest.raises(pf.PlanError, match=r'reinvestment plan at month .*'
                           + ('not the core' if how == 'cost' else 'not in the pool')):
            _run_all(R)
    finally:
        _restore(m, s, st, name, orig)


@pytest.mark.parametrize('how', ['short', 'long', 'nan', 'sell short'])
def test_plan_from_units_checks_its_inputs(m, how):
    """m-1: plan_from_units checks lengths and numbers (a short buy vector was accepted, NaN
    dropped silently, a long one raised IndexError) and the model names the strategy, run and
    month."""
    from almcore import portfoliolib as pf
    s = 1

    def wrap(orig):
        def decide(inp, trial=0, k=0):
            n, nh = inp.cand.n, inp.held.n
            buy, sell = np.zeros(n), np.zeros(nh)
            if how == 'short':
                buy = np.zeros(n - 1)
            elif how == 'long':
                buy = np.zeros(n + 1)
            elif how == 'nan':
                buy[0] = np.nan
            else:
                sell = np.zeros(nh - 1)
            return pf.plan_from_units(inp, buy, sell)
        return decide
    R, st, name, orig = _patched(m, s, 0, 'decide', wrap)
    try:
        with pytest.raises(pf.PlanError, match=r"strategy 'rule'.*month 11.*plan_from_units"):
            R.Decision[11].plan()
    finally:
        _restore(m, s, st, name, orig)


@pytest.mark.parametrize('sup', [-1e12, float('nan')])
def test_post_plan_buffer_is_the_cores(m, sup):
    """m-4: the post-plan buffer the model holds is the core's; a strategy's -1e12 (it
    suppressed ~612k of the funding top-up) or NaN is kept only as ``buffer_after_supplied``."""
    from almcore.portfoliolib import decision as dec
    s = 1

    def wrap(orig):
        def decide(inp, trial=0, k=0):
            pl = orig(inp, trial, k)
            pl.diagnostics['buffer_after'] = sup
            return pl
        return decide
    R, st, name, orig = _patched(m, s, 0, 'decide', wrap)
    try:
        pl = R.Decision[11].plan()
        inp = R.Decision[11].inputs()
        assert pl.diagnostics['buffer_after'] == dec.post_buffer(inp, *dec.post_units(inp, pl))
        b = pl.diagnostics['buffer_after_supplied']
        assert b == sup or (b != b and sup != sup)
    finally:
        _restore(m, s, st, name, orig)


def test_whole_holding_sold_leaves_none():
    """m-2: a sale of the whole holding within the checks' tolerance leaves no units (it left
    -3.9e-4 units to the end of the run, replay's short_min); the model accepts and applies
    with one tolerance, ``plancheck.TOL``."""
    from types import SimpleNamespace
    from almcore import portfoliolib as pf
    b = SimpleNamespace(npkg=3, pk_last_pay=np.array([10**6] * 3))
    prev = {5: np.array([4.3e5, 100.0, -50.0])}
    dq = {5: np.array([-4.3e5 * (1 + 0.9e-9), -40.0, 50.0 * (1 + 0.5e-9)])}
    out = pf.apply(prev, dq, {5: b}, 0)
    assert out[5][0] == 0.0 and out[5][2] == 0.0 and out[5][1] == 60.0
    assert pf.plancheck.TOL == 1e-9


def test_applied_checks_increase_and_new_cohort(m):
    """m-3: where the model applies a plan, a ``sell_dq`` that increases a holding and a new
    cohort with negative or non-finite units are refused.  Since final review M-1 the sale is
    refused by its direction (``sell_dq`` = -sign(q) x ``sell_units``, ``sell_units`` >= 0), which
    leaves no well-formed plan that increases a holding; the later check stays as a guard."""
    from dataclasses import replace
    from almcore import portfoliolib as pf
    R = m.Path[0].Run[15]
    q = R.qty(10)
    d = next(iter(q))
    i = int(np.nonzero(q[d])[0][0])
    pl = replace(pf.empty_plan(11, 2), sell_cohort=np.array([d]), sell_row=np.array([i]),
                 sell_units=np.array([1.0]), sell_dq=np.array([np.sign(q[d][i]) * 1.0]))
    with pytest.raises(pf.PlanError, match=r'sell_dq 1.0 is not -sign\(held'):
        pf.check_applied(pl, q, {}, {}, 2, 'test')
    for bad in (np.array([1.0, -2.0]), np.array([np.nan, 1.0])):
        with pytest.raises(pf.PlanError, match='new cohort'):
            pf.check_applied(pf.empty_plan(11, 2), q, {}, {12: bad}, 2, 'test')


def test_overlay_capped_is_reported(m):
    """m-3: with the final overlay cut to one round, a decision whose round still traded
    reports ``overlay_capped`` (run 24, month 11: two rounds by default, the second quiet)."""
    from almcore.portfoliolib import StrategySpec, strategy as pfs
    R = m.Path[0].Run[24]
    keep = tuple((k, v) for k, v in R.strategy().params.items()
                 if k in pfs.MANDATE_KEYS or k in ('sale_mode', 'rebalance', 'operating_cash'))
    st = pfs.make(StrategySpec('rule', keep + (('overlay_rounds', 1),)), m.Strategy.defaults)
    k = st.decide(R.Decision[11].inputs()).diagnostics['kr_rebalance']
    assert k['overlay_rounds'] == 1 and k['overlay_capped'] is True
    k6 = R.decision(11)['plan'].diagnostics['kr_rebalance']
    assert k6['overlay_rounds'] == 2 and k6['overlay_capped'] is False


def test_strategy_in_main_is_refused():
    """Tenth check (section 4a): a strategy class defined in ``__main__`` is pickled by a
    reference no other process can import; export and the compiler's environment refuse it
    with a clear error."""
    from model import compile as cmp
    Main = type('Main', (), {'kind': 'mine', '__module__': '__main__'})
    with pytest.raises(ValueError, match=r"strategy 'mine' \(Main\) is defined in __main__"):
        cmp.strategy_env({'mine': Main})
    with pytest.raises(ValueError, match='__main__'):
        cmp.check_importable({'mine': Main})


def test_prescribed_paths_cash_earns_the_paths_rate(m):
    """C1 (review of FW-1): on the nine SBA paths a cash balance accumulates at the path's own
    short rate -- it accumulated at the base's on all nine (at month 59 the cash rate was
    0.021909 on every path while the 1y OIS ran 0.0155 .. 0.0371).  Rates down (b_down) < base
    (a_base) < up (c_up) at every month after the first, in every currency; a cash-only book is
    worth more at the end on the up path (the zero-shift path is the unshifted derivation's bit
    for bit: test_shifted_paths_cash_rate_follows_the_shifted_curve)."""
    base, down, up = F.SBA_FIRST, F.SBA_FIRST + 1, F.SBA_FIRST + 2
    acc = lambda s: np.array([m.Path[s].acc(t) for t in range(1, T - 1)])
    ab, ad, au = acc(base), acc(down), acc(up)
    assert np.all(ad < ab) and np.all(ab < au)
    grow = lambda a: np.prod(a, axis=0)                   # one unit of cash held to the end
    assert np.all(grow(ad) < grow(ab)) and np.all(grow(ab) < grow(au))
