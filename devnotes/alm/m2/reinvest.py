"""Monthly reinvestment policy on the step harness (Milestone I ``Run.reinvest``,
``reinvest_pool``, ``reinvest_pool_ndec``, ``cash_target``, ``target_buffer``, ``cf_extended``,
``holdings_by_label``), restated as one plain function of (carry, month inputs, month
identities, policies).

Liquidity above the cash target (floor + the rolling-window buffer) is bought in the SAA
proportions of the latest decision (``carry.dec.saa``) from a small pool struck on the month's
market from the latest decision's candidate template.  Returns (plan, {t + 1: (book, units)}).
"""
from __future__ import annotations

import numpy as np

import env

env.setup()

from almcore import assetlib, portfoliolib as pf  # noqa: E402
from model import helpers as mh  # noqa: E402
from model.universe import par_rates  # noqa: E402

import decide  # noqa: E402


def holdings_by_label(c, mi, M, P):
    """({attr: {name: invested value}}, base) of the positions held before the month's trades."""
    key = '_hbl'
    if M.extra is not None and key in M.extra:
        return M.extra[key]
    inv = {a: {} for a in ('issuer', 'rating', 'sector')}
    tot = 0.0
    for d, u in c.qty.items():
        b = c.books[d]
        x = np.maximum(u, 0.0) * np.maximum(M.vals[d].pvc, 0.0)
        con = b.contracts
        for a in ('issuer', 'rating', 'sector'):
            dd = inv[a]
            for p in np.nonzero(x)[0]:
                nm = con[p].get(a) if p < len(con) else None
                dd[nm] = dd.get(nm, 0.0) + float(x[p])
        tot += float(x.sum())
    out = (inv, tot + M.liquidity_pre)
    if M.extra is None:
        M.extra = {}
    M.extra[key] = out
    return out


def _ok_rows(tpl, P):
    ok = mh.eligible(tpl, P.param('eligible'))
    if not P.param('reinvest_derivatives'):
        ok &= np.array([not tpl.lg_deriv[tpl.pk_leg[tpl.pk_lo[p]:tpl.pk_lo[p + 1]]].all()
                        for p in range(tpl.npkg)], dtype=bool)
    return ok


def reinvest_pool(c, mi, M, P, dlast):
    tpl = mi.path.template(dlast)
    keys = pf.saa.bucket_keys(tpl, mi.ctx.date, tuple(P.param('saa_edges')),
                              tuple(P.param('saa_attrs')))
    ok = _ok_rows(tpl, P)
    iss = [x.get('issuer') for x in tpl.contracts]
    inv, base = holdings_by_label(c, mi, M, P)
    lims = mh.named_limits(P.param('limits'), mi.path.codes)
    room = {n: pf.saa.limit_caps(lims, 'issuer', n, base) - inv['issuer'].get(n, 0.0)
            for n in set(map(str, iss))}
    src = P.param('reinvest_source')
    if src not in ('saa', 'decision', 'hybrid'):
        raise ValueError(f'reinvest_source {src!r}')
    rows = np.zeros(0, np.int64)
    if src in ('decision', 'hybrid'):
        br = np.unique(np.asarray(c.dec.buy_rows, np.int64))
        br = br[br < tpl.npkg]
        rows = br[ok[br]]
    if src == 'saa' or not len(rows) or src == 'hybrid':
        rep_rows = pf.saa.representatives(keys, tpl.pk_last_pay, ok, 1, issuer=iss,
                                          issuers=P.param('reinvest_issuers'), room=room)
        rows = np.concatenate([rows, np.setdiff1d(rep_rows, rows)]).astype(np.int64)
    if not len(rows):
        return 0
    p = mi.path
    return mh.struck_pool(assetlib.take(tpl, rows), mi.ctx, p.info, p.csas, par_rates,
                          P.param('swap_cost_bp_yr'), P.param('fx_cost'),
                          P.param('xccy_cost_bp_yr'))[0]


def reinvest_pool_ndec(c, mi, P, dlast):
    if P.param('reinvest_source') != 'hybrid':
        return 0
    tpl = mi.path.template(dlast)
    ok = _ok_rows(tpl, P)
    br = np.unique(np.asarray(c.dec.buy_rows, np.int64))
    br = br[br < tpl.npkg]
    return int(ok[br].sum())


def target_buffer(c, mi, M, P, dm):
    """The buffer in the reinvestment target at close t (Milestone I ``target_buffer``)."""
    t = mi.t
    if P.param('buffer_method') != 'cashflow':
        return c.dec.held_buffer
    how = P.param('reinvest_target')
    if how == 'current':
        return dm.buffer()
    if how not in ('next_decision', 'at_next_decision'):
        raise ValueError(f'reinvest_target {how!r}')
    H = P.param('buffer_months')
    nd = P.spec.next_decision(t)
    K = max(0, min(nd - t, dm.receipts_months() - H)) if nd >= 0 else 0
    if K == 0:
        return dm.buffer()
    cf = cf_extended(c, mi, P, dm, H + K)
    sc = dm.stressed_change(c.qty, c.books, M.vals)
    mode, capg = P.param('buffer_mode'), P.param('buffer_cap_gains')
    br = lambda k: pf.buffers.bracket(cf[k:k + H], sc, mode, capg) - float(cf[:k].sum())  # noqa: E731
    if how == 'next_decision':
        need = [br(k) for k in range(K + 1)]
    else:
        need = [br(0), br(K)] + [-float(cf[:k].sum()) for k in range(1, K)]
    return float(max(max(need), 0.0))


def cf_extended(c, mi, P, dm, n):
    t = mi.t
    f = mi.fxv
    cum = np.zeros(n)
    for d, u in c.qty.items():
        cum = cum + np.einsum('p,pch,c->h', u, dm.expected_receipts(d)[:, :, :n], f)
    rec = np.diff(np.concatenate([[0.0], cum]))
    cl = mi.path.floor_close(t)
    fl = mi.path.expected_flows(cl)
    liab = np.array([fl[k] if 0 <= k < len(fl) else 0.0 for k in range(t - cl, t - cl + n)])
    return rec - liab * f[P.REP]


def reinvest(c, mi, M, P):
    """(plan, new cohorts) of a month without a decision under ``between='reinvest'``."""
    t = mi.t
    C, REP = P.C, P.REP
    empty = (pf.empty_plan(t, C, status='none', method='none'), {})
    d = P.spec.last_decision(t)
    if d < 0:
        return empty
    dm = decide.DecisionMonth(c, mi, M, P)
    tgt = M.cash_floor + target_buffer(c, mi, M, P, dm)
    mi.path.drop_shocked(t)
    excess = M.liquidity_pre - tgt
    if M.extra is None:
        M.extra = {}
    M.extra['reinvest_target'] = tgt
    if excess <= max(P.param('reinvest_min_ticket'), P.param('reinvest_tol') * tgt):
        return empty
    pool = reinvest_pool(c, mi, M, P, d)
    if isinstance(pool, int):
        return empty
    v = assetlib.values(pool, mi.ctx)
    f = mi.fxv
    keys = pf.saa.bucket_keys(pool, mi.ctx.date, tuple(P.param('saa_edges')),
                              tuple(P.param('saa_attrs')))
    inv, base = holdings_by_label(c, mi, M, P)
    labels = {a: [x.get(a) for x in pool.contracts] for a in ('issuer', 'rating', 'sector')}
    hd = np.asarray(pool.book.pk_has_deriv, bool)
    posting = np.where(hd, np.maximum(-np.asarray(v.pvd, float), 0.0), 0.0)
    S = P.fund_strategy
    costs = pf.strategy.Strategy.half_spreads(S, {0: pool}, (0,))[0]
    nd = reinvest_pool_ndec(c, mi, P, d)
    saa = c.dec.saa
    codes = mi.path.codes

    def one(amount, ok_rows, held_inv, cash):
        return S.reinvest(t, amount, saa, keys, v.pvc, v.pvc / f[pool.pk_ccy], pool.pk_ccy,
                          ok_rows, C, REP, last_pay=pool.book.pk_last_pay, labels=labels,
                          held_inv=held_inv, base=base, fx=f, cash=cash, costs=costs,
                          posting=posting, codes=codes)
    if P.param('reinvest_source') == 'hybrid':
        first = np.arange(pool.npkg) < nd
        p1 = one(excess, first, inv, M.cash_call)
        left = p1.diagnostics['unplaced']
        if left > max(P.param('reinvest_min_ticket'), 0.0) and (~first).any():
            inv2 = {a: dict(x) for a, x in inv.items()}
            for r_, u_ in zip(p1.buy_rows, p1.buy_units):
                for a, names in labels.items():
                    inv2.setdefault(a, {})
                    inv2[a][names[r_]] = inv2[a].get(names[r_], 0.0) + u_ * float(v.pvc[r_])
            p2 = one(left, ~first, inv2, M.cash_call + np.asarray(p1.cash_delta, float))
            pl = mh.merge_reinvest(p1, p2, f)
        else:
            pl = p1
    else:
        pl = one(excess, np.ones(pool.npkg, dtype=bool), inv, M.cash_call)
    where = P.where('reinvestment plan', t)
    pf.plancheck.check_shapes(pl, C, where)
    pf.plancheck.check_buy_rows(pl, pool.npkg, where)
    pf.plancheck.check_cost(pl, mh.core_buy_cost(pl, v.pvc, costs, C, REP), C, where)
    if not len(pl.buy_rows):
        return pl, {}
    b = assetlib.take(pool, pl.buy_rows).with_origin(t + 1).with_cost(v.pv[pl.buy_rows])
    att = mi.path.attach(b, f'reinvested {t + 1}')
    return pl, {t + 1: (att, np.asarray(pl.buy_units, float))}
