"""Mandate-layer tests (almcore.mandate = X-OPT4's almopt with CORE-1's additions) on small
synthetic decisions: framework-neutral ``DecisionInputs`` built here without a model."""
from dataclasses import replace
from types import SimpleNamespace

import numpy as np
import pytest

from almcore.mandate import Mandate, Params, lp_decide, rule_decide, xmandate
from almcore.portfoliolib import decision as dec

J = 5
KEY_M = np.array([24, 60, 120, 240, 360])
SPREAD = {'GOV': 0.0, 'AA': 0.006, 'A': 0.010, 'BBB': 0.018}
FIELDS = ('cohort', 'row', 'origin_cohort', 'origin_row', 'q', 'free', 'ccy', 'issuer_name',
          'rating', 'sector', 'kind', 'deriv', 'netting', 'last', 'tenor', 'v', 'vcash', 'vccy',
          'kr', 'krd', 'lad', 'vd', 'notional', 'carry', 'cost', 'live', 'dvd', 'haircut',
          'eligible', 'lot', 'min')


def unit(kind, ccy, fx, C, S, *, issuer=None, rating='GOV', tenor=60, payer=False, buy=True,
         rep=0, netting=-1, as_of=11):
    """One synthetic unit's columns: 'bond' (worth 1 local), 'swap' (par, notional 1 local) or
    'fwd' (buy / sell 1 unit of ``ccy`` against the reporting currency, one year)."""
    cs = dec.Codes()
    u = dict(ccy=ccy, issuer_name=issuer, rating=cs.code('ratings', rating if kind == 'bond' else None),
             sector=cs.code('sectors', 'GOV' if rating == 'GOV' else 'CORP') if kind == 'bond'
             else cs.code('sectors', 'DERIV'), last=as_of + tenor, tenor=tenor, live=True,
             eligible=True, lot=0.0, min=0.0, haircut=0.0, netting=netting,
             vccy=np.zeros(C), kr=np.zeros(C * J), krd=np.zeros(C * J), lad=np.zeros((C, 1)),
             dvd=np.zeros(S), vd=0.0, v=0.0, vcash=0.0, notional=0.0, carry=0.0)
    f = fx[ccy]
    j = int(np.argmin(np.abs(KEY_M - tenor)))
    if kind == 'bond':
        u.update(kind=dec.KIND_CASH, deriv=False, v=f, vcash=1.0, carry=SPREAD[rating] * f,
                 cost=0.001 * f)
        u['vccy'][ccy] = f
        u['kr'][ccy * J + j] = -tenor / 12.0 * 1e-4 * f
        u['lad'][ccy, 0] = 0.04 + (1.0 if tenor <= 12 else 0.0)
    elif kind == 'swap':
        s = 1.0 if payer else -1.0
        k = s * tenor / 12.0 * 1e-4 * f
        u.update(kind=dec.KIND_SWAP, deriv=True, notional=f, cost=0.2e-4 * tenor / 12.0 * f)
        u['kr'][ccy * J + j] = k
        u['krd'][ccy * J + j] = k
        if S:
            u['dvd'][0], u['dvd'][1] = 150.0 * k, -150.0 * k        # rates up, rates down
    else:
        s = 1.0 if buy else -1.0
        u.update(kind=dec.KIND_FXFWD, deriv=True, notional=f, cost=0.0003 * f, tenor=12,
                 last=as_of + 12)
        u['vccy'][ccy], u['vccy'][rep] = s * f, -s * f
        u['lad'][ccy, 0], u['lad'][rep, 0] = s, -s * f / fx[rep]
        if S:
            u['dvd'][0], u['dvd'][1] = -0.08 * s * f, 0.08 * s * f  # foreign down, up
    return u


def table(units, q=None, cohort=None, origin=None):
    n = len(units)
    t = SimpleNamespace(n=n, months=None)
    for k in FIELDS:
        if k in ('cohort', 'row', 'origin_cohort', 'origin_row', 'q', 'free'):
            continue
        vals = [u[k] for u in units]
        dt = object if k == 'issuer_name' else None
        t.__dict__[k] = np.array(vals, dtype=dt) if n else np.zeros(0)
    t.ccy = t.ccy.astype(np.int64)
    for k in ('rating', 'sector', 'kind', 'netting', 'last', 'tenor'):
        t.__dict__[k] = t.__dict__[k].astype(np.int64)
    t.deriv, t.live, t.eligible = t.deriv.astype(bool), t.live.astype(bool), t.eligible.astype(bool)
    t.row = np.arange(n, dtype=np.int64)
    t.cohort = np.zeros(n, np.int64) if cohort is None else np.asarray(cohort, np.int64)
    org = np.column_stack([t.cohort, t.row]) if origin is None else np.asarray(origin)
    t.origin_cohort, t.origin_row = org[:, 0].astype(np.int64), org[:, 1].astype(np.int64)
    t.q = np.zeros(n) if q is None else np.asarray(q, float)
    t.free = np.abs(t.q)
    t.issuer = np.full(n, -1, np.int64)
    return t


def pool(fx, C, S, rep=0, n_iss=4, ratings=('GOV', 'AA', 'A', 'BBB'), fwd=True, swaps=True):
    out = []
    for c in range(C):
        for r in ratings:
            for i in range(1 if r == 'GOV' else n_iss):
                name = f'GOV{c}' if r == 'GOV' else f'{r}{c}{i:02d}'
                out += [unit('bond', c, fx, C, S, issuer=name, rating=r, tenor=t)
                        for t in (24, 60, 120, 240, 300, 360)]
        if swaps:
            out += [unit('swap', c, fx, C, S, tenor=t, payer=p, netting=1)
                    for p in (False, True) for t in KEY_M]
    if fwd:
        for c in range(C):
            if c != rep:
                out += [unit('fwd', c, fx, C, S, buy=b, rep=rep, netting=0) for b in (True, False)]
    return out


def shares(C, rep):
    """Liability (and opening book) share of each currency: 70% reporting, the rest equal."""
    w = np.full(C, 0.3 / max(C - 1, 1))
    w[rep] = 0.7 if C > 1 else 1.0
    return w


def inputs(*, C=2, S=2, rep=0, fx=None, cash=None, held=None, q=None, cand=None, floor=0.0,
           buffer=0.0, liab=1.0e6, cohort=None, origin=None, mode='net', swap=5.0e4, **kw):
    """A decision with liabilities of ``liab`` (reporting value; 70% in the reporting
    currency ``rep``), a book of government bonds in every currency, a corporate bond and a
    receiver swap in the reporting currency; the pool of ``pool``."""
    fx = np.array([1.0, 1.1, 0.9][:C]) if fx is None else np.asarray(fx, float)
    fx = fx / fx[rep]
    w = shares(C, rep)
    if held is None:
        held = [unit('bond', c, fx, C, S, issuer=f'GOV{c}', rating='GOV', tenor=t)
                for c in range(C) for t in (24, 120, 360)]
        held += [unit('bond', rep, fx, C, S, issuer=f'A{rep}00', rating='A', tenor=60),
                 unit('swap', rep, fx, C, S, tenor=120, netting=1)]
        q = [3.0e5 * w[c] / fx[c] for c in range(C) for _ in range(3)] + [1.0e5, swap]
    H = table(held, q, cohort, origin)
    Cd = table(cand if cand is not None else pool(fx, C, S, rep))
    lv = liab * w
    lkr = (-lv[:, None] * 1e-4 * np.array([0.5, 1.5, 3.0, 2.5, 1.0])[None, :]).ravel()
    lad = (0.08 * lv / fx)[:, None]
    cash = np.full(C, 2.0e4) if cash is None else np.asarray(cash, float)
    return dec.DecisionInputs(as_of=11, held=H, cand=Cd, cash=cash, fx=fx, liab_value_ccy=lv,
                              liab_kr=lkr, liab_lad=lad, floor=floor, buffer=buffer,
                              buffer_mode=mode, stresses=('up', 'down')[:S],
                              currencies=('USD', 'EUR', 'GBP')[:C], **kw)


def mandate(**kw):
    base = dict(limits=(), vm_stress_bp=0.0, kr_tol_rel=0.05, kr_tol_abs=50.0)
    base.update(kw)
    return Mandate(params=Params(**base))


def sold_by_origin(plan, inp):
    h = inp.held
    key = {(int(c), int(r)): (int(oc), int(orw)) for c, r, oc, orw in
           zip(h.cohort, h.row, h.origin_cohort, h.origin_row)}
    out = {}
    for c, r, u in zip(plan.sell_cohort, plan.sell_row, plan.sell_units):
        k = key[(int(c), int(r))]
        out[k] = out.get(k, 0.0) + float(u)
    return out


# ------------------------------------------------------------------ 1. CORE-1 additions

def _solved(inp, md=None):
    st, ca, li, mk = dec.to_mandate_objects(inp)
    plan = xmandate.decide(md or mandate(), st, ca, li, mk, keep=True)
    return plan, plan.diagnostics['_model']


def test_named_stress_rows_on_post_trade_positions():
    """Addition: margin rows per named stress on the post-trade positions -- net (``vm.s{k}``)
    or gross by netting set (``vm.g{k}``) -- in place of X-OPT's linear estimate (``vm.up`` /
    ``vm.down``); without stress columns, the fixed buffer of the inputs (``vm.fixed``)."""
    for mode, rows in (('net', {'vm.s0', 'vm.s1'}), ('gross', {'vm.g0', 'vm.g1'})):
        inp = inputs(mode=mode, swap=2.0e5)
        plan, (m, V, D, sol) = _solved(inp)
        assert plan.status == 'optimal' and rows <= set(m.cons)
        assert not {'vm.up', 'vm.down', 'vm.fixed'} & set(m.cons)
        hq, cq = dec.post_units(inp, plan)
        assert sol[V.buf][0] == pytest.approx(dec.stressed_buffer(inp, hq, cq), rel=1e-6)
        assert sol[V.buf][0] > 1e3
    plan, (m, V, D, sol) = _solved(inputs(S=0, buffer=5.0e3))
    assert 'vm.fixed' in m.cons and not {'vm.up', 'vm.down', 'vm.s0'} & set(m.cons)
    assert sol[V.buf][0] == pytest.approx(5.0e3)


def test_cashflow_bracket_on_post_trade_book():
    """Second review N1: with the cash-flow bracket (``window`` and per-unit ``wcf``) both the
    rule and the LP leave liquidity >= floor + the bracket of the book they END with:
    ``max(0, -(window + sum wcf q + min_k agg_k(dvd_k q)))``, computed here from the post-trade
    units; the LP's buffer variable equals it, and the reported gap is 0.  Sales that give up
    window receipts raise the buffer (the rule sizes them on proceeds less wcf)."""
    for mode in ('net', 'gross'):
        for name, decide in (('rule', rule_decide), ('lp', lp_decide)):
            inp = inputs(mode=mode, swap=2.0e5, floor=2.0e4, window=-1.5e5,
                         cash=np.array([1.0e4, 0.0]))
            for t in (inp.held, inp.cand):
                t.wcf = np.where(t.deriv, 0.0, 0.05 * t.vcash * inp.fx[t.ccy])
            md = mandate(kr_tol_rel=1e6, turnover_max=1.0)
            pl = decide(md, inp)
            hq, cq = dec.post_units(inp, pl)
            cf = inp.window + hq @ inp.held.wcf + cq @ inp.cand.wcf
            d = []
            for k in range(2):
                by = {}
                for x, u in ((inp.held, hq), (inp.cand, cq)):
                    for n_, v in zip(x.netting, u * x.dvd[:, k]):
                        if n_ >= 0:
                            by[n_] = by.get(n_, 0.0) + v
                d.append(sum(by.values()) if mode == 'net' else sum(min(v, 0.0) for v in by.values()))
            buf = max(0.0, -(cf + min(d)))
            liq = float((inp.cash + pl.cash_delta) @ inp.fx)
            assert buf > 1.0e4, (mode, name)
            assert liq >= inp.floor + buf - 1e-6 * (inp.floor + buf), (mode, name, liq, buf)
            assert pl.diagnostics['buffer_after'] == pytest.approx(buf, rel=1e-9)
            assert pl.diagnostics['floor_gap'] == 0.0


def test_lp_pro_rata_sales_and_tenor_spread_settings():
    """Owner's question 1 (settings; the recommendation pending the owner): ``sell_pro_rata``
    makes the LP sell every cash-instrument sell group at one common share (the rule's
    pro-rata mode), and ``tenor_max_share`` caps each tenor band's share of the decision's
    purchases.  Both off by default."""
    # a forced sale: cash short of the floor
    inp = inputs(C=1, cash=np.array([-2.0e5]))
    md = mandate(kr_tol_rel=1e6, allow_derivatives=False, turnover_max=1.0, sell_pro_rata=True)
    pl = lp_decide(md, inp)
    h = inp.held
    sh = {}
    for c, r, u in zip(pl.sell_cohort, pl.sell_row, pl.sell_units):
        i = int(np.nonzero((h.cohort == c) & (h.row == r))[0][0])
        if not h.deriv[i]:
            sh[i] = u / h.free[i]
    assert len(sh) >= 3 and max(sh.values()) - min(sh.values()) < 1e-6
    # purchases spread over tenor bands
    inp = inputs(C=1, cash=np.array([6.0e5]))
    for cap in (np.inf, 0.40):
        md = mandate(kr_tol_rel=1e6, allow_derivatives=False, turnover_max=1.0,
                     cash_drag=0.005, tenor_max_share=cap)
        pl = lp_decide(md, inp)
        v = pl.buy_units * inp.cand.v[pl.buy_rows]
        band = np.searchsorted(np.array([24, 60, 120, 240]), inp.cand.tenor[pl.buy_rows])
        share = np.bincount(band, v, minlength=5) / v.sum()
        if cap < np.inf:
            assert share.max() <= cap + 1e-6 and (share > 1e-6).sum() >= 3
        else:
            top = share.max()
    assert top > 0.40                                    # it binds: unconstrained buys concentrate


def test_turnover_is_the_matched_part_and_reported():
    """Owner, 2026-12-03: "simultaneous sells and purchases should be defined as turn over.
    E.g. 20$ sales with 15$ purchases means $15 turnover" -- reported per decision, not
    capped; the cap (``turnover_max``) is an optional linear setting, default none."""
    from almcore.mandate.xmandate import turnover_report, turnover_limits
    inp = inputs(C=1, cash=np.array([1.0e5]))
    md = mandate(kr_tol_rel=1e6)
    D = xmandate.decision_data(md.params, *dec.to_mandate_objects(inp))
    h, c = D.held, D.cand
    i = int(np.nonzero(h['absinv'] > 0)[0][0])
    j = int(np.nonzero(c['absinv'] > 0)[0][0])
    sold = np.zeros(h.n)
    bought = np.zeros(c.n)
    sold[i] = 20.0 / h['absinv'][i]
    bought[j] = 15.0 / c['absinv'][j]
    rep = turnover_report(D, sold, bought, forced=0.0)
    assert rep['sales'] == pytest.approx(20.0) and rep['purchases'] == pytest.approx(15.0)
    assert rep['turnover'] == pytest.approx(15.0)
    assert rep['turnover_share'] == pytest.approx(15.0 / D.base)
    assert turnover_limits(Params(turnover_max=float('inf')), 1.0e6, 0.0, 0.0, 0.0)['cap'] == float('inf')
    # the optional cap, linear: discretionary sales + purchases <= cap, both strategies
    for decide in (rule_decide, lp_decide):
        md = mandate(kr_tol_rel=1e6, allow_derivatives=False, turnover_max=0.05, cash_drag=0.005)
        pl = decide(md, inputs(C=1, cash=np.array([4.0e5])))
        tv = pl.diagnostics['turnover']
        assert tv['discretionary_sales'] + tv['purchases'] <= tv['cap'] * (1 + 1e-6) + 1e-6


def test_bidoffer_terms_once_and_scaled():
    """Owner, 2026-12-03: the bid-offer restrains trading, bonds and derivatives in separate
    named objective terms, both directions, from each instrument's half-spread; a bond's is
    also its cash (counted once: the objective's bond term equals the fees paid); the
    multiplier scales the objective only."""
    inp = inputs(C=1, cash=np.array([4.0e5]))
    out = {}
    for mult in (0.0, 1.0, 5.0):
        md = mandate(kr_tol_rel=1e6, allow_derivatives=False, cash_drag=0.005,
                     bidoffer_mult=mult, carry_weight=0.2)
        st, ca, li, mk = dec.to_mandate_objects(inp)
        pl = xmandate.decide(md, st, ca, li, mk, keep=True)
        m, V, D, sol = pl.diagnostics['_model']
        parts = dict(sol.parts)
        assert {'bidoffer_bonds', 'bidoffer_derivs', 'fx_cost'} <= set(parts)
        fees = float(np.asarray(pl.cost) @ inp.fx)
        if mult == 1.0:
            assert parts['bidoffer_bonds'] == pytest.approx(fees, rel=1e-9, abs=1e-9)
        out[mult] = (fees, pl.diagnostics['turnover']['purchases'])
    assert out[0.0][0] >= out[5.0][0]


def test_sale_haircut_in_proceeds():
    """Addition: the share of sale proceeds lost to the haircut is not received -- in the
    rule's sales and in the LP's cash row."""
    def run(h, decide):
        inp = inputs(cash=np.array([-3.0e5, 0.0]))
        inp.held.haircut = np.full(inp.held.n, h)
        return decide(mandate(), inp), inp
    for decide in (rule_decide, lp_decide):
        p0, i0 = run(0.0, decide)
        p1, i1 = run(0.10, decide)
        assert p1.sell_units.sum() > p0.sell_units.sum() * 1.05       # more sold for the same cash
        if decide is rule_decide:
            h = i1.held
            k = {int(r): i for i, r in enumerate(h.row)}
            got = sum(u * (h.vcash[k[int(r)]] * 0.9 - h.cost[k[int(r)]] / i1.fx[h.ccy[k[int(r)]]])
                      for r, u in zip(p1.sell_row, p1.sell_units) if h.ccy[k[int(r)]] == 0)
            bought = sum(u * (i1.cand.vcash[r] + i1.cand.cost[r] / i1.fx[i1.cand.ccy[r]])
                         for r, u in zip(p1.buy_rows, p1.buy_units) if i1.cand.ccy[r] == 0)
            conv = sum(-a if f == 0 else a * rt * (1 - p1.fx_cost_rate)
                       for f, t, a, rt in zip(p1.fx_from, p1.fx_to, p1.fx_amount, p1.fx_rate)
                       if 0 in (f, t))
            assert p1.cash_delta[0] == pytest.approx(got - bought + conv, rel=1e-9, abs=1e-6)


def test_rule_buy_names_and_rest_tenor():
    """Addition: the rule spreads each purchase over ``buy_names`` names and buys the
    remainder in the tenor window ``rest_tenor``."""
    inp = inputs(C=1, cash=np.array([3.0e5]))
    md = mandate(kr_tol_rel=1.0e6, allow_derivatives=False)
    one = rule_decide(md, inp, rebalance=False)
    many = rule_decide(replace(md, params=replace(md.params, buy_names=6, rest_tenor=(230, 361))),
                       inp, rebalance=False)
    assert len(one.buy_rows) == 1 and len(many.buy_rows) >= 6
    assert np.all((inp.cand.tenor[many.buy_rows] >= 230) & (inp.cand.tenor[many.buy_rows] <= 361))
    assert many.buy_units @ inp.cand.v[many.buy_rows] == pytest.approx(
        one.buy_units @ inp.cand.v[one.buy_rows], rel=1e-6)


def test_lp_buy_names_and_cash_drag():
    """Question 1: ``buy_names`` binds the LP too (no purchase above 1 / buy_names of the
    decision's purchases), and ``cash_drag`` makes it reinvest cash nothing else rewards
    buying with (no carry in the objective)."""
    inp = inputs(C=1, cash=np.array([3.0e5]))
    md = mandate(kr_tol_rel=1.0e6, allow_derivatives=False, carry_weight=0.0, turnover_max=1.0)
    idle = lp_decide(md, inp)
    drag = lp_decide(replace(md, params=replace(md.params, cash_drag=0.005)), inp)
    spread = lp_decide(replace(md, params=replace(md.params, cash_drag=0.005, buy_names=8)), inp)
    val = lambda p: p.buy_units * inp.cand.v[p.buy_rows]
    liq = lambda p: p.diagnostics['liquidity_after'] - p.diagnostics['floor']
    assert liq(drag) < 0.1 * liq(idle) and val(drag).sum() > val(idle).sum() + 2.0e5
    assert len(drag.buy_rows) < 8 <= len(spread.buy_rows)
    assert val(spread).max() <= val(spread).sum() / 8 * (1 + 1e-9)
    assert val(spread).sum() == pytest.approx(val(drag).sum(), rel=1e-6)


def test_lp_buy_names_is_sparse():
    """Second review N3: ``buy_names`` adds three non-zeros per candidate (one auxiliary
    purchase total), not the whole total in every row -- on 28867b9 1,452 candidates at
    buy_names 50 made 2.1M non-zeros (fails there).  Same plans as the dense rows: buy rows
    equal in 12 synthetic cases, objectives equal to 1e-12 (one degenerate tie moves units),
    W1 run 2 compared in REPORT; the cap binds."""
    fx = np.array([1.0, 1.1])
    inp = inputs(C=2, cash=np.array([3.0e5, 0.0]), cand=pool(fx, 2, 2, n_iss=40))
    nnz = {}
    for bn in (1, 50):
        md = mandate(kr_tol_rel=1e6, allow_derivatives=False, turnover_max=1.0, buy_names=bn)
        D = xmandate.decision_data(md.params, *dec.to_mandate_objects(inp))
        m, V = md.build(D)
        nnz[bn] = m.compile().nnz
    assert D.cand.n == 1452
    assert nnz[50] == nnz[1] + 3 * D.cand.n + 1        # 2 per row + 1 in the total row
    p = lp_decide(md, inp, pricing=0)
    v = p.buy_units * inp.cand.v[p.buy_rows]
    assert len(p.buy_rows) >= 50 and v.max() <= v.sum() / 50 * (1 + 1e-9)


def test_hard_group_is_never_relaxed():
    """Third review m6: a group with ``relax=inf`` gets no slack in the elastic relaxation --
    the buy_names purchase total (``names.tot``) is a definition and must not be loosened (it
    would loosen every name row at once); the infeasibility is explained by the soft rows."""
    from almcore.mandate import Model, Index, A, INF, solve as S
    ix = Index('x', 2, attrs=dict(c=np.array([1.0, 2.0])))
    one = Index('one', 1, label=('t',))
    m = Model('t')
    x = m.var('x', ix)
    tot = m.var('tot', one)
    m.subject_to('def', tot.sum() - x.sum() == 0.0, relax=INF)
    m.subject_to('need', tot.sum() >= 2.0, relax=1.0)
    m.subject_to('cap', x.sum() <= 1.0, relax=1.0)
    m.minimize(cost=(A.c * x).sum())
    lp = m.compile()
    r, viol = S._elastic(m, lp)
    names = {v[0].split('[')[0] for v in viol}
    assert names and 'def' not in names and names <= {'need', 'cap'}


def test_pledged_over_limit_issuer_is_reported_not_raised():
    """Fourth review m8: an issuer above its limit whose units are all pledged gives a limit
    row with no variables that cannot hold; the LP no longer raises -- the row is kept, the
    decision relaxes and names it (as it would any breach it cannot sell back)."""
    from almcore.mandate import Limit, model as MM
    fx = np.array([1.0, 1.1])
    cand = [u for u in pool(fx, 2, 2) if u['issuer_name'] != 'A000']   # nothing to buy either
    inp = inputs(cand=cand)
    k = int(np.nonzero(inp.held.issuer_name == 'A000')[0][0])
    inp.held.free[k] = 0.0                                   # all pledged
    st = dec.to_mandate_objects(inp)[0]
    gov = tuple(sorted({int(c) for c, nm in zip(st.attrs['issuer'], inp.held.issuer_name)
                        if nm is not None and str(nm).startswith('GOV')}))
    md = mandate(limits=(Limit('issuer', 'issuer', max_share=0.03, exempt=gov),),
                 turnover_max=float('inf'))
    kept = []
    orig = MM.Model._constant_rows

    def spy(self, name, *a, **kw):
        out = orig(self, name, *a, **kw)
        kept.extend(n for n in self.notes if 'kept for the relaxation' in n)
        return out
    MM.Model._constant_rows = spy
    try:
        plan = lp_decide(md, inp)
    finally:
        MM.Model._constant_rows = orig
    assert kept                                     # the row without variables, kept
    assert plan.status == 'relaxed'
    assert any(n.startswith('limit.issuer') for n, _, _ in plan.diagnostics['relaxation'])
    assert not any(c == int(inp.held.cohort[k]) and r == int(inp.held.row[k])
                   for c, r in zip(plan.sell_cohort, plan.sell_row))      # nothing pledged sold


def test_presolve_retry_then_relaxation():
    """Addition: when HiGHS ends undecided ('Unknown') the LP is re-solved with presolve; a
    model still infeasible is explained by elastic relaxation (rows named)."""
    from almcore.mandate import Model, Index, A, solve as S
    ix = Index('x', 2, attrs=dict(c=np.array([1.0, 2.0])))
    for hi, want in ((10.0, 'optimal'), (-1.0, 'relaxed')):
        m = Model('t')
        x = m.var('x', ix)
        m.subject_to('need', x.sum() >= 1.0)
        m.subject_to('cap', x.sum() <= hi)
        m.minimize(cost=(A.c * x).sum())
        lp = m.compile()
        fake = S.lp_run(lp)
        fake.status = 'Unknown'
        diag = {}
        status, res = S.outcome(m, lp, fake, diag, None, True)
        assert status == want and 'presolve_retry' in diag
        if want == 'relaxed':
            assert diag['relaxation'] and diag['relaxation'][0][0].split('[')[0] in ('need', 'cap')
        else:
            assert res.x @ np.array([1.0, 2.0]) == pytest.approx(1.0)


def test_relaxation_is_lexicographic():
    """Fourth round (c): an infeasible model is relaxed lexicographically -- the least weighted
    relaxation first, then, with it held at its optimum, the ordinary objective -- so among
    equally relaxed plans the objective (bid-offer) still decides, at any scale of the
    relaxation weights (it was one LP with the slacks at 1e3 x the largest cost)."""
    from almcore.mandate import Model, Index, A, solve as S
    ix = Index('x', 3, attrs=dict(c=np.array([3e-6, 1e-6, 2e-6])))
    m = Model('t')
    x = m.var('x', ix)
    z = m.var('z', Index('z', 1))
    m.subject_to('need', x.sum() >= 1.0)
    m.subject_to('bad.lo', z.sum() >= 1.0, relax=1e6)        # infeasible together: slack 1
    m.subject_to('bad.hi', z.sum() <= 0.0, relax=1e6)
    m.minimize(cost=(A.c * x).sum())
    lp = m.compile()
    r, viol = S.relax(m, lp)
    assert len(viol) == 1 and viol[0][0].startswith('bad.')      # the least relaxation only
    assert viol[0][2] == pytest.approx(1.0)
    assert r.x[:3] == pytest.approx([0.0, 1.0, 0.0], abs=1e-9)      # then the cheapest x


def test_lexicographic_tiebreak_orders_the_optimal_face():
    """Sixth check: twenty columns whose costs differ only below the solver's tolerance (1e-13
    of 1e-3: 1e-10 relative, a tie under ``LEX_ACCEPT``; seventh check m1 -- a 1e-8-relative
    difference is no longer one) and many optimal vertices.  Without keys HiGHS's pivoting picks one (it moves with the
    seed); with ``Model.lexkey`` the plan is the keyed minimum over the optimal face -- the
    three lowest keys at their cap and the fourth for the rest -- under every seed, and the
    objective given up is below the tolerance."""
    from almcore.mandate import Model, Index, A, lp as L
    rng = np.random.default_rng(3)
    n = 20
    c = 1e-3 + 1e-13 * rng.standard_normal(n)
    keys = 1.0 + rng.random(n)
    ix = Index('x', n, attrs=dict(c=c))
    picks, objs = {}, []
    try:
        for lex in (False, True):
            for sd in (0, 7, 13, 21):
                L.DEFAULT_OPTIONS['random_seed'] = sd
                m = Model('t')
                x = m.var('x', ix)
                m.subject_to('need', x.sum() >= 1.0)
                m.subject_to('cap', x <= 0.3)
                m.minimize(cost=(A.c * x).sum())
                if lex:
                    m.lexkey(x, keys)
                sol = m.solve()
                v = np.asarray(sol[x])
                picks.setdefault(lex, set()).add(tuple(np.round(v, 9)))
                if lex:
                    objs.append(float(c @ v))
    finally:
        L.DEFAULT_OPTIONS['random_seed'] = 0
    assert len(picks[False]) > 1                # without keys: the seed picks the vertex
    assert len(picks[True]) == 1
    want = np.zeros(n)
    o = np.argsort(keys)
    want[o[:3]] = 0.3
    want[o[3]] = 0.1
    assert np.allclose(next(iter(picks[True])), want, atol=1e-9)
    cs = np.sort(c)
    best = 0.3 * cs[:3].sum() + 0.1 * cs[3]
    assert max(objs) - best <= 1e-12                    # what the keys cost: below tolerance


@pytest.mark.parametrize('gran', ['unit', 'group'])
def test_plan_independent_of_cohort_blocking(gran):
    """Addition: held units are identified by their stable origin ids and candidates are
    tie-broken by a hash of their terms (issuer names), so re-blocking the held units into
    other cohorts (merging) or re-ordering the pool cannot change a plan.  Identical held
    units make the tie-break decide which is sold."""
    fx = np.array([1.0, 1.1])
    held = [unit('bond', 0, fx, 2, 2, issuer='A000', rating='A', tenor=60) for _ in range(6)]
    q = [5.0e4] * 6
    origin = [(3, i) for i in range(6)]
    a = inputs(held=held, q=q, cash=np.array([-1.2e5, 0.0]), origin=origin, liab=1.0e5, cohort=[3] * 6)
    b = inputs(held=held, q=q, cash=np.array([-1.2e5, 0.0]), origin=origin, liab=1.0e5,
               cohort=[900001, 900001, 900001, 7, 7, 7])
    b.held.row = np.array([0, 1, 2, 0, 1, 2])
    md = mandate(sell_granularity=gran, turnover_max=10.0)
    for decide in (lp_decide, rule_decide):
        pa, pb = decide(md, a), decide(md, b)
        sa, sb = sold_by_origin(pa, a), sold_by_origin(pb, b)
        assert sa.keys() == sb.keys() and all(abs(sa[k] - sb[k]) < 1e-6 for k in sa)
    perm = np.random.default_rng(1).permutation(a.cand.n)
    c = inputs(held=held, q=q, cash=np.array([3.0e5, 0.0]), origin=origin, cohort=[3] * 6,
               cand=[pool(fx, 2, 2)[i] for i in perm])
    d = inputs(held=held, q=q, cash=np.array([3.0e5, 0.0]), origin=origin, cohort=[3] * 6)
    pc, pd = lp_decide(md, c), lp_decide(md, d)
    key = lambda p, i: sorted((str(i.cand.issuer_name[r]), int(i.cand.tenor[r]), int(i.cand.kind[r]),
                               round(float(u), 6)) for r, u in zip(p.buy_rows, p.buy_units))
    assert key(pc, c) == key(pd, d)


# ------------------------------------------------------------------ 2. one selection policy

def test_decisions_policy_and_reproducibility():
    """X-OPT4's inner loop behind the core boundary: ``use_optimiser`` is a preset or a
    predicate (trial, k, as_of); 'exact' solves every decision cold (bit-equal to the one-shot
    optimiser), 'fast' warm from the previous decision (equal to ~1e-8)."""
    from almcore.mandate import Decisions
    seq = [inputs(cash=np.array([c, 0.0])) for c in (2.0e4, 6.0e4, -4.0e4)]
    md = mandate()
    got = {}
    for name in ('optimiser', 'rule', 'first_of_trial', lambda trial, k, as_of: trial == 1):
        d = Decisions(md, name, reproducibility='exact')
        got[str(name)[:8]] = [d.decide(x, trial=tr, k=k).method
                              for tr in (0, 1) for k, x in enumerate(seq)]
    assert got['optimise'] == ['lp'] * 6 and got['rule'] == ['rule'] * 6
    assert got['first_of'] == ['lp', 'rule', 'rule'] * 2
    assert got['<functio'] == ['rule'] * 3 + ['lp'] * 3
    exact, fast = Decisions(md, reproducibility='exact'), Decisions(md, reproducibility='fast')
    assert fast.loop.decider.mode == 'warm' and exact.loop.decider.mode == 'cold'
    for k, x in enumerate(seq):
        a, b = exact.decide(x, k=k), fast.decide(x, k=k)
        assert xmandate.plan_digest(a) == xmandate.plan_digest(lp_decide(md, x))
        assert abs(a.objective - b.objective) <= 1e-8 * abs(a.objective)
        assert np.allclose(a.sell_units.sum(), b.sell_units.sum(), atol=1e-6)
    with pytest.raises(ValueError):
        Decisions(md, 'sometimes')
    with pytest.raises(ValueError):
        Decisions(md, reproducibility='quick')


# ------------------------------------------------------------------ 3. one floor

def _liquidity(inp, plan):
    """Liquidity after the plan (cash by currency at fx) and the margin buffer of the
    post-plan positions (worst named stress, net or gross by netting set; the fixed buffer
    without stress columns) -- computed here from the plan and the inputs."""
    liq = float((inp.cash + plan.cash_delta) @ inp.fx)
    h, c = inp.held, inp.cand
    if not h.dvd.shape[1]:
        return liq, float(inp.buffer)
    q = h.q.copy()
    pos = {(int(a), int(b)): i for i, (a, b) in enumerate(zip(h.cohort, h.row))}
    for a, b, d in zip(plan.sell_cohort, plan.sell_row, plan.sell_dq):
        q[pos[(int(a), int(b))]] += d
    u = np.zeros(c.n)
    np.add.at(u, plan.buy_rows, plan.buy_units)
    calls = []
    for k in range(h.dvd.shape[1]):
        by = {}
        for x, n in ((h, q), (c, u)):
            for ns in set(x.netting[x.netting >= 0].tolist()):
                m = x.netting == ns
                by[ns] = by.get(ns, 0.0) + float(n[m] @ x.dvd[m, k])
        calls.append(max(0.0, -sum(by.values())) if inp.buffer_mode == 'net'
                     else sum(max(0.0, -v) for v in by.values()))
    return liq, max(calls)


def _decide(name, md, inp):
    return rule_decide(md, inp, rebalance=False) if name == 'rule' else lp_decide(md, inp)


@pytest.mark.parametrize('mode', ['net', 'gross', 'fixed'])
@pytest.mark.parametrize('name', ['rule', 'lp'])
def test_floor_binding_both_strategies(name, mode):
    """The floor contract: cash at the decision is below the floor; the plan leaves liquidity
    >= floor + the buffer of the post-plan positions (net or gross by netting set under the
    named stresses; the fixed buffer without stress columns), selling as needed -- and a plan
    without the floor would have left less."""
    kw = dict(S=0, buffer=3.0e4) if mode == 'fixed' else dict(mode=mode)
    md = mandate(turnover_max=1.0)
    inp = inputs(cash=np.array([-5.0e4, 0.0]), floor=2.0e5, swap=2.0e5, **kw)
    assert float(inp.cash @ inp.fx) < inp.floor
    plan = _decide(name, md, inp)
    liq, buf = _liquidity(inp, plan)
    assert liq >= inp.floor + buf - 1e-6 * inp.floor
    assert plan.diagnostics['floor_gap'] == 0.0
    free = _decide(name, md, inputs(cash=np.array([-5.0e4, 0.0]), floor=0.0, swap=2.0e5, **kw))
    assert _liquidity(inp, free)[0] < inp.floor


@pytest.mark.parametrize('name', ['rule', 'lp'])
def test_floor_unreachable_sells_free_units_and_reports_gap(name):
    """When the free units cannot meet floor + buffer, every free cash instrument is sold
    (every currency) and the remaining gap is reported in ``diagnostics['floor_gap']``."""
    inp = inputs(cash=np.array([-5.0e4, 0.0]), floor=5.0e6)
    plan = _decide(name, mandate(turnover_max=1.0), inp)
    h = inp.held
    sold = np.zeros(h.n)
    np.add.at(sold, plan.sell_row, plan.sell_units)          # one cohort: row = position
    cash_inst = (h.kind == 0) & (h.q > 0)
    assert np.allclose(sold[cash_inst], h.free[cash_inst], rtol=1e-9)
    liq, buf = _liquidity(inp, plan)
    assert plan.diagnostics['floor_gap'] == pytest.approx(inp.floor + buf - liq, rel=1e-9)
    assert plan.diagnostics['floor_gap'] > 3.0e6


# ------------------------------------------------------------------ 4. neutrality

@pytest.mark.parametrize('name', ['rule', 'lp'])
def test_fx_hedge_three_currencies_permuted_reporting(name):
    """Finding 8: three currencies, the reporting currency at index 1, the pool's forwards in
    reverse template order.  Currency 0 is over-held (no liabilities in it), currency 2
    under-held: the rule sells currency 0 forward and buys currency 2 forward -- each chosen by
    its legs' value by currency, against the reporting currency -- and both strategies bring
    every foreign exposure within the limit."""
    C, rep = 3, 1
    fx = np.array([1.1, 1.0, 0.9])
    cand = pool(fx, C, 2, rep=rep)
    fwd = [u for u in cand if u['kind'] == dec.KIND_FXFWD][::-1]
    cand = [u for u in cand if u['kind'] != dec.KIND_FXFWD] + fwd
    w = shares(C, rep)                      # currency 0 bonds pay back within the ladder year,
    held = [unit('bond', c, fx, C, 2, issuer=f'GOV{c}', rating='GOV', tenor=12 if c == 0 else t)
            for c in range(C) for t in (24, 120, 360)]           # so selling it forward fits
    q = [3.0e5 * w[c] / fx[c] for c in range(C) for _ in range(3)]
    inp = inputs(C=C, rep=rep, fx=fx, cand=cand, cash=np.array([0.0, 3.0e5, 0.0]), held=held,
                 q=q, reporting=rep)
    inp.liab_value_ccy = np.array([0.0, 0.85e6, 0.3e6])
    md = mandate(turnover_max=1.0, fx_exposure_max=0.02)
    plan = _decide(name, md, inp)
    assert plan.status in ('rule', 'optimal')
    hq, cq = dec.post_units(inp, plan)
    cash = inp.cash + plan.cash_delta
    base = float(inp.held.q @ inp.held.v + inp.cash @ inp.fx)
    for f in (0, 2):
        e = hq @ inp.held.vccy[:, f] + cq @ inp.cand.vccy[:, f] + cash[f] * inp.fx[f] \
            - inp.liab_value_ccy[f]
        assert abs(e) <= 0.02 * base * (1 + 1e-6), (f, e)
    if name == 'rule':
        sides = {}
        for r in plan.buy_rows[inp.cand.kind[plan.buy_rows] == dec.KIND_FXFWD]:
            v = inp.cand.vccy[r]
            f = 0 if v[0] else 2
            sides[f] = float(np.sign(v[f]))
            assert np.sign(v[rep]) == -sides[f]           # against the reporting currency
        assert sides == {0: -1.0, 2: 1.0}


@pytest.mark.parametrize('c0', [1e-3, 1e-1, 10.0])
def test_tiebreak_does_not_override_a_relative_difference(c0):
    """Seventh check m1: two columns, x1 + x2 >= 1, x <= 1, c2 = c0 (1 + d), the keys
    preferring x2.  A difference of 1e-6 relative (or more) is not a tie: the cheaper x1 is
    the plan from a bond's bid-offer per unit (1e-3) up, under seeds 0 / 7 / 13 and two 1e-12
    perturbations of the costs (the face is relative to the column's cost, a keyed plan that
    gives up more than ``LEX_ACCEPT`` of the objective is rejected, and the solver resolves
    1e-10 a unit).  At d = 0 the keys choose x2.  (Below 1e-10 a unit -- c0 = 1e-4, d = 1e-6
    -- the first solve itself cannot tell the columns apart.)"""
    from almcore.mandate import Model, Index, A, lp as L
    keys = np.array([1.9, 1.1])
    try:
        for d, want in ((1e-6, [1.0, 0.0]), (1e-5, [1.0, 0.0]), (0.0, [0.0, 1.0])):
            plans = set()
            for sd, pr in ((0, 0), (7, 0), (13, 0), (0, 1), (0, 2)):
                c = np.array([c0, c0 * (1 + d)])
                if pr and d:
                    c = c * (1 + 1e-12 * np.random.default_rng(pr).standard_normal(2))
                L.DEFAULT_OPTIONS['random_seed'] = sd
                m = Model('t')
                x = m.var('x', Index('x', 2, attrs=dict(c=c)))
                m.subject_to('need', x.sum() >= 1.0)
                m.subject_to('cap', x <= 1.0)
                m.minimize(cost=(A.c * x).sum())
                m.lexkey(x, keys)
                plans.add(tuple(np.round(np.asarray(m.solve()[x]), 9)))
            assert plans == {tuple(want)}, (c0, d, plans)
    finally:
        L.DEFAULT_OPTIONS['random_seed'] = 0


def test_tiebreak_skips_a_tiered_model():
    """Seventh check m10: a model with lexicographic tiers is not passed (its tier rows are not
    in the compiled matrix, so a keyed pass would drop them): the tier goal holds."""
    from almcore.mandate import Model, Index, A
    ix = Index('x', 3, attrs=dict(c=np.array([1.0, 1.0, 1.0]), w=np.array([1.0, 0.0, 0.0])))
    m = Model('t')
    x = m.var('x', ix)
    m.subject_to('need', x.sum() >= 1.0)
    m.subject_to('goal', (A.w * x).sum() >= 1.0, soft=1.0, tier=1)      # prefer x0
    m.minimize(cost=(A.c * x).sum())
    m.lexkey(x, np.array([1.9, 1.1, 1.5]))
    sol = m.solve()
    assert float(np.asarray(sol[x]).ravel()[0]) == pytest.approx(1.0)
    assert sol.diagnostics.get('lex', {}).get('how') == 'skipped: tiers'


def _pair_plan(c1, c2, K, seed, pert):
    """min K y + c1 x1 + c2 x2, y = 1, x1 + x2 = 1, x <= 1, keys preferring x2 (eighth check)."""
    from almcore.mandate import Model, Index, A, lp as L
    c = np.array([c1, c2, K])
    if pert:
        c = c * (1 + 1e-12 * np.random.default_rng(pert).standard_normal(3))
    L.DEFAULT_OPTIONS['random_seed'] = seed
    try:
        m = Model('t')
        x = m.var('x', Index('x', 3, attrs=dict(c=c, w=np.array([1.0, 1.0, 0.0]),
                                                 y=np.array([0.0, 0.0, 1.0]))))
        m.subject_to('need', (A.w * x).sum() >= 1.0)
        m.subject_to('need_hi', (A.w * x).sum() <= 1.0)
        m.subject_to('cap', x <= 1.0)
        m.subject_to('fix', (A.y * x).sum() >= 1.0)
        m.minimize(cost=(A.c * x).sum())
        m.lexkey(x, np.array([1.9, 1.1, 1.5]))
        return tuple(np.round(np.asarray(m.solve()[x]).ravel()[:2], 9))
    finally:
        L.DEFAULT_OPTIONS['random_seed'] = 0


@pytest.mark.parametrize('c0', [1e-3, 1e-1, 10.0])
def test_tiebreak_face_independent_of_carry_and_background(c0):
    """Eighth check m-3: the face is the exact one (twice the solver's dual tolerance), so a
    bid-offer difference of 1e-6 relative or more is never overridden by the keys -- with a
    carry 40x the bid-offer in the column's cost, and beside a background objective 1e6 times
    the column's cost (cases where the face relative to |c_j| let the keys override up to
    3e-5).  At d = 0 (an exact tie) the keys choose x2, also when the objective is about 0
    (the background cancels it: the accept bound is absolute as well as relative).  Seeds 0 / 7
    / 13 and two 1e-12 perturbations of every cost."""
    runs = ((0, 0), (7, 0), (13, 0), (0, 1), (0, 2))
    for carry in (0.0, -40.0):
        for kr in (0.0, 1e6):
            c1 = c0 * (1 + carry)
            for d in (1e-6, 1e-5, 3e-5):
                K = -kr * abs(c1) if carry else kr * abs(c1)
                plans = {_pair_plan(c1, c1 + c0 * d, K, sd, pr) for sd, pr in runs}
                assert plans == {(1.0, 0.0)}, (c0, carry, kr, d, plans)
            plans = {_pair_plan(c1, c1, kr * abs(c1), sd, 0) for sd, _ in runs}
            assert plans == {(0.0, 1.0)}, (c0, carry, kr, plans)
    # the objective about 0: an exact tie is still ordered by the keys
    plans = {_pair_plan(c0, c0, -c0, sd, 0) for sd in (0, 7, 13)}
    assert plans == {(0.0, 1.0)}, plans


def test_tiebreak_rejected_pass_keeps_the_first_plan():
    """Ninth check m1 (the reviewer's construction): a row with a tiny dual (|y| = cz / S below
    the face's 2e-10 under a large coefficient S) is left free by the face, the keys drop the
    column it holds, the objective rises by cz and the accept test rejects the pass.  The
    first solve's plan is kept (no retry on a narrower face, which fell below the solver's
    tolerance and was seed-dependent): the objective is the optimum's under every seed, and
    the rejection is counted in the diagnostics."""
    from almcore.mandate import Model, Index, A, lp as L
    n, c0, cz, S = 20, 1e-3, 1e-5, 1e6
    rng = np.random.default_rng(3)
    c = np.r_[np.full(n, c0), -cz]
    keys = np.r_[1.0 + rng.random(n), 3.0]
    w, z = np.r_[np.ones(n), 0.0], np.r_[np.zeros(n), S]
    icap = np.r_[np.full(n, 1 / 0.3), 0.0]
    objs, rejected = [], []
    try:
        for sd in (0, 7, 13):
            L.DEFAULT_OPTIONS['random_seed'] = sd
            m = Model('t')
            x = m.var('x', Index('x', n + 1, attrs=dict(c=c, w=w, z=z, icap=icap)))
            m.subject_to('need', (A.w * x).sum() >= 1.0)
            m.subject_to('zrow', (A.z * x).sum() <= S)
            m.subject_to('cap', (A.icap * x) <= 1.0)
            m.minimize(cost=(A.c * x).sum())
            m.lexkey(x, keys)
            sol = m.solve()
            v = np.asarray(sol[x]).ravel()
            objs.append(float(c @ v))
            rejected.append(bool(sol.diagnostics.get('lex', {}).get('rejected')))
            assert 'retry_of' not in sol.diagnostics.get('lex', {})
    finally:
        L.DEFAULT_OPTIONS['random_seed'] = 0
    assert max(objs) - (c0 - cz) <= 1e-12            # nothing given up: the optimum
    assert any(rejected)                              # the construction does reject
