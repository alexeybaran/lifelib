"""The X-OPT mandate (grouped sells) as hand-built sparse matrices: the "no layer" baseline.
Columns: buy | sell (groups) | cash | fx | buf | kr under | kr over.  Rows in X-OPT2 order,
each named by its business label (``kr[EUR,10y]``, ``limit.issuer[74]``).  Row bounds hold
the pre-trade holdings (moved to the right-hand side)."""
from types import SimpleNamespace

import numpy as np
import scipy.sparse as sp

from almopt.state import CCY, KEYS
from compare.common import limit_rows

INF = np.inf


def lp_arrays(R):
    p, c, h = R.p, R.c, R.h
    nc, ng, C, J, nb = R.nc, R.ng, R.C, R.J, R.nb
    npair = len(R.pf)
    CJ = C * J
    # column offsets
    o_buy, o_sell = 0, nc
    o_cash = o_sell + ng
    o_fx = o_cash + C
    o_buf = o_fx + npair
    o_un = o_buf + 1
    o_ov = o_un + CJ
    n = o_ov + CJ
    hs = np.nonzero(h.grp >= 0)[0]
    # P: held unit -> its sell group, weight = free units (units sold per unit of group share)
    P = sp.csr_matrix((h.free[hs], (hs, h.grp[hs])), shape=(R.nh, ng))
    Pd = sp.csr_matrix((-h.sgn[hs] * h.free[hs], (hs, h.grp[hs])), shape=(R.nh, ng))

    def post(ah, ac):
        """[k x n] block-row of an attribute over post-trade units + its pre-trade constant."""
        ah2 = ah.reshape(R.nh, -1)
        ac2 = ac.reshape(nc, -1)
        Bc = sp.csr_matrix(ac2.T)
        Bs = sp.csr_matrix((Pd.T @ ah2).T)
        return Bc, Bs, ah2.T @ h.q

    rows, lo, hi, names = [], [], [], []

    def add(Bc=None, Bs=None, other=(), lo_=None, hi_=None, nm=()):
        k = len(nm)
        blk = [[Bc if Bc is not None else sp.csr_matrix((k, nc)),
                Bs if Bs is not None else sp.csr_matrix((k, ng)),
                sp.csr_matrix((k, n - o_cash))]]
        B = sp.hstack(blk[0], format='lil') if other else sp.hstack(blk[0], format='csr')
        for (r, col, v) in other:
            B[r, col] = v
        rows.append(sp.csr_matrix(B))
        lo.append(np.broadcast_to(lo_, (k,)))
        hi.append(np.broadcast_to(hi_, (k,)))
        names.extend(nm)

    # cash by currency
    hsel = sp.csr_matrix((h.proceeds[hs] * h.free[hs], (h.ccy[hs], h.grp[hs])), shape=(C, ng))
    Bc = sp.csr_matrix((c.price, (c.ccy, np.arange(nc))), shape=(C, nc))
    oth = [(k, o_cash + k, 1.0) for k in range(C)]
    oth += [(int(R.pf[j]), o_fx + j, 1.0) for j in range(npair)]
    oth += [(int(R.pt[j]), o_fx + j, -float(R.prate[j])) for j in range(npair)]
    add(Bc, -hsel, oth, R.cash0, R.cash0, [f'cash[{CCY[k]}]' for k in range(C)])
    # key rates (soft, banded)
    Bc, Bs, pre = post(h.kr, c.kr)
    oth = [(j, o_un + j, 1.0) for j in range(CJ)] + [(j, o_ov + j, -1.0) for j in range(CJ)]
    add(Bc, Bs, oth, R.L_kr - pre, R.L_kr - pre,
        [f'kr[{CCY[j // J]},{KEYS[j % J]}]' for j in range(CJ)])
    # ladder by currency and bucket
    Bc, Bs, pre = post(h.lad, c.lad)
    oth = [(j, o_cash + j // nb, 1.0) for j in range(C * nb)]
    add(Bc, Bs, oth, R.liab_lad - pre, INF, [f'ladder[{CCY[j // nb]},b{j % nb + 1}]'
                                             for j in range(C * nb)])
    # cash floor and stressed VM buffer
    add(None, None, [(0, o_cash + k, float(R.fx[k])) for k in range(C)] + [(0, o_buf, -1.0)],
        p.min_cash_share * R.base, INF, ['mincash'])
    Bc, Bs, pre = post(h.dvd, c.dvd)
    add(Bc, Bs, [(0, o_buf, 1.0)], -pre, INF, ['vm.up[net]'])
    add(-Bc, -Bs, [(0, o_buf, 1.0)], pre, INF, ['vm.down[net]'])
    # group limits on invested value
    for lim in p.limits:
        keys, l_, u_ = limit_rows(R, lim)
        if not keys:
            continue
        kc, kh = getattr(c, lim.attr), getattr(h, lim.attr)
        pos = {k: i for i, k in enumerate(keys)}
        mc = np.array([pos.get(int(k), -1) for k in kc])
        mh = np.array([pos.get(int(k), -1) for k in kh])
        ic, ih = np.nonzero(mc >= 0)[0], np.nonzero(mh >= 0)[0]
        G_c = sp.csr_matrix((np.ones(len(ic)), (mc[ic], ic)), shape=(len(keys), nc))
        G_h = sp.csr_matrix((np.ones(len(ih)), (mh[ih], ih)), shape=(len(keys), R.nh))
        Bc = G_c @ sp.diags(c.inv)
        Bs = G_h @ sp.diags(h.inv) @ Pd
        pre = G_h @ (h.inv * h.q)
        add(Bc, Bs, (), np.asarray(l_) - pre, np.asarray(u_) - pre,
            [f'limit.{lim.name}[{k}]' for k in keys])
    # FX exposure of the foreign currencies
    lm = p.fx_exposure_max * R.base
    Bc, Bs, pre = post(h.vccy, c.vccy)
    for k in range(1, C):
        add(Bc[k], Bs[k], [(0, o_cash + k, float(R.fx[k]))], R.liab_v[k] - lm - pre[k],
            R.liab_v[k] + lm - pre[k], [f'fxexp[{CCY[k]}]'])
    # turnover and derivative notional
    add(sp.csr_matrix(c.absinv[None, :]), sp.csr_matrix((P.T @ h.absinv)[None, :]), (),
        -INF, p.turnover_max * R.base, ['turnover'])
    add(sp.csr_matrix(c.notional[None, :]), sp.csr_matrix(-(P.T @ h.notional)[None, :]), (),
        -INF, p.deriv_notional_max * R.base - float(h.absq @ h.notional), ['notional'])
    A = sp.vstack(rows, format='csc')
    A.eliminate_zeros()
    # objective (with the tie-break; constant kept apart)
    cost = np.zeros(n)
    cost[:nc] = p.cost_weight * c.cost - p.carry_weight * c.carry + R.tb
    cost[o_sell:o_cash] = p.cost_weight * (P.T @ h.cost) - p.carry_weight * (Pd.T @ h.carry)
    cost[o_fx:o_buf] = p.cost_weight * R.pcost
    cost[o_un:n] = p.kr_penalty
    const = -p.carry_weight * float(h.q @ h.carry)
    lb = np.zeros(n)
    ub = np.full(n, INF)
    ub[o_sell:o_cash] = 1.0
    ub[o_un:o_ov] = R.band
    ub[o_ov:n] = R.band
    cols = dict(buy=(0, nc), sell=(o_sell, o_cash), cash=(o_cash, o_fx), fx=(o_fx, o_buf),
                buf=(o_buf, o_buf + 1), kr_under=(o_un, o_ov), kr_over=(o_ov, n))
    return SimpleNamespace(A=A, lo=np.concatenate(lo), hi=np.concatenate(hi), cost=cost,
                           const=const, lb=lb, ub=ub, names=names, cols=cols, n=n)
