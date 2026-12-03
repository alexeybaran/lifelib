"""The X-OPT mandate written in the modelling layer.

A mandate is plain data plus small functions:

    Mandate(params=Params(...),                 # numbers and switches (a frozen dataclass)
            variables=standard_variables,       # f(prob, D, p) -> V (variables, post-trade)
            rules=STANDARD_RULES,               # ((name, f(prob, D, p, V)), ...) constraints
            objective=standard_objective)       # f(prob, D, p, V) -> None (the objective)

``prob`` is an ``almopt.pulp.LpProblem``: the mandate is written in PuLP 4's vocabulary
(``prob.add_variable_dicts``, ``lpSum``, ``lpDot``, ``prob.addConstraint``) in its fast forms.
``D`` is the decision data (``decision_data``): Table tables (data columns) for candidates,
held units, sell groups, currencies, key rates and ladder buckets, and ``D.units = held |
cand`` (both instrument tables: the post-trade position is over both), built from the state,
the evaluated candidate pool, the liability target and the market.  Every function can be replaced by name
(``mandate.with_rule``, ``without``, ``replace``) -- in modelx each is a Cell of the Strategy
space.  ``decide(mandate, state, cands, liab, mkt)`` returns the X-OPT ``TradePlan``.
"""
from collections import defaultdict
from dataclasses import dataclass, replace, field
from types import SimpleNamespace
import time

import numpy as np

from . import Table, INF
from .pulp import LpProblem, LpMinimize, lpSum, lpDot
from .state import KR_SCALE, KEYS, CCY
from .tradeplan import TradePlan, empty_plan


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
    tiebreak_sells: bool = True        # X-OPT4: also sells and FX (unique optimum)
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
    ccys = Table('ccys', C, columns=dict(ccy=np.arange(C), fx=fx, cash0=np.asarray(state.cash, float),
                                       liab_v=np.asarray(liab.value_ccy, float)),
                 key='ccy', names=dict(ccy=CCY[:C]))
    krk = Table('krk', C * J, columns=dict(ccy=np.repeat(np.arange(C), J), key=np.tile(np.arange(J), C)),
                key=('ccy', 'key'), names=dict(ccy=CCY[:C], key=KEYS))
    lad = Table('lad', C * nb, columns=dict(ccy=np.repeat(np.arange(C), nb),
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
                    vccy=take(ev.vccy), dvd=p.vm_stress_bp * take(ev.krd).sum(1))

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
              lot=ca['lot'][bi].astype(float), min=ca['min'][bi].astype(float),
              asof=np.full(len(bi), int(mkt.as_of)))
    cand = Table('cand', len(bi), columns=at, cols=common_cols, label=lambda r: f'cand {bi[r]}',
                 id=('asof', 'row'))                  # a pool row is the same bond only
                                                      # within one decision date

    # ------------------------------------------------------------------ held units, sells
    N = len(state.q)
    at = unit_attrs(hev, state.attrs, None)
    sgn = np.sign(state.q)
    sellable = (state.free > 0) if p.allow_sales else np.zeros(N, bool)
    at.update(q=state.q.astype(float), absq=np.abs(state.q), sgn=sgn,
              free=np.asarray(state.free, float), sellable=sellable,
              proceeds=sgn * at['vcash'] - at['cost'] / fx[at['ccy']],
              cohort=state.cohort, row=state.row, last=state.attrs['last'])
    if p.sell_granularity == 'group':
        band = np.maximum(state.attrs['last'] - mkt.as_of, 0) // 24
        key = (at['ccy'] * 100 + np.maximum(at['rating'], 0)) * 1000 + band
        key = np.where(at['deriv'], DERIV0 + np.arange(N), key)      # derivatives: one each
        u, g = np.unique(key[sellable], return_inverse=True)
        grp = np.full(N, -1, np.int64)
        grp[sellable] = g
        at['grp'] = grp
        gkey = u
        sells = Table('groups', len(u), columns=dict(grp=np.arange(len(u)), gkey=u), key='grp',
                      names=dict(grp=lambda i: _group_label(gkey[i])), id='gkey')
    else:
        sidx = np.full(N, -1, np.int64)
        s = np.nonzero(sellable)[0]
        sidx[s] = np.arange(len(s))
        at['sidx'] = sidx
        sells = Table('sellable', len(s), columns=dict(sidx=np.arange(len(s)), free=at['free'][s],
                      cohort=state.cohort[s], row=state.row[s]), key='sidx', id=('cohort', 'row'),
                      names=dict(sidx=lambda i: f'c{state.cohort[s[i]]}r{state.row[s[i]]}'))
    held = Table('held', N, columns=at, cols=common_cols, id=('cohort', 'row'),
                 label=lambda r: f'c{state.cohort[r]}r{state.row[r]}')
    # ------------------------------------------------------------------ fx conversions
    pairs = [(i, j) for i in range(C) for j in range(C) if i != j] if p.fx_conversion else []
    pf = np.array([i for i, j in pairs], np.int64)
    pt = np.array([j for i, j in pairs], np.int64)
    fxp = Table('fxpair', len(pairs), columns=dict(**{'from': pf, 'to': pt},
                rate=(fx[pf] / fx[pt] * (1 - p.fx_cost)) if pairs else np.zeros(0),
                cost=p.fx_cost * fx[pf] if pairs else np.zeros(0)),
                label=lambda r: f'{CCY[pf[r]]}->{CCY[pt[r]]}')
    base = float(state.q @ (hev.vcash * fx[state.attrs['ccy']]) + np.asarray(state.cash) @ fx)
    L_kr = np.asarray(liab.kr, float) * KR_SCALE
    krk.columns['target'] = L_kr
    krk.columns['band'] = p.kr_tol_rel * np.abs(L_kr) + p.kr_tol_abs
    lad.columns['need'] = ((1.0 + p.ladder_buffer) * np.asarray(liab.lad)[:, :nb]).ravel()
    return SimpleNamespace(cand=cand, held=held, units=held | cand, sells=sells, ccys=ccys,
                           krk=krk, lad=lad, fxp=fxp, C=C, J=J, nb=nb, fx=fx, base=base, L_kr=L_kr,
                           liab_lad=(1.0 + p.ladder_buffer) * np.asarray(liab.lad)[:, :nb],
                           as_of=int(mkt.as_of), state=state, cands=cands, mkt=mkt)


def _hash01(codes):
    """Deterministic hash in [0, 1) of integer identities."""
    h = (np.asarray(codes, np.int64).astype(np.uint64) + np.uint64(0x9E3779B97F4A7C15))
    h = (h ^ (h >> np.uint64(30))) * np.uint64(0xBF58476D1CE4E5B9)
    h = (h ^ (h >> np.uint64(27))) * np.uint64(0x94D049BB133111EB)
    h ^= h >> np.uint64(31)
    return (h >> np.uint64(11)).astype(np.float64) / float(1 << 53)


DERIV0 = 500000                      # group codes of derivatives (each its own group)


def _group_label(k):
    if k >= DERIV0:
        return f'deriv{k - DERIV0}'
    c, rest = divmod(int(k), 100000)
    r, band = divmod(rest, 1000)
    return f'{CCY[c]},r{r},{2 * band}-{2 * band + 2}y'


# ============================================================================ the mandate

def standard_variables(prob, D, p):
    """Decision variables and the post-trade position (the vocabulary of the rules)."""
    V = SimpleNamespace()
    V.buy = prob.add_variable_dicts('buy', D.cand, lowBound=0)
    held = D.held
    if p.sell_granularity == 'group':
        V.sell = prob.add_variable_dicts('sell', D.sells, lowBound=0, upBound=1)  # share sold
        V.sold = held.free * V.sell[held.grp]           # units sold per held unit
    else:
        V.sell = prob.add_variable_dicts('sell', D.sells, lowBound=0, upBound=D.sells.free)
        V.sold = V.sell[held.sidx]
    V.cash = prob.add_variable_dicts('cash', D.ccys, lowBound=0)
    V.fx = prob.add_variable_dicts('fx', D.fxp, lowBound=0)
    V.buf = prob.add_variable('buf', lowBound=0)
    V.post = held.q - held.sgn * V.sold + V.buy      # signed units after trades (held | cand)
    V.traded = V.buy + V.sold                        # units traded (>= 0)
    return V


def r_cash(prob, D, p, V):
    c, h, f = D.cand, D.held, D.fxp
    prob.addConstraint(V.cash == D.ccys.cash0 - lpDot(c.price, V.buy, by=c.ccy)
                       + lpDot(h.proceeds, V.sold, by=h.ccy)
                       - lpSum(V.fx, by={'ccy': f['from']}) + lpDot(f.rate, V.fx, by={'ccy': f.to}),
                       'cash', relax=p.relax_weight('cash'))


def r_keyrates(prob, D, p, V):
    if not p.kr_match:
        return
    prob.addConstraint(lpDot(D.units.kr, V.post) == D.krk.target, 'kr', penalty=p.kr_penalty,
                       band=D.krk.band, relax=p.relax_weight('kr'))


def r_ladder(prob, D, p, V):
    if D.nb == 0:
        return
    if p.ladder_by_ccy:
        prob.addConstraint(lpDot(D.units.lad, V.post) + V.cash[D.lad.ccy] >= D.lad.need,
                           'ladder', relax=p.relax_weight('ladder'))
    else:
        tot = lpSum(lpDot(D.units.lad, V.post) * np.repeat(D.fx, D.nb), by=D.lad.bucket) \
            + lpDot(D.ccys.fx, V.cash)
        need = (D.liab_lad * D.fx[:, None]).sum(0)
        prob.addConstraint(tot >= dict(enumerate(need)), 'ladder',
                           relax=p.relax_weight('ladder'))


def r_cash_floor(prob, D, p, V):
    prob.addConstraint(lpDot(D.ccys.fx, V.cash) - V.buf >= p.min_cash_share * D.base,
                       'mincash', relax=p.relax_weight('mincash'))
    stressed = lpDot(D.units.dvd, V.post)            # VM change under the stress, net
    prob.addConstraint(V.buf + stressed >= 0.0, 'vm.up', relax=p.relax_weight('vm'))
    prob.addConstraint(V.buf - stressed >= 0.0, 'vm.down', relax=p.relax_weight('vm'))


def limit_rule(lim):
    def rule(prob, D, p, V):
        e = lpDot(D.units.inv, V.post, by=D.units[lim.attr]).drop(lim.exempt)
        if lim.max_share == INF and lim.min_share <= 0:          # only the listed labels
            e = e.sel([k for k, lo, hi in lim.per_key])
        lo = defaultdict(lambda: lim.min_share * D.base,
                         {k: lo * D.base for k, lo, hi in lim.per_key})
        hi = defaultdict(lambda: lim.max_share * D.base,
                         {k: hi * D.base for k, lo, hi in lim.per_key})
        prob.addConstraint(e.between(lo, hi), f'limit.{lim.name}',
                           relax=p.relax_weight('limit'))
    return rule


def r_limits(prob, D, p, V):
    for lim in p.limits:
        limit_rule(lim)(prob, D, p, V)


def r_fx_exposure(prob, D, p, V):
    if D.C < 2:
        return
    lim = p.fx_exposure_max * D.base
    e = (lpDot(D.units.vccy, V.post) + D.ccys.fx * V.cash).drop([0])   # all but the first ccy
    prob.addConstraint(e.between(D.ccys.liab_v - lim, D.ccys.liab_v + lim), 'fxexp',
                       relax=p.relax_weight('fxexp'))


def r_turnover(prob, D, p, V):
    if p.turnover_max < INF:
        prob.addConstraint(lpDot(D.units.absinv, V.traded) <= p.turnover_max * D.base,
                           'turnover', relax=p.relax_weight('turnover'))


def r_notional(prob, D, p, V):
    if p.deriv_notional_max < INF and (D.cand.notional.any() or D.held.notional.any()):
        gross = D.held.absq - V.sold + V.buy
        prob.addConstraint(lpDot(D.units.notional, gross) <= p.deriv_notional_max * D.base,
                           'notional', relax=p.relax_weight('notional'))


STANDARD_RULES = (('cash', r_cash), ('key rates', r_keyrates), ('ladder', r_ladder),
                  ('cash floor', r_cash_floor), ('limits', r_limits),
                  ('fx exposure', r_fx_exposure), ('turnover', r_turnover),
                  ('notional', r_notional))


def standard_objective(prob, D, p, V):
    prob.setObjective(cost=p.cost_weight * (lpDot(D.units.cost, V.traded)
                                            + lpDot(D.fxp.cost, V.fx)),
                      carry=-p.carry_weight * lpDot(D.units.carry, V.post))
    if p.tiebreak == 'perturb':
        prob.tieBreak(V.buy, p.tiebreak_eps * (1.0 + D.cand.hash))
        if p.tiebreak_sells:                     # order-free perturbation of sells and FX too
            s = D.sells
            sid = s.ids if s.ids is not None else s.codes
            prob.tieBreak(V.sell, p.tiebreak_eps * (1.0 + _hash01(sid)))
            prob.tieBreak(V.fx, p.tiebreak_eps * (1.0 + _hash01(D.fxp['from'] * 64 + D.fxp.to)))
    if p.max_new_names or p.lots or p.min_ticket:
        prob.discrete(V.buy, lot=D.cand.lot if p.lots else None,
                      minTicket=D.cand['min'] if p.min_ticket else None,
                      maxNames=p.max_new_names or None,
                      weight=D.cand.absinv + D.cand.notional)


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
        prob = LpProblem('x-opt', LpMinimize)
        V = self.variables(prob, D, self.params)
        for _, fn in self.rules:
            fn(prob, D, self.params, V)
        self.objective(prob, D, self.params, V)
        return prob, V


def default_mandate(**kw):
    return Mandate(params=Params(**kw))


# ============================================================================ the decision

def pricing_spec(D, p, k0=300):
    c = D.cand.columns                       # plain arrays (internal numerics)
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
    from .solve import solve_model
    sol = solve_model(m, method=method, pricing=pricing_spec(D, p, pricing) if pricing else None,
                      options=options, timings=T, time_limit=time_limit, warm=warm)
    m._take(sol, strong=False)              # PuLP's view, without a problem <-> solution cycle
    t3 = time.perf_counter()
    plan = to_tradeplan(sol, m, V, D, p)
    T['extract'] = time.perf_counter() - t3
    plan.diagnostics['timings'] = dict(T)
    if keep:
        plan.diagnostics['_model'] = (m, V, D, sol)
    return plan


class Decider:
    """Repeated decisions with one mandate: the same contract as ``decide`` (state, pool,
    liabilities, market in; TradePlan out), with an explicit reproducibility setting.

    ``reproducibility='exact'``: every decision is a cold one-shot solve, bit-equal to
    ``decide`` (mode 'cold').  ``'fast'`` (the default): the model is updated in place and
    re-solved from the previous basis (mode 'warm', ``almopt.Session``), with column pricing
    when ``pricing`` = k0 > 0.  Fast plans equal the cold plan to ~1e-8, not bit for bit: another
    starting basis and pivot path reach the same optimum with different rounding (and, where
    the optimum is not unique within the tie-break, possibly another optimal vertex).
    ``mode`` overrides the setting: 'cold' | 'reuse' | 'warm'."""

    def __init__(self, mandate, *, reproducibility='fast', mode=None, pricing=0, options=None,
                 time_limit=60.0):
        from .session import Session
        if reproducibility not in ('exact', 'fast'):
            raise ValueError(f"reproducibility must be 'exact' or 'fast', not {reproducibility!r}")
        self.reproducibility = reproducibility
        self.mode = mode or ('cold' if reproducibility == 'exact' else 'warm')
        self.mandate, self.pricing = mandate, pricing
        self.session = Session(self._build, mode=self.mode, options=options,
                               time_limit=time_limit)

    def _build(self, D):
        m, m.V = self.mandate.build(D)
        return m

    def decide(self, state, cands, liab, mkt, *, changing=None, timings=None, keep=False):
        T = timings if timings is not None else {}
        p = self.mandate.params
        t0 = time.perf_counter()
        D = decision_data(p, state, cands, liab, mkt)
        T['data'] = time.perf_counter() - t0
        spec = (lambda m: pricing_spec(D, p, self.pricing)) if self.pricing else None
        sol = self.session.solve(D, pricing=spec, changing=changing, timings=T)
        t3 = time.perf_counter()
        plan = to_tradeplan(sol, sol.m, sol.m.V, D, p)
        T['extract'] = time.perf_counter() - t3
        plan.diagnostics['timings'] = dict(T)
        if keep:
            plan.diagnostics['_model'] = (sol.m, sol.m.V, D, sol)
        return plan


def to_tradeplan(sol, m, V, D, p, tol=1e-9):
    if sol.status.startswith('failed'):
        pl = empty_plan(D.as_of, D.C, status=sol.status, method=sol.method)
        return pl
    fx = D.fx
    xb = sol[V.buy]
    xs = sol.eval(V.sold)                 # units sold per held unit
    xf = sol[V.fx]
    cand, held = D.cand.columns, D.held.columns        # plain arrays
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
