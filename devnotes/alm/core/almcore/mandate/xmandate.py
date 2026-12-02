"""The X-OPT mandate written in the modelling layer.

A mandate is plain data plus small functions:

    Mandate(params=Params(...),                 # numbers and switches (a frozen dataclass)
            variables=standard_variables,       # f(m, D, p) -> V (decision blocks, post-trade)
            rules=STANDARD_RULES,               # ((name, f(m, D, p, V)), ...) named constraints
            objective=standard_objective)       # f(m, D, p, V) -> None (m.minimize(...))

``D`` is the decision data (``decision_data``): labelled Index sets for candidates, held units,
sell groups, currencies, key rates and ladder buckets, built from the state, the evaluated
candidate pool, the liability target and the market.  Every function can be replaced by name
(``mandate.with_rule``, ``without``, ``replace``) -- in modelx each is a Cell of the Strategy
space.  ``decide(mandate, state, cands, liab, mkt)`` returns the X-OPT ``TradePlan``.
"""
from dataclasses import dataclass, replace, field
from types import SimpleNamespace
import time

import numpy as np

from .expr import Model, Index, A, INF
from .state import KR_SCALE, KEYS, CCY
from ..portfoliolib.tradeplan import TradePlan, empty_plan


# ============================================================================ data

@dataclass(frozen=True)
class Limit:
    """Group limit on invested value (cash instruments) as a share of assets, per label of
    an attribute.  Row group ``limit.<name>``."""
    name: str
    attr: str
    max_share: float = INF
    min_share: float = 0.0
    per_key: tuple = ()           # ((key, min_share, max_share), ...)
    exempt: tuple = ()


DEFAULT_LIMITS = (
    Limit('issuer', 'issuer', max_share=0.03, exempt=(0, 1)),
    Limit('rating', 'rating', per_key=((3, 0.0, 0.25), (2, 0.0, 0.45))),
    Limit('sector', 'sector', max_share=0.25, exempt=(0,)),
    Limit('ccy', 'ccy', per_key=((0, 0.40, 1.0),)),
)


@dataclass(frozen=True)
class Params:
    """The X-OPT mandate's numbers (same names and defaults as x-opt/optlib/mandate.py)."""
    kr_match: bool = True
    kr_tol_rel: float = 0.05
    kr_tol_abs: float = 50.0
    kr_penalty: float = 1e-4
    ladder_buffer: float = 0.10
    ladder_buckets: int = 10
    ladder_by_ccy: bool = True
    min_cash_share: float = 0.005
    vm_stress_bp: float = 150.0
    vm_buffer: str = 'net'
    limits: tuple = DEFAULT_LIMITS
    fx_exposure_max: float = 0.02
    deriv_notional_max: float = 1.0
    turnover_max: float = 0.25
    allow_sales: bool = True
    sell_granularity: str = 'group'    # 'group' (pro rata by ccy x rating x 2y band; default)
                                       # | 'unit' (per held unit)
    allow_derivatives: bool = True
    fx_conversion: bool = True
    fx_cost: float = 0.0003
    cost_weight: float = 1.0
    carry_weight: float = 0.2
    tiebreak: str = 'perturb'
    tiebreak_eps: float = 1e-6
    buy_names: int = 1                 # rule: spread each purchase over this many names (CORE-1)
    rest_tenor: tuple = (36, 84)       # rule: tenor window (months) of the remainder purchases
    max_new_names: int = 0
    lots: bool = False
    min_ticket: bool = False
    relax: tuple = (('cash', 1e6), ('kr', 1.0), ('ladder', 10.0), ('limit', 100.0),
                    ('fxexp', 100.0), ('mincash', 1000.0), ('vm', 1000.0),
                    ('turnover', 10.0), ('notional', 100.0))

    def relax_weight(self, name):
        w = 1.0
        for k, v in self.relax:
            if name == k or name.startswith(k + '.') or name.startswith(k + ' '):
                w = v
        return w


def decision_data(p, state, cands, liab, mkt):
    """Labelled index sets for one decision (no Python loop over units)."""
    fx = np.asarray(mkt.fx, float)
    C = len(fx)
    J = len(KEYS)
    hev = state.ev
    B = hev.lad.shape[2]
    nb = min(p.ladder_buckets, B)
    ccys = Index('ccys', C, attrs=dict(ccy=np.arange(C), fx=fx, cash0=np.asarray(state.cash, float),
                                       liab_v=np.asarray(liab.value_ccy, float)),
                 key='ccy', names=dict(ccy=CCY[:C]))
    krk = Index('krk', C * J, attrs=dict(ccy=np.repeat(np.arange(C), J), key=np.tile(np.arange(J), C)),
                key=('ccy', 'key'), names=dict(ccy=CCY[:C], key=KEYS))
    lad = Index('lad', C * nb, attrs=dict(ccy=np.repeat(np.arange(C), nb),
                                          bucket=np.tile(np.arange(nb), C)),
                key=('ccy', 'bucket'), names=dict(bucket=tuple(f'b{i + 1}' for i in range(nb))))
    common_cols = dict(kr=krk, lad=lad, vccy=ccys)

    def unit_attrs(ev, at, sel):
        take = (lambda x: x) if sel is None else (lambda x: x[sel])
        ccy = take(at['ccy'])
        vcash = take(ev.vcash)
        inv = vcash * fx[ccy]
        n = len(ccy)
        return dict(ccy=ccy, issuer=take(at['issuer']), rating=take(at['rating']),
                    sector=take(at['sector']), deriv=take(at['deriv']),
                    netting=take(at['netting']), kind=take(at['kind']), vcash=vcash,
                    v=take(ev.v), inv=inv, absinv=np.abs(inv), cost=take(ev.cost),
                    carry=take(ev.carry), notional=take(ev.notional), kr=take(ev.kr) * KR_SCALE,
                    lad=(take(ev.lad) if nb == B else take(ev.lad)[:, :, :nb]).reshape(n, C * nb),
                    vccy=take(ev.vccy), dvd=p.vm_stress_bp * take(ev.krd).sum(1),
                    **_stress_cols(ev, take))

    # ------------------------------------------------------------------ candidates
    ca = cands.attrs
    offer = np.asarray(cands.ev.live, bool).copy()
    if not p.allow_derivatives:
        offer &= ~ca['deriv']
    if C == 1:
        offer &= ca['kind'] != 3
    bi = np.nonzero(offer)[0]
    at = unit_attrs(cands.ev, ca, None if len(bi) == len(offer) else bi)
    at.update(row=bi, price=at['vcash'] + at['cost'] / fx[at['ccy']], hash=cands.tiehash[bi],
              lot=ca['lot'][bi].astype(float), min=ca['min'][bi].astype(float))
    cand = Index('cand', len(bi), attrs=at, cols=common_cols, label=lambda r: f'cand {bi[r]}')

    # ------------------------------------------------------------------ held units, sells
    N = len(state.q)
    at = unit_attrs(hev, state.attrs, None)
    sgn = np.sign(state.q)
    sellable = (state.free > 0) if p.allow_sales else np.zeros(N, bool)
    at.update(q=state.q.astype(float), absq=np.abs(state.q), sgn=sgn,
              free=np.asarray(state.free, float), sellable=sellable,
              proceeds=sgn * at['vcash'] * (1.0 - _haircut(hev, N)) - at['cost'] / fx[at['ccy']],
              cohort=state.cohort, row=state.row, last=state.attrs['last'],
              origin_cohort=state.attrs.get('origin_cohort', state.cohort),
              origin_row=state.attrs.get('origin_row', state.row))
    if p.sell_granularity == 'group':
        band = np.maximum(state.attrs['last'] - mkt.as_of, 0) // 24
        key = (at['ccy'] * 100 + np.maximum(at['rating'], 0)) * 1000 + band
        key = np.where(at['deriv'], -1 - np.arange(N), key)
        u, g = np.unique(key[sellable], return_inverse=True)
        grp = np.full(N, -1, np.int64)
        grp[sellable] = g
        at['grp'] = grp
        gkey = u
        sells = Index('groups', len(u), attrs=dict(grp=np.arange(len(u)), gkey=u), key='grp',
                      names=dict(grp=lambda i: _group_label(gkey[i])))
    else:
        sidx = np.full(N, -1, np.int64)
        s = np.nonzero(sellable)[0]
        sidx[s] = np.arange(len(s))
        at['sidx'] = sidx
        sells = Index('sellable', len(s), attrs=dict(sidx=np.arange(len(s)), free=at['free'][s]),
                      key='sidx', names=dict(sidx=lambda i: f'c{state.cohort[s[i]]}r{state.row[s[i]]}'))
    held = Index('held', N, attrs=at, cols=common_cols,
                 label=lambda r: f'c{state.cohort[r]}r{state.row[r]}')
    # ------------------------------------------------------------------ fx conversions
    pairs = [(i, j) for i in range(C) for j in range(C) if i != j] if p.fx_conversion else []
    pf = np.array([i for i, j in pairs], np.int64)
    pt = np.array([j for i, j in pairs], np.int64)
    fxp = Index('fxpair', len(pairs), attrs=dict(**{'from': pf, 'to': pt},
                rate=(fx[pf] / fx[pt] * (1 - p.fx_cost)) if pairs else np.zeros(0),
                cost=p.fx_cost * fx[pf] if pairs else np.zeros(0)),
                label=lambda r: f'{CCY[pf[r]]}->{CCY[pt[r]]}')
    base = float(state.q @ (hev.vcash * fx[state.attrs['ccy']]) + np.asarray(state.cash) @ fx)
    L_kr = np.asarray(liab.kr, float) * KR_SCALE
    S = _n_stress(hev)
    return SimpleNamespace(cand=cand, held=held, sells=sells, ccys=ccys, krk=krk, lad=lad,
                           fxp=fxp, C=C, J=J, nb=nb, fx=fx, base=base, L_kr=L_kr, S=S,
                           policy_buffer=float(getattr(liab, 'policy_buffer', 0.0)),
                           liab_lad=(1.0 + p.ladder_buffer) * np.asarray(liab.lad)[:, :nb],
                           as_of=int(mkt.as_of), state=state, cands=cands, mkt=mkt)


def _n_stress(ev):
    d = getattr(ev, 'dvd', None)
    return 0 if d is None else int(np.asarray(d).reshape(len(ev.v), -1).shape[1])


def _stress_cols(ev, take):
    """Per-unit change of the derivative value under each named stress (revaluation), as
    attributes dvd0, dvd1, ... (core extension: the buffer from named combined stresses)."""
    S = _n_stress(ev)
    if not S:
        return {}
    d = take(np.asarray(ev.dvd).reshape(len(ev.v), S))
    return {f'dvd{k}': d[:, k] for k in range(S)}


def _haircut(ev, n):
    h = getattr(ev, 'haircut', None)
    return np.zeros(n) if h is None else np.asarray(h, float)


def _group_label(k):
    if k < 0:
        return f'deriv{-1 - k}'
    c, rest = divmod(int(k), 100000)
    r, band = divmod(rest, 1000)
    return f'{CCY[c]},r{r},{2 * band}-{2 * band + 2}y'


# ============================================================================ the mandate

def standard_variables(m, D, p):
    """Decision blocks and the post-trade position (the user's vocabulary for the rules)."""
    V = SimpleNamespace()
    V.buy = m.var('buy', D.cand)
    if p.sell_granularity == 'group':
        V.sell = m.var('sell', D.sells, ub=1.0)                   # share of each group sold
        V.sold = V.sell.expand(D.held, key='grp', weight=A.free)   # units sold per held unit
    else:
        V.sell = m.var('sell', D.sells, ub=A.free)                 # units sold per held unit
        V.sold = V.sell.expand(D.held, key='sidx')
    V.cash = m.var('cash', D.ccys)
    V.fx = m.var('fx', D.fxp)
    V.buf = m.var('buf', Index('buffer', 1, label=('net',)))
    V.hold = m.const(D.held, D.held['q'])
    V.post = V.hold - A.sgn * V.sold + V.buy                       # signed units after trades
    V.traded = V.buy + V.sold                                       # units traded (>= 0)
    return V


def r_cash(m, D, p, V):
    m.subject_to('cash', V.cash == m.const(D.ccys, D.ccys['cash0'])
                 - (A.price * V.buy).sum(by='ccy') + (A.proceeds * V.sold).sum(by='ccy')
                 - V.fx.sum(by={'ccy': 'from'}) + (A.rate * V.fx).sum(by={'ccy': 'to'}),
                 relax=p.relax_weight('cash'))


def r_keyrates(m, D, p, V):
    if not p.kr_match:
        return
    band = p.kr_tol_rel * np.abs(D.L_kr) + p.kr_tol_abs
    m.subject_to('kr', A.kr @ V.post == m.const(D.krk, D.L_kr), soft=p.kr_penalty, band=band,
                 relax=p.relax_weight('kr'))


def r_ladder(m, D, p, V):
    if D.nb == 0:
        return
    if p.ladder_by_ccy:
        m.subject_to('ladder', A.lad @ V.post + V.cash.expand(D.lad, key='ccy')
                     >= m.const(D.lad, D.liab_lad.ravel()), relax=p.relax_weight('ladder'))
    else:
        tot = (A.lad @ V.post * np.repeat(D.fx, D.nb)).sum(by='bucket') + (A.fx * V.cash).sum()
        m.subject_to('ladder', tot >= m.const('bucket', codes=np.arange(D.nb),
                                              values=(D.liab_lad * D.fx[:, None]).sum(0)),
                     relax=p.relax_weight('ladder'))


def r_cash_floor(m, D, p, V):
    m.subject_to('mincash', (A.fx * V.cash).sum() - V.buf.sum() >= p.min_cash_share * D.base,
                 relax=p.relax_weight('mincash'))
    if D.S:
        # named combined stresses (owner's default): every stress revalues the derivatives;
        # the buffer covers the worst net margin call on the post-trade positions
        for k in range(D.S):
            stressed = (getattr(A, f'dvd{k}') * V.post).sum()
            m.subject_to(f'vm.s{k}', V.buf.sum() + stressed >= 0.0, relax=p.relax_weight('vm'))
    else:                                          # setting: linear estimate, both directions
        stressed = (A.dvd * V.post).sum()
        m.subject_to('vm.up', V.buf.sum() + stressed >= 0.0, relax=p.relax_weight('vm'))
        m.subject_to('vm.down', V.buf.sum() - stressed >= 0.0, relax=p.relax_weight('vm'))
    if D.policy_buffer > 0:                        # the portfolio's buffer policy (net / gross)
        m.subject_to('vm.policy', V.buf.sum() >= D.policy_buffer, relax=p.relax_weight('vm'))


def limit_rule(lim):
    def rule(m, D, p, V):
        e = (A.inv * V.post).sum(by=lim.attr)
        keys = e._one().codes
        bounds = {int(k): (lim.min_share, lim.max_share) for k in keys
                  if int(k) not in lim.exempt}
        for k, lo, hi in lim.per_key:
            if k in bounds:
                bounds[k] = (lo, hi)
        keep = [k for k, (lo, hi) in bounds.items() if lo > 0 or hi < INF]
        if not keep:
            return
        e = e.sel(keep)
        codes = e._one().codes
        lo = np.array([bounds[int(k)][0] for k in codes]) * D.base
        hi = np.array([bounds[int(k)][1] for k in codes]) * D.base
        m.subject_to(f'limit.{lim.name}', e, lo=lo, hi=hi, relax=p.relax_weight('limit'))
    return rule


def r_limits(m, D, p, V):
    for lim in p.limits:
        limit_rule(lim)(m, D, p, V)


def r_fx_exposure(m, D, p, V):
    if D.C < 2:
        return
    lim = p.fx_exposure_max * D.base
    e = (A.vccy @ V.post + A.fx * V.cash).drop([0])
    lv = D.ccys['liab_v'][1:]
    m.subject_to('fxexp', e, lo=lv - lim, hi=lv + lim, relax=p.relax_weight('fxexp'))


def r_turnover(m, D, p, V):
    if p.turnover_max < INF:
        m.subject_to('turnover', (A.absinv * V.traded).sum() <= p.turnover_max * D.base,
                     relax=p.relax_weight('turnover'))


def r_notional(m, D, p, V):
    if p.deriv_notional_max < INF and (D.cand['notional'].any() or D.held['notional'].any()):
        gross = m.const(D.held, D.held['absq']) - V.sold + V.buy
        m.subject_to('notional', (A.notional * gross).sum() <= p.deriv_notional_max * D.base,
                     relax=p.relax_weight('notional'))


STANDARD_RULES = (('cash', r_cash), ('key rates', r_keyrates), ('ladder', r_ladder),
                  ('cash floor', r_cash_floor), ('limits', r_limits),
                  ('fx exposure', r_fx_exposure), ('turnover', r_turnover),
                  ('notional', r_notional))


def standard_objective(m, D, p, V):
    m.minimize(cost=p.cost_weight * ((A.cost * V.traded).sum() + (A.cost * V.fx).sum()),
               carry=-p.carry_weight * (A.carry * V.post).sum())
    if p.tiebreak == 'perturb':
        m.tiebreak(V.buy, p.tiebreak_eps * (1.0 + D.cand['hash']))
    if p.max_new_names or p.lots or p.min_ticket:
        m.declare(V.buy, lot=D.cand['lot'] if p.lots else None,
                  min_ticket=D.cand['min'] if p.min_ticket else None,
                  max_names=p.max_new_names or None,
                  weight=D.cand['absinv'] + D.cand['notional'])


@dataclass(frozen=True)
class Mandate:
    params: Params = field(default_factory=Params)
    variables: object = standard_variables
    rules: tuple = STANDARD_RULES
    objective: object = standard_objective

    def with_rule(self, name, fn):
        """Add or replace the rule ``name``."""
        rs = [(k, f) for k, f in self.rules if k != name]
        return replace(self, rules=tuple(rs) + ((name, fn),) if len(rs) == len(self.rules)
                       else tuple((k, fn if k == name else f) for k, f in self.rules))

    def without(self, *names):
        return replace(self, rules=tuple((k, f) for k, f in self.rules if k not in names))

    def with_params(self, **kw):
        return replace(self, params=replace(self.params, **kw))

    def build(self, D):
        m = Model('x-opt')
        V = self.variables(m, D, self.params)
        for _, fn in self.rules:
            fn(m, D, self.params, V)
        self.objective(m, D, self.params, V)
        return m, V


def default_mandate(**kw):
    return Mandate(params=Params(**kw))


# ============================================================================ the decision

def pricing_spec(D, p, k0=300):
    c = D.cand
    obj = p.cost_weight * c['cost'] - p.carry_weight * c['carry']
    if p.tiebreak == 'perturb':
        obj = obj + p.tiebreak_eps * (1.0 + c['hash'])
    return {'buy': dict(k0=k0, score=obj / np.maximum(c['absinv'] + c['notional'], 1e-12),
                        always=c['notional'] > 0)}


def decide(mandate, state, cands, liab, mkt, *, method='lp', pricing=0, options=None,
           timings=None, time_limit=60.0, keep=False, warm=None):
    """One stateless decision -> TradePlan (the X-OPT contract)."""
    T = timings if timings is not None else {}
    p = mandate.params
    t0 = time.perf_counter()
    D = decision_data(p, state, cands, liab, mkt)
    t1 = time.perf_counter()
    m, V = mandate.build(D)
    t2 = time.perf_counter()
    T.update(data=t1 - t0, model=t2 - t1)
    sol = m.solve(method=method, pricing=pricing_spec(D, p, pricing) if pricing else None,
                  options=options, timings=T, time_limit=time_limit, warm=warm)
    t3 = time.perf_counter()
    plan = to_tradeplan(sol, m, V, D, p)
    T['extract'] = time.perf_counter() - t3
    plan.diagnostics['timings'] = dict(T)
    if keep:
        plan.diagnostics['_model'] = (m, V, D, sol)
    return plan


def to_tradeplan(sol, m, V, D, p, tol=1e-9):
    if sol.status.startswith('failed'):
        pl = empty_plan(D.as_of, D.C, status=sol.status, method=sol.method)
        return pl
    fx = D.fx
    xb = sol[V.buy]
    xs = sol.eval(V.sold)                 # units sold per held unit
    xf = sol[V.fx]
    cand, held = D.cand, D.held
    nzb = np.nonzero(xb > tol)[0]
    nzs = np.nonzero(xs > tol)[0]
    rows = cand['row'][nzb]
    o = np.argsort(rows, kind='stable')
    nzb, rows = nzb[o], rows[o]
    bu, su = xb[nzb], xs[nzs]
    sdq = -held['sgn'][nzs] * su
    bc, sc = cand['ccy'][nzb], held['ccy'][nzs]
    C = D.C
    cost = np.zeros(C)
    cash = np.zeros(C)
    np.add.at(cost, bc, bu * cand['cost'][nzb] / fx[bc])
    np.add.at(cost, sc, su * held['cost'][nzs] / fx[sc])
    np.add.at(cash, bc, -bu * cand['vcash'][nzb])
    np.add.at(cash, sc, -sdq * held['vcash'][nzs])
    fxs = np.nonzero(xf > tol)[0]
    ff, ft = D.fxp['from'][fxs], D.fxp['to'][fxs]
    fa = xf[fxs]
    fr = fx[ff] / fx[ft] if len(fxs) else np.zeros(0)
    np.add.at(cash, ff, -fa)
    np.add.at(cash, ft, fa * fr * (1.0 - p.fx_cost))
    cash -= cost
    lpcash = sol[V.cash]
    st = D.state
    diag = dict(sol.diagnostics, n_buy=int(len(rows)), n_sell=int(len(nzs)),
                n_binding=sol.n_binding, binding=sol.binding(12), soft=sol.soft_use(),
                cash_residual=float(np.max(np.abs(st.cash + cash - lpcash))))
    from .state import terms_hash  # noqa: F401  (digest below uses plain arrays)
    return TradePlan(as_of=D.as_of, status=sol.status, method=sol.method, ncur=C,
                     buy_rows=rows.astype(np.int64), buy_units=bu, buy_price=cand['v'][nzb],
                     buy_cash=cand['vcash'][nzb], buy_ccy=bc,
                     sell_cohort=held['cohort'][nzs], sell_row=held['row'][nzs], sell_units=su,
                     sell_dq=sdq, sell_price=held['v'][nzs], sell_cash=held['vcash'][nzs],
                     sell_ccy=sc, fx_from=ff, fx_to=ft, fx_amount=fa, fx_rate=fr,
                     fx_cost_rate=p.fx_cost, cost=cost, cash_delta=cash,
                     objective=sol.objective, objective_parts=dict(sol.parts), diagnostics=diag,
                     inputs_digest=digest(st.q, st.cash, D.cands.ev.v, np.asarray(D.mkt.fx)))


def digest(*arrays):
    import hashlib
    h = hashlib.blake2b(digest_size=12)
    for a in arrays:
        a = np.ascontiguousarray(a)
        h.update(str(a.dtype).encode()); h.update(str(a.shape).encode()); h.update(a.tobytes())
    return h.hexdigest()


def plan_digest(plan):
    return digest(plan.buy_rows, plan.buy_units, plan.sell_cohort, plan.sell_row,
                  plan.sell_units, plan.fx_amount, plan.cash_delta)
