"""Assemble the decision LP from arrays (no modelling layer).

Variables (column groups):   buy[M] sell[S] cash[C] fx[C(C-1)] devp[CJ] devn[CJ] buf[1|NS]
Rows (row groups, all named): cash[c] kr[c,k] ladder[c,b] mincash vm[up|down(,ns)]
                               limit.<name>[key] fxexp[c] turnover notional

Scaled units: values in reporting currency; key-rate rows in KR_SCALE x reporting per bp.
"""
from dataclasses import dataclass

import numpy as np

from .builder import LPBuilder, INF

KR_SCALE = 1e4
KEYS = ('2y', '5y', '10y', '20y', '30y')
CCY = ('USD', 'EUR', 'GBP', 'JPY')


@dataclass
class Holdings:
    """State at the decision: held units (stable ids) and cash before trades."""
    cohort: np.ndarray        # [N] int
    row: np.ndarray           # [N] int
    q: np.ndarray             # [N] signed units held
    free: np.ndarray          # [N] units that may be sold (|q| minus encumbered)
    ev: object                # xo.ue.Eval-like: v, vcash, vccy, kr, krd, lad, carry, notional, cost
    attrs: dict               # issuer, rating, sector, ccy, deriv, netting, kind  ([N] each)
    cash: np.ndarray          # [C] local, before trades


@dataclass
class Candidates:
    book: object              # prepared pool (xo.ue.Book-like: u_* attributes)
    ev: object
    tiehash: np.ndarray       # [M] in [0, 1): deterministic hash of the terms

    @property
    def attrs(self):
        b = self.book
        return dict(issuer=b.u_issuer, rating=b.u_rating, sector=b.u_sector, ccy=b.u_ccy,
                    deriv=b.u_deriv, netting=b.u_netting, kind=b.u_kind, lot=b.u_lot,
                    min=b.u_min)


@dataclass
class LiabTarget:
    value_ccy: np.ndarray     # [C] reporting
    kr: np.ndarray            # [C*J] reporting per bp (value(shocked) - value(base))
    lad: np.ndarray           # [C, B] cumulative outflows, local


@dataclass
class DecisionMarket:
    as_of: int
    fx: np.ndarray            # [C] reporting per unit


def terms_hash(book):
    """Deterministic hash in [0, 1) of each unit's terms (not its position in the pool), so
    that a re-ordered pool breaks ties the same way."""
    M = (1 << 61) - 1
    h = np.full(book.nu, 1469598103934665603 % M, dtype=object)
    cols = [book.u_issuer, book.u_kind, book.u_ccy, book.u_tenor, book.u_netting,
            np.round(np.asarray(book.P @ np.ones(book.nl)) * 1e6).astype(np.int64)]
    # coupons of the first fixed leg (rounded) distinguish par / off-par bonds
    first = book.P.indices[book.P.indptr[:-1]]
    leg_amt = np.zeros(book.nl)
    np.maximum.at(leg_amt, book.f_leg, book.f_amt * (book.f_amt < 0.5))
    cols.append(np.round(leg_amt[first] * 1e7).astype(np.int64))
    hv = np.zeros(book.nu, dtype=np.uint64)
    for c in cols:
        x = np.asarray(c).astype(np.int64).view(np.uint64)
        hv = (hv ^ x) * np.uint64(1099511628211)
        hv ^= hv >> np.uint64(29)
    return (hv >> np.uint64(11)).astype(np.float64) / float(1 << 53)


def _sel_ev(ev, idx):
    return {k: getattr(ev, k)[idx] for k in ('v', 'vcash', 'vccy', 'kr', 'krd', 'lad', 'carry',
                                             'notional', 'cost')}


def build(mandate, state, cands, liab, mkt, *, nb=None):
    """Return (LPBuilder, layout).  ``layout`` keeps the column index maps and constants that
    extraction, checks and the relaxation need."""
    md = mandate
    fx = np.asarray(mkt.fx, float)
    C = len(fx)
    J = len(KEYS)
    B = state.ev.lad.shape[2] if nb is None else nb
    nb = min(md.ladder_buckets, B)
    ccy_of = lambda c: CCY[c]

    # ------------------------------------------------------------------ inputs
    hev = state.ev
    sgn = np.sign(state.q)
    h_cashv = hev.vcash * fx[state.attrs['ccy']]                    # invested value per unit
    base = float(state.q @ h_cashv + cash_rep(state.cash, fx))
    pre_kr = state.q @ hev.kr                                          # [CJ]
    pre_lad = np.einsum('n,ncb->cb', state.q, hev.lad)
    pre_vccy = state.q @ hev.vccy
    pre_dP = md.vm_stress_bp * (state.q[:, None] * hev.krd).reshape(len(state.q), C, J).sum(2)

    sellable = np.nonzero((state.free > 0) & md.allow_sales)[0] if md.allow_sales else \
        np.zeros(0, np.int64)
    cev = cands.ev
    ca = cands.attrs
    offer = np.ones(cands.book.nu, bool)
    if not md.allow_derivatives:
        offer &= ~ca['deriv']
    if C == 1:
        offer &= ca['kind'] != 3
    offer &= cev.live
    buy_idx = np.nonzero(offer)[0]
    S, M = len(sellable), len(buy_idx)
    b = _sel_ev(cev, buy_idx)
    s = _sel_ev(hev, sellable)
    s_sgn = sgn[sellable]
    b_ccy = ca['ccy'][buy_idx]
    s_ccy = state.attrs['ccy'][sellable]

    # sell columns: one per held unit, or one per group sold pro rata (fixed ratios = the
    # free units).  sc maps a sellable unit to its column, sw is its units per unit of column.
    if md.sell_granularity == 'bucket' and S:
        band = np.maximum(state.attrs['last'][sellable] - mkt.as_of, 0) // 24
        key = (s_ccy * 100 + np.maximum(state.attrs['rating'][sellable], 0)) * 1000 + band
        key = np.where(state.attrs['deriv'][sellable], -1 - np.arange(S), key)
        ukeys, sc = np.unique(key, return_inverse=True)
        sw = state.free[sellable].astype(float)
        nsc = len(ukeys)
    else:
        sc, sw, nsc = np.arange(S), np.ones(S), S
    nnz_hint = (M + S) * (J + 3 + nb + 6) + 1024
    lp = LPBuilder(nnz_hint)
    # ------------------------------------------------------------------ columns
    tb = np.zeros(M)
    if md.tiebreak == 'perturb':
        tb = md.tiebreak_eps * (1.0 + cands.tiehash[buy_idx])
    cost_b = md.cost_weight * b['cost'] - md.carry_weight * b['carry'] + tb
    cost_s = md.cost_weight * s['cost'] + md.carry_weight * s_sgn * s['carry']
    g_buy = lp.add_vars('buy', M, 0.0, INF, cost_b, labels=lambda i: f'cand {buy_idx[i]}')
    if nsc == S:
        g_sell = lp.add_vars('sell', S, 0.0, state.free[sellable], cost_s,
                             labels=lambda i: f'c{state.cohort[sellable[i]]}r{state.row[sellable[i]]}')
    else:
        g_sell = lp.add_vars('sell', nsc, 0.0, 1.0, np.bincount(sc, sw * cost_s, minlength=nsc),
                             labels=lambda i: f'group {ukeys[i]}')
    g_cash = lp.add_vars('cash', C, 0.0, INF, 0.0, labels=lambda i: ccy_of(i))
    pairs = [(i, j) for i in range(C) for j in range(C) if i != j] if md.fx_conversion else []
    g_fx = lp.add_vars('fx', len(pairs), 0.0, INF,
                       [md.cost_weight * md.fx_cost * fx[i] for i, j in pairs],
                       labels=lambda k: f'{ccy_of(pairs[k][0])}->{ccy_of(pairs[k][1])}')
    L_kr = liab.kr * KR_SCALE
    tol = md.kr_tol_rel * np.abs(L_kr) + md.kr_tol_abs
    kr_lab = lambda i: f'{ccy_of(i // J)},{KEYS[i % J]}'
    if md.kr_match:
        g_dp = lp.add_vars('devp', C * J, 0.0, tol, md.kr_penalty, labels=kr_lab)
        g_dn = lp.add_vars('devn', C * J, 0.0, tol, md.kr_penalty, labels=kr_lab)
    nets = sorted(set(np.concatenate([ca['netting'][buy_idx], state.attrs['netting']]).tolist())
                  - {-1})
    nbuf = 1 if md.vm_buffer == 'net' else max(len(nets), 1)
    g_buf = lp.add_vars('buf', nbuf, 0.0, INF, 0.0,
                        labels=(lambda i: 'net') if nbuf == 1 else (lambda i: f'ns{nets[i]}'))

    # ------------------------------------------------------------------ rows: cash by currency
    g = lp.add_rows('cash', C, state.cash, state.cash, labels=lambda i: ccy_of(i))
    lp.diag(g, g_cash, np.ones(C))
    lp.coo(g.start + b_ccy, g_buy.start + np.arange(M), b['vcash'] + b['cost'] / fx[b_ccy])
    lp.coo(g.start + s_ccy, g_sell.start + sc, sw * (-s_sgn * s['vcash'] + s['cost'] / fx[s_ccy]))
    for k, (i, j) in enumerate(pairs):
        lp.coo([g.start + i, g.start + j], [g_fx.start + k] * 2,
               [1.0, -fx[i] / fx[j] * (1.0 - md.fx_cost)])

    # ------------------------------------------------------------------ key-rate match
    if md.kr_match:
        rhs = L_kr - pre_kr * KR_SCALE
        g = lp.add_rows('kr', C * J, rhs, rhs, labels=kr_lab)
        lp.dense(g, g_buy, b['kr'].T, scale=KR_SCALE)
        lp.dense(g, g_sell, -(sw[:, None] * s_sgn[:, None] * s['kr']).T, col_idx=sc, scale=KR_SCALE)
        lp.diag(g, g_dp, -np.ones(C * J))
        lp.diag(g, g_dn, np.ones(C * J))

    # ------------------------------------------------------------------ liquidity ladder
    if nb > 0:
        need = (1.0 + md.ladder_buffer) * liab.lad[:, :nb] - pre_lad[:, :nb]     # [C, nb]
        if md.ladder_by_ccy:
            g = lp.add_rows('ladder', C * nb, need.ravel(), INF,
                            labels=lambda i: f'{ccy_of(i // nb)},b{i % nb + 1}')
            lp.dense(g, g_buy, b['lad'][:, :, :nb].reshape(M, C * nb).T)
            lp.dense(g, g_sell, -((sw * s_sgn)[:, None, None] * s['lad'][:, :, :nb]).reshape(S, C * nb).T,
                     col_idx=sc)
            rr = (np.arange(C)[:, None] * nb + np.arange(nb)[None, :]).ravel()
            lp.coo(g.start + rr, g_cash.start + np.repeat(np.arange(C), nb), 1.0)
        else:
            g = lp.add_rows('ladder', nb, (need * fx[:, None]).sum(0), INF,
                            labels=lambda i: f'all,b{i + 1}')
            lp.dense(g, g_buy, np.einsum('mcb,c->bm', b['lad'][:, :, :nb], fx))
            lp.dense(g, g_sell, -np.einsum('m,mcb,c->bm', sw * s_sgn, s['lad'][:, :, :nb], fx), col_idx=sc)
            lp.coo(g.start + np.repeat(np.arange(nb), C), g_cash.start + np.tile(np.arange(C), nb),
                   np.tile(fx, nb))

    # ------------------------------------------------------------------ cash floor and VM buffer
    g = lp.add_rows('mincash', 1, md.min_cash_share * base, INF, labels=lambda i: 'reporting')
    lp.coo(g.start, g_cash.start + np.arange(C), fx)
    lp.coo(g.start, g_buf.start + np.arange(nbuf), -1.0)
    dPb = md.vm_stress_bp * b['krd'].reshape(M, C, J).sum(2).sum(1)
    dPs = md.vm_stress_bp * s['krd'].reshape(S, C, J).sum(2).sum(1)
    if nbuf == 1:
        dpre = float(pre_dP.sum())
        g = lp.add_rows('vm', 2, [-dpre, dpre], INF, labels=lambda i: ('up', 'down')[i])
        lp.coo(g.start + np.array([0, 1]), g_buf.start, 1.0)
        for r, sg in ((0, 1.0), (1, -1.0)):
            lp.coo(g.start + r, g_buy.start + np.arange(M), sg * dPb)
            lp.coo(g.start + r, g_sell.start + sc, -sg * sw * s_sgn * dPs)
    else:
        hn = state.attrs['netting']
        for k, ns in enumerate(nets):
            dpre = float(pre_dP.sum(1)[hn == ns].sum())
            g = lp.add_rows(f'vm.ns{ns}', 2, [-dpre, dpre], INF, labels=lambda i: ('up', 'down')[i])
            lp.coo(g.start + np.array([0, 1]), g_buf.start + k, 1.0)
            mb = ca['netting'][buy_idx] == ns
            ms = hn[sellable] == ns
            for r, sg in ((0, 1.0), (1, -1.0)):
                lp.coo(g.start + r, g_buy.start + np.nonzero(mb)[0], sg * dPb[mb])
                lp.coo(g.start + r, g_sell.start + sc[ms], -sg * sw[ms] * s_sgn[ms] * dPs[ms])

    # ------------------------------------------------------------------ group limits
    b_inv = b['vcash'] * fx[b_ccy]
    s_inv = s['vcash'] * fx[s_ccy]
    h_inv = state.q * h_cashv
    const_viol = []
    for lim in md.limits:
        hk = state.attrs[lim.attr]
        bk = ca[lim.attr][buy_idx]
        sk = hk[sellable]
        keys = np.union1d(np.unique(hk[h_inv != 0]), np.unique(bk[b_inv != 0]))
        keys = [int(k) for k in keys if k >= 0 and int(k) not in lim.exempt]
        bounds = {k: (lim.min_share, lim.max_share) for k in keys}
        for k, lo_, hi_ in lim.per_key:
            if k in bounds:
                bounds[k] = (lo_, hi_)
        keys = [k for k in keys if bounds[k][0] > 0 or bounds[k][1] < INF]
        if not keys:
            continue
        pre = np.array([float(h_inv[hk == k].sum()) for k in keys])
        lo = np.array([bounds[k][0] * base for k in keys]) - pre
        hi = np.array([bounds[k][1] * base for k in keys]) - pre
        g = lp.add_rows(f'limit.{lim.name}', len(keys), np.where(lo > -INF, lo, -INF), hi,
                        labels=(lambda keys: (lambda i: str(keys[i])))(keys))
        pos = {k: i for i, k in enumerate(keys)}
        mb = np.array([pos.get(int(k), -1) for k in bk], np.int64) if M else np.zeros(0, np.int64)
        ms = np.array([pos.get(int(k), -1) for k in sk], np.int64) if S else np.zeros(0, np.int64)
        ib = np.nonzero(mb >= 0)[0]
        is_ = np.nonzero(ms >= 0)[0]
        lp.coo(g.start + mb[ib], g_buy.start + ib, b_inv[ib])
        lp.coo(g.start + ms[is_], g_sell.start + sc[is_], -sw[is_] * s_sgn[is_] * s_inv[is_])

    # ------------------------------------------------------------------ FX exposure
    if C > 1:
        lim = md.fx_exposure_max * base
        c_ = np.arange(1, C)
        mid = liab.value_ccy[c_] - pre_vccy[c_]
        g = lp.add_rows('fxexp', C - 1, mid - lim, mid + lim, labels=lambda i: ccy_of(i + 1))
        lp.dense(g, g_buy, b['vccy'][:, 1:].T)
        lp.dense(g, g_sell, -((sw * s_sgn)[:, None] * s['vccy'][:, 1:]).T, col_idx=sc)
        lp.coo(g.start + np.arange(C - 1), g_cash.start + c_, fx[c_])

    # ------------------------------------------------------------------ turnover, notional
    if md.turnover_max < INF:
        g = lp.add_rows('turnover', 1, -INF, md.turnover_max * base, labels=lambda i: 'all')
        lp.coo(g.start, g_buy.start + np.arange(M), np.abs(b_inv))
        lp.coo(g.start, g_sell.start + sc, sw * np.abs(s_inv))
    if md.deriv_notional_max < INF and (b['notional'].any() or s['notional'].any()):
        pre_n = float(np.abs(state.q) @ hev.notional)
        g = lp.add_rows('notional', 1, -INF, md.deriv_notional_max * base - pre_n,
                        labels=lambda i: 'gross')
        lp.coo(g.start, g_buy.start + np.arange(M), b['notional'])
        lp.coo(g.start, g_sell.start + sc, -sw * s['notional'])

    layout = dict(buy_idx=buy_idx, sellable=sellable, s_sgn=s_sgn, sc=sc, sw=sw, pairs=pairs, C=C, J=J,
                  nb=nb, base=base, fx=fx, b=b, s=s, b_ccy=b_ccy, s_ccy=s_ccy, tiebreak=tb, hash=cands.tiehash[buy_idx],
                  groups=dict(buy=g_buy, sell=g_sell, cash=g_cash, fx=g_fx, buf=g_buf,
                              **({'devp': g_dp, 'devn': g_dn} if md.kr_match else {})),
                  pre=dict(kr=pre_kr, lad=pre_lad, vccy=pre_vccy, dP=pre_dP), L_kr=L_kr, tol=tol,
                  const_viol=const_viol)
    return lp, layout


def cash_rep(cash, fx):
    return float(np.asarray(cash) @ np.asarray(fx))
