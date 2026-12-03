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

CORE-1 additions (each marked ``CORE-1``): margin rows per named stress (``vm.s{k}``, net, or
``vm.g{k}`` over per-netting-set calls, gross) on the post-trade positions; the liquidity floor
of the decision inputs (``liab.floor``, excluding the buffer) in place of ``min_cash_share``,
and the fixed buffer (``liab.buffer``) when there are no stress columns; the sale haircut in
sale proceeds; held units identified by their stable origin ids (``Index(id=)``, hence the
sells' tie-break), so merging cohorts cannot change a plan; the reporting currency and the
currency names from the market (``mkt.reporting``, ``mkt.currencies``); a cash-drag term
(``Params.cash_drag``).
"""
from dataclasses import dataclass, replace, field
from types import SimpleNamespace
import time

import numpy as np

from . import Model, Index, A, INF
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
    turnover_max: float = 0.25          # X-OPT; CORE-1 model default: none (INF)
    allow_sales: bool = True
    sell_granularity: str = 'group'    # 'group' (pro rata by ccy x rating x 2y band; default)
                                       # | 'unit' (per held unit)
    allow_derivatives: bool = True
    # the rule's key-rate rebalancing (fourth round, owner: "key rates are cheap to match with
    # rate swaps"): 'swaps' -- no bond sold for key rates; the swap overlay closes a gap beyond
    # the band within the notional limit and the margin room, bonds sold (reported) only for
    # what it cannot close; 'bonds' -- the earlier rule (bonds nearest the key sold first)
    kr_rebalance: str = 'swaps'
    overlay_rounds: int = 6             # the rule's final overlay, at most (ninth check m2)
    fx_conversion: bool = True
    fx_cost: float = 0.0003
    cost_weight: float = 1.0
    bidoffer_mult: float = 1.0         # CORE-1 (owner, 2026-12-03): scales the bid-offer terms of
                                       # the objective (sensitivity); cash is never scaled
    carry_weight: float = 0.2
    tiebreak: str = 'perturb'
    tiebreak_eps: float = 1e-6
    tiebreak_sells: bool = True        # X-OPT4: also sells and FX (unique optimum)
    # CORE-1, sixth check: the perturbation is below the solver's tolerance, so plans the
    # solver cannot tell apart were picked by its pivoting; the optimal face is ordered by
    # stable keys instead (solve.lex_pass)
    tiebreak_lex: bool = True
    max_new_names: int = 0
    buy_names: int = 1                 # CORE-1, rule: spread each purchase over this many names
    rest_tenor: tuple = (36, 84)       # CORE-1, rule: tenor window (months) of the remainder
    sell_pro_rata: bool = False        # CORE-1 (owner's question 1, a setting): the LP sells
                                       # every cash-instrument sell group at one common share
    tenor_max_share: float = INF       # CORE-1 (question 1): no tenor band takes more than
    tenor_bands: tuple = (24, 60, 120, 240)   # this share of the decision's purchases
    cash_drag: float = 0.0             # CORE-1: objective weight per unit of liquidity kept
                                       # (reporting): the LP reinvests above floor + buffer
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
    rep = int(getattr(mkt, 'reporting', 0))                  # CORE-1: not assumed to be 0
    cnames = tuple(getattr(mkt, 'currencies', ()) or CCY[:C])
    sc = float(getattr(liab, 'sweep_cost', 0.0))
    fxliq = fx * np.where(np.arange(C) == int(getattr(mkt, 'reporting', 0)), 1.0, 1.0 - sc)
    ccys = Index('ccys', C, attrs=dict(ccy=np.arange(C), fx=fx, fxliq=fxliq,
                                       cash0=np.asarray(state.cash, float),
                                       liab_v=np.asarray(liab.value_ccy, float)),
                 key='ccy', names=dict(ccy=cnames))
    krk = Index('krk', C * J, attrs=dict(ccy=np.repeat(np.arange(C), J), key=np.tile(np.arange(J), C)),
                key=('ccy', 'key'), names=dict(ccy=cnames, key=KEYS))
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
                    cost_cash=take(np.asarray(getattr(ev, 'cost_cash', ev.cost), float)),
                    cost_deriv=take(np.asarray(getattr(ev, 'cost_deriv', np.zeros(len(ev.v))),
                                               float)),
                    deriv_only=take(np.asarray(getattr(ev, 'deriv_only',
                                                       np.zeros(len(ev.v), bool)), bool)),
                    carry=take(ev.carry), notional=take(ev.notional), kr=take(ev.kr) * KR_SCALE,
                    lad=(take(ev.lad) if nb == B else take(ev.lad)[:, :, :nb]).reshape(n, C * nb),
                    vccy=take(ev.vccy), dvd=p.vm_stress_bp * take(ev.krd).sum(1),
                    wcf=take(np.asarray(getattr(ev, 'wcf', None) if getattr(ev, 'wcf', None)
                                        is not None else np.zeros(len(ev.v)), float)),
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
    ten = np.asarray(cands.book.u_tenor)[bi] if hasattr(cands, 'book') else np.zeros(len(bi))
    at.update(tband=np.searchsorted(np.asarray(p.tenor_bands), ten, side='left').astype(np.int64),
              row=bi, price=at['vcash'] + at['cost'] / fx[at['ccy']], hash=cands.tiehash[bi],
              idkey=np.asarray(getattr(cands, 'idkey', cands.tiehash))[bi],
              lot=ca['lot'][bi].astype(float), min=ca['min'][bi].astype(float),
              asof=np.full(len(bi), int(mkt.as_of)))
    cand = Index('cand', len(bi), attrs=at, cols=common_cols, label=lambda r: f'cand {bi[r]}',
                 id=('asof', 'row'))                  # a pool row is the same bond only
                                                      # within one decision date

    # ------------------------------------------------------------------ held units, sells
    N = len(state.q)
    at = unit_attrs(hev, state.attrs, None)
    sgn = np.sign(state.q)
    sellable = (state.free > 0) if p.allow_sales else np.zeros(N, bool)
    oc = np.asarray(state.attrs.get('origin_cohort', state.cohort), np.int64)   # CORE-1
    orow = np.asarray(state.attrs.get('origin_row', state.row), np.int64)
    at.update(q=state.q.astype(float), absq=np.abs(state.q), sgn=sgn,
              free=np.asarray(state.free, float), sellable=sellable,
              # CORE-1: the sale haircut is not received
              proceeds=sgn * at['vcash'] * (1.0 - _haircut(hev, N)) - at['cost'] / fx[at['ccy']],
              cohort=state.cohort, row=state.row, last=state.attrs['last'],
              origin_cohort=oc, origin_row=orow, hc=_haircut(hev, N))
    if p.sell_granularity == 'group':
        band = np.maximum(state.attrs['last'] - mkt.as_of, 0) // 24
        key = (at['ccy'] * 100 + np.maximum(at['rating'], 0)) * 1000 + band
        # derivatives: one group each, keyed by the unit's identity (its origin cohort and
        # row; seventh check m7: it was its position in the held table)
        key = np.where(at['deriv'], deriv_group_key(oc, orow), key)
        u, g = np.unique(key[sellable], return_inverse=True)
        grp = np.full(N, -1, np.int64)
        grp[sellable] = g
        at['grp'] = grp
        gkey = u
        sells = Index('groups', len(u), attrs=dict(grp=np.arange(len(u)), gkey=u), key='grp',
                      names=dict(grp=lambda i: _group_label(gkey[i])), id='gkey')
    else:
        sidx = np.full(N, -1, np.int64)
        s = np.nonzero(sellable)[0]
        sidx[s] = np.arange(len(s))
        at['sidx'] = sidx
        sells = Index('sellable', len(s), attrs=dict(sidx=np.arange(len(s)), free=at['free'][s],
                      cohort=state.cohort[s], row=state.row[s], origin_cohort=oc[s],
                      origin_row=orow[s]), key='sidx', id=('origin_cohort', 'origin_row'),
                      names=dict(sidx=lambda i: f'c{state.cohort[s[i]]}r{state.row[s[i]]}'))
    held = Index('held', N, attrs=at, cols=common_cols, id=('origin_cohort', 'origin_row'),
                 label=lambda r: f'c{state.cohort[r]}r{state.row[r]}')
    # ------------------------------------------------------------------ fx conversions
    pairs = [(i, j) for i in range(C) for j in range(C) if i != j] if p.fx_conversion else []
    pf = np.array([i for i, j in pairs], np.int64)
    pt = np.array([j for i, j in pairs], np.int64)
    fxp = Index('fxpair', len(pairs), attrs=dict(**{'from': pf, 'to': pt},
                rate=(fx[pf] / fx[pt] * (1 - p.fx_cost)) if pairs else np.zeros(0),
                cost=p.fx_cost * fx[pf] if pairs else np.zeros(0)),
                label=lambda r: f'{cnames[pf[r]]}->{cnames[pt[r]]}')
    base = float(state.q @ (hev.vcash * fx[state.attrs['ccy']]) + np.asarray(state.cash) @ fx)
    L_kr = np.asarray(liab.kr, float) * KR_SCALE
    krk.attrs['target'] = L_kr
    krk.attrs['band'] = p.kr_tol_rel * np.abs(L_kr) + p.kr_tol_abs
    lad.attrs['need'] = ((1.0 + p.ladder_buffer) * np.asarray(liab.lad)[:, :nb]).ravel()
    S = _n_stress(hev)
    nets = max(int(np.max(at['netting'], initial=-1)), int(np.max(cand['netting'], initial=-1))) + 1
    floor = getattr(liab, 'floor', None)
    fl = p.min_cash_share * base if floor is None else float(floor)
    liq0 = float(np.asarray(state.cash, float) @ fxliq)
    pre = _pre_buffer(at, S, liab)
    tov = turnover_limits(p, base, liq0, fl, pre)
    return SimpleNamespace(forced_need=tov['forced_need'],
                           turnover=tov, pre_buffer=pre, cand=cand, held=held, sells=sells, ccys=ccys, krk=krk, lad=lad,
                           fxp=fxp, C=C, J=J, nb=nb, fx=fx, base=base, L_kr=L_kr, rep=rep, S=S,
                           # CORE-1: the decision's liquidity floor (excluding the buffer), the
                           # fixed buffer used when there are no stress columns, its mode
                           floor=None if floor is None else float(floor),
                           buffer=float(getattr(liab, 'buffer', 0.0)),
                           buffer_mode=getattr(liab, 'buffer_mode', 'net'),
                           # CORE-1 (second review N1): the cash-flow bracket of the post-trade
                           # book -- the window's constant cash flow; None: no bracket
                           window=getattr(liab, 'window', None),
                           cap_gains=bool(getattr(liab, 'cap_gains', False)),
                           nets=Index('nets', nets, attrs=dict(netting=np.arange(nets)),
                                      key='netting'), currencies=cnames,
                           liab_lad=(1.0 + p.ladder_buffer) * np.asarray(liab.lad)[:, :nb],
                           as_of=int(mkt.as_of), state=state, cands=cands, mkt=mkt)


def _pre_buffer(at, S, liab):
    """The buffer of the positions held before the decision, as the floor contract defines
    it (the cash-flow bracket with a window, else the stressed margin, else the fixed buffer)."""
    q = at['q']
    win = getattr(liab, 'window', None)
    mode = getattr(liab, 'buffer_mode', 'net')
    agg = []
    for k in range(S):
        dv = q * at[f'dvd{k}']
        ns = at['netting']
        ok = ns >= 0
        by = np.bincount(ns[ok], dv[ok]) if ok.any() else np.zeros(0)
        agg.append(float(by.sum()) if mode == 'net' else float(np.minimum(by, 0.0).sum()))
    worst = min(agg) if agg else 0.0
    if win is not None:
        if getattr(liab, 'cap_gains', False):
            worst = min(worst, 0.0)
        return max(0.0, -(float(win) + float(q @ at['wcf']) + worst))
    if S:
        return max(0.0, -worst)
    return float(getattr(liab, 'buffer', 0.0))


def turnover_limits(p, base, liq0, floor, pre_buffer):
    """THE turnover definition (third review F2, as the owner decided 2026-12-03; one place,
    read by the LP's rows and the rule's book alike).

    * **turnover** of a decision is the matched part of its trades, ``min(sales, purchases)``
      (the owner: "20$ sales with 15$ purchases means $15 turnover"), invested value in
      reporting currency; it is REPORTED, not capped (``turnover_report``);
    * what restrains trading is the bid-offer in the objective (bonds and derivatives, both
      directions; ``standard_objective``), not a turnover limit;
    * an optional cap, ``turnover_max`` (default: none), in the linear form 'traded':
      discretionary sales + purchases <= ``turnover_max`` x assets; sales forced by the floor
      + buffer (``forced_need`` = max(0, floor + buffer of the book held - liquidity)) are
      exempt.  Derivatives do not count (their notional is governed by
      ``deriv_notional_max``)."""
    cap = p.turnover_max * base if p.turnover_max < INF else INF
    forced = max(0.0, floor + pre_buffer - liq0)
    return dict(base=float(base), cap=float(cap), forced_need=float(forced))


def turnover_report(D, sold, bought, forced=None, bidoffer=None):
    """Per decision (owner, 2026-12-03): sales, purchases (invested value of cash
    instruments, reporting; derivatives apart, with their traded notional), turnover =
    min(sales, purchases), the sales forced by floor + buffer (min(sales, ``forced_need``),
    one definition for the rule and the LP; fourth review m6), the bid-offer paid (bonds and
    derivatives), each also as a share of the base.  ``sold`` [n_held] units, ``bought``
    [n_cand] units."""
    tv = D.turnover
    h, c = D.held, D.cand
    sold = np.asarray(sold, float)
    bought = np.asarray(bought, float)
    hc = ~h['deriv'] if h.n else np.zeros(0, bool)
    cc = ~c['deriv'] if c.n else np.zeros(0, bool)
    s = float(sold[hc] @ h['absinv'][hc]) if h.n else 0.0
    b = float(bought[cc] @ c['absinv'][cc]) if c.n else 0.0
    dn = (float(sold @ h['notional']) if h.n else 0.0) + (float(bought @ c['notional'])
                                                          if c.n else 0.0)
    if bidoffer is None:
        bo_b = (float(sold @ h['cost_cash']) if h.n else 0.0) + (float(bought @ c['cost_cash'])
                                                                 if c.n else 0.0)
        bo_d = (float(sold @ h['cost_deriv']) if h.n else 0.0) + (float(bought @ c['cost_deriv'])
                                                                  if c.n else 0.0)
    else:
        bo_b, bo_d = bidoffer
    f = min(s, tv['forced_need']) if forced is None else float(min(forced, s))
    base = max(tv['base'], 1e-300)
    to = min(s, b)
    return dict(tv, sales=s, purchases=b, turnover=to, forced_sales=f,
                discretionary_sales=s - f, deriv_notional_traded=dn,
                bidoffer_bonds=bo_b, bidoffer_derivs=bo_d,
                sales_share=s / base, purchases_share=b / base, turnover_share=to / base,
                bidoffer_share=(bo_b + bo_d) / base)


def _hash01(codes):
    """Deterministic hash in [0, 1) of integer identities."""
    h = (np.asarray(codes, np.int64).astype(np.uint64) + np.uint64(0x9E3779B97F4A7C15))
    h = (h ^ (h >> np.uint64(30))) * np.uint64(0xBF58476D1CE4E5B9)
    h = (h ^ (h >> np.uint64(27))) * np.uint64(0x94D049BB133111EB)
    h ^= h >> np.uint64(31)
    return (h >> np.uint64(11)).astype(np.float64) / float(1 << 53)


# group codes of derivatives (each its own group): DERIV0 + ((origin cohort + COH0) << 24) +
# origin row, above every bond group code ((ccy x 100 + rating) x 1000 + band); the cohort is
# offset by COH0 so an opening cohort (negative ids) stays above DERIV0 (eighth check m-1)
DERIV0 = 1 << 60
COH0 = 1 << 20


def deriv_group_key(oc, orow):
    oc, orow = np.asarray(oc, np.int64), np.asarray(orow, np.int64)
    if np.any(oc <= -COH0) or np.any(oc >= COH0) or np.any(orow < 0) or np.any(orow >= 1 << 24):
        raise ValueError('derivative group key: origin cohort or row out of range')
    return DERIV0 + ((oc + COH0) << 24) + orow


def _n_stress(ev):
    """CORE-1: number of named-stress columns of ``ev.dvd`` ([n, S]; 0 without)."""
    d = getattr(ev, 'dvd', None)
    if d is None or np.ndim(d) < 2:
        return 0
    return int(np.asarray(d).shape[1])


def _stress_cols(ev, take):
    """CORE-1: per-unit change of the derivative value under each named stress (revaluation),
    as attributes dvd0, dvd1, ..."""
    S = _n_stress(ev)
    if not S:
        return {}
    d = take(np.asarray(ev.dvd, float))
    return {f'dvd{k}': d[:, k] for k in range(S)}


def _haircut(ev, n):
    """CORE-1: share of the sale proceeds not received, per held unit."""
    h = getattr(ev, 'haircut', None)
    return np.zeros(n) if h is None else np.broadcast_to(np.asarray(h, float), (n,))


def _group_label(k):
    if k >= DERIV0:
        oc, orow = divmod(int(k) - DERIV0, 1 << 24)
        return f'deriv c{oc - COH0}r{orow}'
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
    m.subject_to('kr', A.kr @ V.post == m.const(D.krk, A.target), soft=p.kr_penalty,
                 band=A.band, relax=p.relax_weight('kr'))


def r_ladder(m, D, p, V):
    if D.nb == 0:
        return
    if p.ladder_by_ccy:
        m.subject_to('ladder', A.lad @ V.post + V.cash.expand(D.lad, key='ccy')
                     >= m.const(D.lad, A.need), relax=p.relax_weight('ladder'))
    else:
        tot = (A.lad @ V.post * np.repeat(D.fx, D.nb)).sum(by='bucket') + (A.fx * V.cash).sum()
        m.subject_to('ladder', tot >= m.const('bucket', codes=np.arange(D.nb),
                                              values=(D.liab_lad * D.fx[:, None]).sum(0)),
                     relax=p.relax_weight('ladder'))


def r_cash_floor(m, D, p, V):
    """Liquidity after the plan (every currency, reporting) >= floor + margin buffer.
    CORE-1: the floor is the decision's (``D.floor``, which excludes the buffer) when given,
    else X-OPT's ``min_cash_share`` of assets.  The buffer is the worst named stress revalued
    on the post-trade positions -- net across netting sets (rows ``vm.s{k}``) or gross
    (per-netting-set calls ``call{k}``, rows ``vm.n{k}`` and ``vm.g{k}``) -- when the inputs
    carry stress columns, else the fixed buffer of the inputs (``vm.fixed``); X-OPT's linear
    estimate (``vm.up`` / ``vm.down``) only when neither is given.

    With the cash-flow bracket (``D.window``; second review N1) the buffer is that of the
    POST-trade book, linear in the units: ``buf >= -(window + wcf . post + agg_k(dvd_k . post))``
    for each named stress k (net: the sum over netting sets; gross: minus the calls
    ``call{k}`` per netting set), and ``buf >= -(window + wcf . post)`` without stresses or
    with ``cap_gains``; ``buf >= 0`` (the variable's bound).  The operating cash (the floor) is
    the decision's number: 2% of the total portfolio, which trades change only by their
    costs."""
    floor = p.min_cash_share * D.base if D.floor is None else D.floor
    # CORE-1: liquidity counts foreign cash at the model's sweep rate (``fxliq``)
    w = A.fx if D.floor is None else A.fxliq
    m.subject_to('mincash', (w * V.cash).sum() - V.buf.sum() >= floor,
                 relax=p.relax_weight('mincash'))
    if D.window is not None:
        cf = (A.wcf * V.post).sum()
        for k in range(D.S):
            dv = getattr(A, f'dvd{k}')
            if D.buffer_mode == 'gross':
                g = m.var(f'call{k}', D.nets)
                m.subject_to(f'vm.n{k}', g + (dv * V.post).sum(by='netting') >= 0.0,
                             relax=p.relax_weight('vm'))
                m.subject_to(f'vm.b{k}', V.buf.sum() + cf - g.sum() >= -D.window,
                             relax=p.relax_weight('vm'))
            else:
                m.subject_to(f'vm.b{k}', V.buf.sum() + cf + (dv * V.post).sum() >= -D.window,
                             relax=p.relax_weight('vm'))
        if not D.S or D.cap_gains:
            m.subject_to('vm.cf', V.buf.sum() + cf >= -D.window, relax=p.relax_weight('vm'))
        return
    if D.S:
        for k in range(D.S):
            dv = getattr(A, f'dvd{k}')
            if D.buffer_mode == 'gross':
                g = m.var(f'call{k}', D.nets)                 # call per netting set, >= 0
                m.subject_to(f'vm.n{k}', g + (dv * V.post).sum(by='netting') >= 0.0,
                             relax=p.relax_weight('vm'))
                m.subject_to(f'vm.g{k}', V.buf.sum() - g.sum() >= 0.0,
                             relax=p.relax_weight('vm'))
            else:
                m.subject_to(f'vm.s{k}', V.buf.sum() + (dv * V.post).sum() >= 0.0,
                             relax=p.relax_weight('vm'))
    elif D.floor is not None:
        if D.buffer > 0:
            m.subject_to('vm.fixed', V.buf.sum() >= D.buffer, relax=p.relax_weight('vm'))
    else:
        stressed = (A.dvd * V.post).sum()              # VM change under the stress, net
        m.subject_to('vm.up', V.buf.sum() + stressed >= 0.0, relax=p.relax_weight('vm'))
        m.subject_to('vm.down', V.buf.sum() - stressed >= 0.0, relax=p.relax_weight('vm'))


def limit_rule(lim):
    def rule(m, D, p, V):
        e = (A.inv * V.post).sum(by=lim.attr).drop(lim.exempt)
        if lim.max_share == INF and lim.min_share <= 0:          # only the listed labels
            e = e.sel([k for k, lo, hi in lim.per_key])
        lo = m.const(lim.attr, {k: lo for k, lo, hi in lim.per_key}, default=lim.min_share)
        hi = m.const(lim.attr, {k: hi for k, lo, hi in lim.per_key}, default=lim.max_share)
        m.subject_to(f'limit.{lim.name}', e.between(lo * D.base, hi * D.base),
                     relax=p.relax_weight('limit'))
    return rule


def r_limits(m, D, p, V):
    for lim in p.limits:
        limit_rule(lim)(m, D, p, V)


def r_fx_exposure(m, D, p, V):
    if D.C < 2:
        return
    lim = p.fx_exposure_max * D.base
    e = (A.vccy @ V.post + A.fx * V.cash).drop([D.rep])      # every currency but the reporting
    m.subject_to('fxexp', e.between(A.liab_v - lim, A.liab_v + lim),
                 relax=p.relax_weight('fxexp'))


def r_turnover(m, D, p, V):
    """The optional turnover cap (``turnover_limits``; default none): discretionary sales +
    purchases of cash instruments <= cap (forced sales exempt: the row's bound is cap +
    ``forced_need``)."""
    if p.turnover_max >= INF:
        return
    tv = D.turnover                       # the one definition (turnover_limits)
    # absinv is the cash-instrument value: a derivative-only unit adds nothing
    m.subject_to('turnover', (A.absinv * V.traded).sum() <= tv['cap'] + tv['forced_need'],
                 relax=p.relax_weight('turnover'))


def r_notional(m, D, p, V):
    if p.deriv_notional_max < INF and (D.cand['notional'].any() or D.held['notional'].any()):
        gross = m.const(D.held, D.held['absq']) - V.sold + V.buy
        m.subject_to('notional', (A.notional * gross).sum() <= p.deriv_notional_max * D.base,
                     relax=p.relax_weight('notional'))


def r_names(m, D, p, V):
    """CORE-1: ``buy_names`` (the rule's diversification setting) for the LP too -- no
    purchase may exceed 1 / buy_names of the decision's purchases (so they spread over at
    least ``buy_names`` candidates).

    The purchase total is one auxiliary variable ``buytot`` (row ``names.tot``: buytot = the
    sum of purchases), so each candidate's row is ``absinv_i buy_i - buytot / buy_names <= 0``
    with two non-zeros (CORE-1 second review, N3: the total written into every row made the
    rows O(n_cand^2) dense)."""
    if p.buy_names <= 1 or not D.cand.n:
        return
    tot = m.var('buytot', Index('buytotal', 1, label=('all',)))
    m.subject_to('names.tot', tot.sum() - (A.absinv * V.buy).sum() == 0.0,
                 relax=INF)                    # a definition: never relaxed (third review m6)
    m.subject_to('names', A.absinv * V.buy - tot.sum().expand(D.cand, key='ccy',
                                                                weight=1.0 / p.buy_names)
                 <= 0.0, relax=p.relax_weight('names'))


def r_sell_pro_rata(m, D, p, V):
    """CORE-1 setting ``sell_pro_rata``: every cash-instrument sell group (or sellable unit)
    sold at one common share ``sellshare`` of its free units -- the rule's pro-rata sale mode
    for the LP (derivatives apart)."""
    if not p.sell_pro_rata or not D.sells.n:
        return
    s = m.var('sellshare', Index('sellshare', 1, label=('all',)), ub=1.0)
    if p.sell_granularity == 'group':
        cash_groups = D.sells['gkey'] < DERIV0
        m.subject_to('prorata', (V.sell - s.sum().expand(D.sells, key='grp')).where(cash_groups)
                     == 0.0, relax=p.relax_weight('prorata'))
    else:
        cash_units = ~D.held['deriv'][np.nonzero(D.held['sellable'])[0]]
        m.subject_to('prorata', (V.sell - s.sum().expand(D.sells, key='sidx', weight=A.free))
                     .where(cash_units) == 0.0, relax=p.relax_weight('prorata'))


def r_tenor_spread(m, D, p, V):
    """CORE-1 setting ``tenor_max_share``: the purchases in each tenor band (remaining months
    over ``tenor_bands``) at most this share of the decision's purchases (one auxiliary total;
    two non-zeros per candidate)."""
    if p.tenor_max_share >= INF or not D.cand.n:
        return
    nb = len(p.tenor_bands) + 1
    bands = Index('tbands', nb, attrs=dict(tband=np.arange(nb)), key='tband')
    tot = m.var('buytot.t', Index('buytotal.t', 1, label=('all',)))
    m.subject_to('tenor.tot', tot.sum() - (A.absinv * V.buy).sum() == 0.0,
                 relax=INF)                    # a definition: never relaxed
    m.subject_to('tenor', (A.absinv * V.buy).sum(by='tband')
                 - tot.sum().expand(bands, key='tband', weight=p.tenor_max_share) <= 0.0,
                 relax=p.relax_weight('tenor'))


STANDARD_RULES = (('cash', r_cash), ('key rates', r_keyrates), ('ladder', r_ladder),
                  ('cash floor', r_cash_floor), ('limits', r_limits),
                  ('fx exposure', r_fx_exposure), ('turnover', r_turnover),
                  ('notional', r_notional), ('names', r_names),
                  ('sell pro rata', r_sell_pro_rata), ('tenor spread', r_tenor_spread))


def standard_objective(m, D, p, V):
    # the bid-offer, bonds and derivatives separately, both directions (owner, 2026-12-03:
    # "all trading incurs penalty"); each instrument's own half-spread, once: a bond's is also
    # its cash (in the price paid / proceeds), a derivative's its off-mid strike or
    # termination; FX conversions at their cost
    k = p.cost_weight * p.bidoffer_mult
    terms = dict(bidoffer_bonds=k * (A.cost_cash * V.traded).sum(),
                 bidoffer_derivs=k * (A.cost_deriv * V.traded).sum(),
                 # FX conversion is a trade too (fourth review m5): scaled alike
                 fx_cost=k * (A.cost * V.fx).sum(),
                 carry=-p.carry_weight * (A.carry * V.post).sum())
    if p.cash_drag:                              # CORE-1: liquidity kept costs its drag
        terms['cash_drag'] = p.cash_drag * (A.fx * V.cash).sum()
    m.minimize(**terms)
    if p.tiebreak == 'perturb':
        m.tiebreak(V.buy, p.tiebreak_eps * (1.0 + D.cand['hash']))
        if p.tiebreak_sells:                     # order-free perturbation of sells and FX too
            s = D.sells
            sid = s.ids if s.ids is not None else s.codes
            m.tiebreak(V.sell, p.tiebreak_eps * (1.0 + _hash01(sid)))
            m.tiebreak(V.fx, p.tiebreak_eps * (1.0 + _hash01(D.fxp['from'] * 64 + D.fxp['to'])))
    if p.tiebreak_lex:
        # CORE-1, sixth check: among the optimal plans (within the solver's tolerance) the one
        # least in stable keys of the units bought, sold and converted (``solve.lex_pass``)
        s = D.sells
        sid = s.ids if s.ids is not None else s.codes
        m.lexkey(V.buy, 1.0 + D.cand['idkey'])
        m.lexkey(V.sell, 1.0 + _hash01(sid))
        m.lexkey(V.fx, 1.0 + _hash01(D.fxp['from'] * 64 + D.fxp['to']))
    if p.max_new_names or p.lots or p.min_ticket:
        m.discrete(V.buy, lot=D.cand['lot'] if p.lots else None,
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
    obj = p.cost_weight * p.bidoffer_mult * c['cost'] - p.carry_weight * c['carry']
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
    # a purchase pays its cash part's bid-offer as a fee (in the price); its derivative
    # part -- standalone or in a package -- is struck off-mid and its bid-offer is posted as
    # margin (the model's variation margin on its day-one value): the cash row carries the
    # posting, the fee vector does not (third review; fourth round)
    np.add.at(cost, bc, bu * cand['cost_cash'][nzb] / fx[bc])
    np.add.at(cash, bc, -bu * cand['cost_deriv'][nzb] / fx[bc])
    np.add.at(cost, sc, su * held['cost'][nzs] / fx[sc])
    np.add.at(cash, bc, -bu * cand['vcash'][nzb])
    np.add.at(cash, sc, -sdq * held['vcash'][nzs] * (1.0 - held['hc'][nzs]))   # CORE-1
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
                cash_residual=float(np.max(np.abs(st.cash + cash - lpcash))),
                turnover=turnover_report(D, xs, xb))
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
