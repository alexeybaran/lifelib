"""Plain functions the model's Cells call (a module Reference ``mh``): no state, no cache.

Kept out of the Spaces so that objects (books, contexts) are arguments of functions, not keys
of cached Cells."""
import numpy as np

from almcore import assetlib
from almcore.portfoliolib import MERGE_BASE, Position, Scaled, FromRun
from almcore.portfoliolib.strategy import limits_by_name as named_limits  # noqa: F401

FLOW_BASE = 500_000          # cohort ids FLOW_BASE + t + 1: flow-book purchases at close t


def born(cid):
    """Model month a cohort id was created at (before the run: -1)."""
    c = int(cid)
    if c >= MERGE_BASE:
        return c - MERGE_BASE - 1
    if c >= FLOW_BASE:
        return c - FLOW_BASE - 1
    return c - 1 if c > 0 else -1


def dval(book, info, csas, ctx):
    """Derivative-part value per unit (reporting) of an attached book at ``ctx``, valuing its
    derivative legs only (the selective valuation mode's monthly margin)."""
    dv = book.deriv_view()
    if dv is None or dv.nleg == 0:
        return np.zeros(book.npkg)
    return assetlib.values(assetlib.attach(dv, info, csas), ctx).pv


def months_held(book, t, v0=None):
    """Months each package has been held at month t (by its stable origin cohort; packages
    held before the run: a large number, or -- given the run's first month ``v0``, the
    haircuts' 'run' clock -- the months since the run began, 1 in month v0)."""
    org = np.asarray(book.pk_origin[:, 0], dtype=np.int64)
    born_ = np.where(org >= MERGE_BASE, org - MERGE_BASE - 1,
                     np.where(org >= FLOW_BASE, org - FLOW_BASE - 1, org - 1))
    pre = 10**6 if v0 is None else t - v0 + 1
    return np.where(org > 0, t - born_, pre).astype(np.int64)


def ccy_vector(pairs, currencies):
    out = np.zeros(len(currencies))
    for name, amt in pairs:
        if name not in currencies:
            raise KeyError(f'opening cash in {name!r}: not a currency of the set {currencies}')
        out[currencies.index(name)] += float(amt)
    return out


def coll_vector(pairs, csas, C, csa_ccy):
    """Opening collateral by netting-set name (amount in the CSA currency) -> [NS, C]."""
    out = np.zeros((csas.n, C))
    for name, amt in pairs:
        if name not in csas.names:
            raise KeyError(f'opening collateral of netting set {name!r}: not in the CSA table '
                           f'{csas.names}')
        k = csas.index(name)
        out[k, csa_ccy[k]] += float(amt)
    return out


def par_pool(tpl, ctx, info, csas, par_rates):
    """A candidate template repriced to par on ``ctx`` and attached."""
    n = tpl.npkg
    a0 = assetlib.attach(assetlib.reprice(tpl, [0.0] * n), info, csas)
    a1 = assetlib.attach(assetlib.reprice(tpl, [1.0] * n), info, csas)
    u0 = assetlib.values(a0, ctx)
    u1 = assetlib.values(a1, ctx)
    r = par_rates(tpl, u0, u1)
    return assetlib.attach(assetlib.reprice(tpl, [float(x) for x in r]), info, csas,
                           label=f'candidates at node {ctx.as_of}')


_POOL_KEYS = {}
_POOL_LOCK = __import__('threading').Lock()


def pool_key(swap_bp, fx_cost, xccy_bp):
    """An int naming the strike costs of a struck pool (S3: the pool of a decision month is
    computed once per path and read by every run with the same costs -- ``Path.pool_struck``;
    a Cell argument must be an integer to have a declared range).  Interned for the process,
    under a lock (workers on free-threaded Python)."""
    k = (float(swap_bp), float(fx_cost), float(xccy_bp))
    with _POOL_LOCK:
        if k not in _POOL_KEYS:
            _POOL_KEYS[k] = len(_POOL_KEYS)
        return _POOL_KEYS[k]


def pool_costs(key):
    """The strike costs ``pool_key`` named ``key``."""
    with _POOL_LOCK:
        for k, v in _POOL_KEYS.items():
            if v == key:
                return k
    raise KeyError(f'no pool key {key}')


def struck_pool(tpl, ctx, info, csas, par_rates, swap_bp, fx_cost, xccy_bp=0.5):
    """The candidate template repriced to par, every derivative then struck at the dealer's
    side (owner 2026-12-03: the bid-offer of a derivative is not paid in cash; it is in the
    terms).  A derivative-only package's value is affine in its rate, v(r) = v0 + r s; par is
    r* = -v0 / s; the strike r' = r* - cost / s values at -cost at mid -- against us whichever
    side is traded.  Its cost: a swap's half-spread ``swap_bp`` (bp of rate) x its fixed-rate
    DV01 (|s| x 1bp); an FX forward's points, ``fx_cost`` x |r*| x |s|.  A **package's
    derivative part** (fourth round: one treatment, standalone or packaged; the cash part
    priced at par, its bid-offer in its cash price) is struck the same way on its quoted
    floating spread (``assetlib.shift_float_spread``: a cross-currency swap's basis, an asset
    swap's spread): the spread at which the derivative legs are worth -cost at mid, cost
    ``decision.deriv_annuity_cost`` (the XCCY basis ``xccy_bp`` x its quoted leg's annuity).
    Returns
    (attached pool, the derivative part's cost per unit [npkg], reporting; 0 for cash-only
    packages)."""
    from types import SimpleNamespace
    from almcore.portfoliolib import decision as dec
    n = tpl.npkg
    a0 = assetlib.attach(assetlib.reprice(tpl, [0.0] * n), info, csas)
    a1 = assetlib.attach(assetlib.reprice(tpl, [1.0] * n), info, csas)
    u0 = assetlib.values(a0, ctx)
    u1 = assetlib.values(a1, ctx)
    r = np.asarray(par_rates(tpl, u0, u1), float)
    do = dec.deriv_only(tpl)
    kind = np.array([dec._kind(c) for c in tpl.contracts], dtype=np.int64)
    s = np.asarray(u1.pv, float) - np.asarray(u0.pv, float)
    delta = np.where(kind == dec.KIND_FXFWD, fx_cost * np.abs(r), swap_bp * 1e-4)
    cost = np.where(do & (s != 0.0), delta * np.abs(s), 0.0)
    strike = np.where(cost > 0.0, r - cost / np.where(s != 0.0, s, 1.0), r)
    # an FX forward's points are charged on the amount struck (one measure with the unwind,
    # fourth review m2): cost = fx_cost x |r'| x |s| with r' = r* - cost / s, a fixed point
    fxr = do & (kind == dec.KIND_FXFWD) & (s != 0.0)
    for _ in range(4):
        cost = np.where(fxr, fx_cost * np.abs(strike) * np.abs(s), cost)
        strike = np.where(cost > 0.0, r - cost / np.where(s != 0.0, s, 1.0), r)
    book = assetlib.reprice(tpl, [float(x) for x in strike])
    pkg = np.asarray(tpl.pk_has_deriv, bool) & ~do
    if pkg.any():
        att = assetlib.attach(book, info, csas)
        C = len(info.currencies)
        fx = np.array([ctx.fx_today(k) for k in range(C)])
        st = SimpleNamespace(swap_cost_bp_yr=swap_bp, fx_cost=fx_cost, xccy_cost_bp_yr=xccy_bp)
        cd = dec.deriv_annuity_cost(att, ctx, st)    # the one measure (fourth review m2)
        v0 = np.asarray(assetlib.values(att, ctx).pvd, float)
        bump = np.where(pkg, 1e-4, 0.0)
        v1 = np.asarray(assetlib.values(assetlib.attach(assetlib.shift_float_spread(book, bump),
                                                        info, csas), ctx).pvd, float)
        sens = (v1 - v0) / 1e-4                              # value per unit of spread
        ok = pkg & (np.abs(sens) > 1e-12)
        if np.any(pkg & ~ok):
            bad = [tpl.contracts[p].get('label') for p in np.nonzero(pkg & ~ok)[0][:3]]
            raise ValueError(f'a package derivative part without a quoted floating spread '
                             f'cannot be struck off-mid: {bad}')
        shift = np.where(ok, (-cd - v0) / np.where(ok, sens, 1.0), 0.0)
        book = assetlib.shift_float_spread(book, shift)
        cost = np.where(ok, cd, cost)
    pool = assetlib.attach(book, info, csas, label=f'candidates at node {ctx.as_of}')
    return pool, cost


def stack_units(parts):
    """Units of merged cohorts in rowmap order: parts = [(q_of_part, rows)]."""
    return np.concatenate([np.asarray(q)[r] for q, r in parts]) if parts else np.zeros(0)


def eligible(book, rules):
    """Candidates a mandate allows: ``rules`` = ((attribute, allowed names), ...) on the
    contracts (both strategy implementations read the resulting column)."""
    ok = np.ones(book.npkg, dtype=bool)
    for attr, allowed in rules:
        ok &= np.array([c.get(attr) in allowed for c in book.contracts], dtype=bool)
    return ok


def with_funding(dp, fp):
    """The decision plan ``dp`` followed by the funding sales ``fp`` of the same month (the
    funding rule run on the holdings after the decision's sales, when liquidity after the
    decision and the month's margin call is still below the floor)."""
    import dataclasses
    cat = np.concatenate
    diag = dict(dp.diagnostics)
    diag['funding'] = dict(fp.diagnostics)
    return dataclasses.replace(
        dp, method=f'{dp.method}+fund', sell_cohort=cat([dp.sell_cohort, fp.sell_cohort]),
        sell_row=cat([dp.sell_row, fp.sell_row]), sell_units=cat([dp.sell_units, fp.sell_units]),
        sell_dq=cat([dp.sell_dq, fp.sell_dq]), sell_price=cat([dp.sell_price, fp.sell_price]),
        sell_cash=cat([dp.sell_cash, fp.sell_cash]), sell_ccy=cat([dp.sell_ccy, fp.sell_ccy]),
        cost=np.asarray(dp.cost, float) + np.asarray(fp.cost, float),
        cash_delta=np.asarray(dp.cash_delta, float) + np.asarray(fp.cash_delta, float),
        diagnostics=diag)


def merge_reinvest(p1, p2, fx):
    """One reinvestment plan from two passes over one pool (disjoint rows; 'hybrid' source):
    purchases, FX conversions, fees and cash added; ``unplaced`` what the second pass left."""
    import dataclasses
    cat = np.concatenate
    rows = cat([p1.buy_rows, p2.buy_rows])
    o = np.argsort(rows, kind='stable')
    d1, d2 = p1.diagnostics, p2.diagnostics
    spent = d1['spent'] + d2['spent']
    by = dict(d1.get('by_bucket', {}))
    for k, x in d2.get('by_bucket', {}).items():
        by[k] = by.get(k, 0.0) + x
    diag = dict(d1, bought=d1['bought'] + d2['bought'], spent=spent,
                unplaced=float(max(d1['amount'] - spent, 0.0)),
                clipped=d2['clipped'], by_bucket=by, first=dict(d1), second=dict(d2))
    return dataclasses.replace(
        p1, buy_rows=rows[o], buy_units=cat([p1.buy_units, p2.buy_units])[o],
        buy_price=cat([p1.buy_price, p2.buy_price])[o],
        buy_cash=cat([p1.buy_cash, p2.buy_cash])[o], buy_ccy=cat([p1.buy_ccy, p2.buy_ccy])[o],
        fx_from=cat([p1.fx_from, p2.fx_from]), fx_to=cat([p1.fx_to, p2.fx_to]),
        fx_amount=cat([p1.fx_amount, p2.fx_amount]), fx_rate=cat([p1.fx_rate, p2.fx_rate]),
        cost=np.asarray(p1.cost, float) + np.asarray(p2.cost, float),
        cash_delta=np.asarray(p1.cash_delta, float) + np.asarray(p2.cash_delta, float),
        diagnostics=diag)


def plan_trades(pl, t, new, cohort, val, haircut, held, C, fx=None, csa_ccy=None):
    """Units and trade cash of a plan in month t: dq by cohort (sales; ``new``: the decision's
    new cohorts {id: units}), trade cash by currency (legs at value, sale proceeds less the
    haircut), haircut lost by currency.  ``cohort(d)``, ``val(d)``, ``haircut(d)`` read the
    run's Cells; ``held``: the cohorts held before the month (their sales bear haircuts)."""
    from almcore import portfoliolib as pf
    dq = {}
    for c_, r_, x in zip(pl.sell_cohort, pl.sell_row, pl.sell_dq):
        c_ = int(c_)
        dq.setdefault(c_, np.zeros(cohort(c_).npkg))[int(r_)] += x
    dq.update(new)
    tc = np.zeros(C)
    hl = np.zeros(C)
    for d in dq:
        b = cohort(d)
        dc = None
        if csa_ccy is not None and getattr(b, 'kind', 'legs') == 'legs' and b.pk_netting is not None:
            ns = np.asarray(b.pk_netting, np.int64)
            dc = np.where(ns >= 0, np.asarray(csa_ccy)[np.maximum(ns, 0)], -1)
        cash_, lost = pf.trade_cash(b, dq[d], val(d), C, haircut(d) if d in held else 0.0,
                                    fx=fx, deriv_ccy=dc, entry=d in new)
        tc = tc + cash_
        hl = hl + lost
    return dq, tc, hl


def core_sale_cost(strategy, books, vals, fx, as_of, ctx, pl, C, rep):
    """[C] the core's cost of a plan's sales (tenth check MAJOR-1(b)): units x cash-part value
    x the core's half-spread (``Strategy.half_spreads``, the base class's: a strategy that
    overrides it does not set the price of its own sales), in the reporting currency -- as
    ``funding_sale`` charges it."""
    from almcore.portfoliolib.strategy import Strategy
    out = np.zeros(C)
    ds = sorted({int(d) for d in pl.sell_cohort})
    if not ds:
        return out
    hs = Strategy.half_spreads(strategy, books, ds, vals, fx, as_of, ctx=ctx)
    tot = 0.0
    for d, r, u in zip(pl.sell_cohort, pl.sell_row, pl.sell_units):
        d, r = int(d), int(r)
        tot += float(u) * float(vals[d].pvc[r]) * float(hs[d][r])
    out[rep] = tot
    return out


def check_fund(fp, where, strategy, held, books, vals, fx, as_of, ctx, C, rep):
    """A funding plan (the strategy's ``fund``: the core's or an override) checked: shapes,
    cohorts held, each sale's holding change its units sold (final review M-1), and the cost
    of its sales the core's (tenth check MAJOR-1(b)); the sales themselves are checked where
    the plan is applied (``Run.trades``).  It may sell more than ``need``: the core sets no
    upper bound (the proceeds stay in cash, the bid-offer is charged).  Returns the plan."""
    from almcore.portfoliolib import plancheck as pc
    pc.check_shapes(fp, C, where)
    for d in sorted({int(x) for x in fp.sell_cohort}):
        if d not in held:
            raise pc.PlanError(f'{where}: sale from cohort {d}, which the run does not hold')
    pc.check_sell_direction(fp, held, where)       # final review M-1: the units priced are sold
    pc.check_cost(fp, core_sale_cost(strategy, books, vals, fx, as_of, ctx, fp, C, rep), C, where)
    return fp


def core_buy_cost(pl, price, half_spread, C, rep):
    """[C] the core's cost of a monthly reinvestment's purchases (tenth check MAJOR-1(c)):
    units x price x the core's half-spread of the pool row, reporting -- as
    ``saa.reinvest_plan`` charges it."""
    out = np.zeros(C)
    rows = np.asarray(pl.buy_rows, np.int64)
    if len(rows):
        out[rep] = float(np.asarray(pl.buy_units, float)
                         @ (np.asarray(price, float)[rows] * np.asarray(half_spread, float)[rows]))
    return out


def plan_fx(pl, C, fxv):
    """FX conversions of a plan: change of cash by currency and their cost (reporting)."""
    conv = np.zeros(C)
    fxc = 0.0
    for f_, to_, a_, rt in zip(pl.fx_from, pl.fx_to, pl.fx_amount, pl.fx_rate):
        conv[int(f_)] -= a_
        conv[int(to_)] += a_ * rt * (1.0 - pl.fx_cost_rate)
        fxc += a_ * rt * pl.fx_cost_rate * fxv[int(to_)]
    return conv, fxc


def liquidity(cash, fxv, rep, fx_cost):
    """Reporting-currency liquidity of cash by currency: foreign cash at the sweep rate (a
    negative foreign balance is bought at the cost)."""
    tot = float(cash[rep])
    for k in range(len(cash)):
        if k != rep:
            x = cash[k] * fxv[k]
            tot += x * (1.0 - fx_cost) if x > 0 else x * (1.0 + fx_cost)
    return tot


def limit_key(attr, k, codes):
    """A limit's key or a package's attribute value as the constraint builder codes it
    (``portfoliolib.strategy._coded`` / ``decision.attr_codes``; fifth review F8): ratings and
    sectors by their position in ``codes``, the fixed issuers by theirs, currencies as integers;
    a name with no fixed code (an issuer coded per decision) stays a name, an integer stays."""
    if k is None:
        return None
    if attr == 'ccy' or isinstance(k, (int, np.integer)):
        return int(k)
    tab = {'rating': codes.ratings, 'sector': codes.sectors, 'issuer': codes.issuers}.get(attr)
    return tab.index(k) if tab is not None and k in tab else k


def limit_label(attr, k, codes):
    """The name of a coded key (for reporting): the inverse of ``limit_key`` where it has one."""
    tab = {'rating': codes.ratings, 'sector': codes.sectors, 'issuer': codes.issuers}.get(attr)
    if tab is not None and isinstance(k, int) and 0 <= k < len(tab):
        return tab[k]
    return k


def reinvested_sold(inp, plan, born):
    """Reporting value (cash value at the decision's FX) of the units a decision sold that the
    monthly reinvestment bought since the previous decision -- held units whose origin cohort
    is one of ``born`` (sixth check m4: measured in the model, in the reporting currency)."""
    h = inp.held
    if h is None or not h.n or not born:
        return 0.0
    key = {(int(c), int(r)): i for i, (c, r) in enumerate(zip(h.cohort, h.row))}
    oc = getattr(h, 'origin_cohort', h.cohort)
    fx = np.asarray(inp.fx, float)
    out = 0.0
    for c, r, u in zip(plan.sell_cohort, plan.sell_row, plan.sell_units):
        i = key[(int(c), int(r))]
        if int(oc[i]) in born and not h.deriv[i]:
            out += abs(float(u) * float(h.vcash[i]) * fx[int(h.ccy[i])])
    return out
