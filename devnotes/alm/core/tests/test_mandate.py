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


def inputs(*, C=2, S=2, rep=0, fx=None, cash=None, held=None, q=None, cand=None, floor=0.0,
           buffer=0.0, liab=1.0e6, cohort=None, origin=None, mode='net', **kw):
    fx = np.array([1.0, 1.1, 0.9][:C]) if fx is None else np.asarray(fx, float)
    if fx[rep] != 1.0:
        fx = fx / fx[rep]
    if held is None:
        held = [unit('bond', c, fx, C, S, issuer=f'GOV{c}', rating='GOV', tenor=t)
                for c in range(C) for t in (24, 120, 360)]
        held += [unit('bond', rep, fx, C, S, issuer=f'A{rep}00', rating='A', tenor=60),
                 unit('swap', rep, fx, C, S, tenor=120, netting=1)]
        q = [1.0e5] * (len(held) - 1) + [2.0e5]
    H = table(held, q, cohort, origin)
    Cd = table(cand if cand is not None else pool(fx, C, S, rep))
    lv = np.zeros(C)
    lv[rep] = liab
    lkr = np.zeros(C * J)
    lkr[rep * J:(rep + 1) * J] = -liab * 1e-4 * np.array([0.5, 1.5, 3.0, 2.5, 1.0])
    lad = np.zeros((C, 1))
    lad[rep, 0] = 0.08 * liab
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

def test_named_stress_rows_on_post_trade_positions():
    """Addition: one margin row per named stress (``vm.s{k}``) on the post-trade positions,
    in place of X-OPT's linear estimate (rows ``vm.up`` / ``vm.down``)."""
    inp = inputs()
    st, ca, li, mk = dec.to_mandate_objects(inp)
    plan = xmandate.decide(mandate(), st, ca, li, mk, keep=True)
    m, V, D, sol = plan.diagnostics['_model']
    assert {'vm.s0', 'vm.s1'} <= set(m.cons) and not {'vm.up', 'vm.down'} & set(m.cons)
    post = sol.eval(V.post)
    held, cand = post['held'], post['cand']
    calls = [-(held @ D.held[f'dvd{k}'] + cand @ D.cand[f'dvd{k}']) for k in range(2)]
    assert sol[V.buf][0] >= max(max(calls), 0.0) - 1e-6
    st2, ca2, li2, mk2 = dec.to_mandate_objects(inputs(S=0))
    plan2 = xmandate.decide(mandate(), st2, ca2, li2, mk2, keep=True)
    assert {'vm.up', 'vm.down'} <= set(plan2.diagnostics['_model'][0].cons)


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
    inp = inputs(cash=np.array([3.0e5, 0.0]))
    md = mandate(kr_tol_rel=1.0e6, allow_derivatives=False)
    one = rule_decide(md, inp, rebalance=False)
    many = rule_decide(replace(md, params=replace(md.params, buy_names=6, rest_tenor=(230, 361))),
                       inp, rebalance=False)
    assert len(one.buy_rows) == 1 and len(many.buy_rows) >= 6
    assert np.all((inp.cand.tenor[many.buy_rows] >= 230) & (inp.cand.tenor[many.buy_rows] <= 361))
    assert many.buy_units @ inp.cand.v[many.buy_rows] == pytest.approx(
        one.buy_units @ inp.cand.v[one.buy_rows], rel=1e-6)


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
