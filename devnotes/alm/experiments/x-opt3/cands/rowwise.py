"""The mandate as named rows of numpy coefficient arrays over the decision blocks -- the
user's model code for the row-wise libraries (PyOptInterface, OR-tools model_builder and
MathOpt, python-mip).  ``rows(R)`` -> ([(name, 'eq'|'le'|'ge', {block: coefs}, rhs)],
objective {block: coefs}, objective constant).  Blocks: buy, sell (or sellh: per sellable
held unit, the coefficient of its group's variable), cash, fx, buf, under, over."""
import numpy as np

from compare.common import limit_rows
from cands import names


def rows(R, per_held=False):
    """The mandate as (name, sense, [(coef array, var index array)...], constant-adjusted rhs).
    Shared by build and update; this is the user's model code."""
    p, c, h = R.p, R.c, R.h
    hs = np.nonzero(h.grp >= 0)[0]
    w = h.free[hs]
    g = h.grp[hs]

    def post(ah, ac, hm=None, cm=None):
        """(cand coefs, held-group coefs, pre-trade constant) of an attribute post trade."""
        cm = slice(None) if cm is None else cm
        ach = np.zeros(R.nc); ach[cm] = ac[cm]
        hk = np.ones(R.nh, bool) if hm is None else hm
        return ach, -(ah[hs] * h.sgn[hs] * w) * hk[hs], float(ah[hk] @ h.q[hk])

    out = []
    for k in range(R.C):
        ci = c.ccy == k
        sg = -h.proceeds[hs] * w * (h.ccy[hs] == k)
        fxc = np.where(R.pf == k, 1.0, 0.0) - np.where(R.pt == k, R.prate, 0.0)
        out.append((f'cash[{names.ccy(k)}]', 'eq', dict(buy=np.where(ci, c.price, 0.0), sellh=sg,
                    fx=fxc, cash=np.eye(R.C)[k]), R.cash0[k]))
    for j, nm in enumerate(names.kr(R)):
        bc, bs, pre = post(h.kr[:, j], c.kr[:, j])
        e = np.zeros(R.C * R.J); e[j] = 1.0
        out.append((nm, 'eq', dict(buy=bc, sellh=bs, under=e, over=-e), R.L_kr[j] - pre))
    for j, nm in enumerate(names.ladder(R)):
        bc, bs, pre = post(h.lad[:, j], c.lad[:, j])
        out.append((nm, 'ge', dict(buy=bc, sellh=bs, cash=np.eye(R.C)[j // R.nb]), R.liab_lad[j] - pre))
    out.append(('mincash', 'ge', dict(cash=R.fx, buf=np.ones(1) * -1), p.min_cash_share * R.base))
    bc, bs, pre = post(h.dvd, c.dvd)
    out.append(('vm.up', 'ge', dict(buy=bc, sellh=bs, buf=np.ones(1)), -pre))
    out.append(('vm.down', 'ge', dict(buy=-bc, sellh=-bs, buf=np.ones(1)), pre))
    for lim in p.limits:
        keys, lo, hi = limit_rows(R, lim)
        for k, l_, u_ in zip(keys, lo, hi):
            bc, bs, pre = post(h.inv, c.inv, getattr(h, lim.attr) == k, getattr(c, lim.attr) == k)
            out.append((f'limit.{lim.name}[{k}]', 'le', dict(buy=bc, sellh=bs), u_ - pre))
            if l_ > 0:
                out.append((f'limit.{lim.name}[{k}].lo', 'ge', dict(buy=bc, sellh=bs), l_ - pre))
    lm = p.fx_exposure_max * R.base
    for k in range(1, R.C):
        bc, bs, pre = post(h.vccy[:, k], c.vccy[:, k])
        cc = np.eye(R.C)[k] * R.fx[k]
        out.append((f'fxexp[{names.ccy(k)}].hi', 'le', dict(buy=bc, sellh=bs, cash=cc), R.liab_v[k] + lm - pre))
        out.append((f'fxexp[{names.ccy(k)}].lo', 'ge', dict(buy=bc, sellh=bs, cash=cc), R.liab_v[k] - lm - pre))
    out.append(('turnover', 'le', dict(buy=c.absinv, sellh=h.absinv[hs] * w),
                p.turnover_max * R.base))
    out.append(('notional', 'le', dict(buy=c.notional, sellh=-h.notional[hs] * w),
                p.deriv_notional_max * R.base - float(h.absq @ h.notional)))
    bc, bs, pre = post(h.carry, c.carry)
    obj = dict(buy=p.cost_weight * c.cost - p.carry_weight * bc + R.tb,
               sellh=p.cost_weight * h.cost[hs] * w - p.carry_weight * bs,
               fx=p.cost_weight * R.pcost, under=np.full(R.C * R.J, p.kr_penalty),
               over=np.full(R.C * R.J, p.kr_penalty))
    if not per_held:                      # aggregate per held unit -> per sell group
        for t in [o[2] for o in out] + [obj]:
            if 'sellh' in t:
                t['sell'] = np.bincount(g, t.pop('sellh'), minlength=R.ng)
    return out, obj, -p.carry_weight * pre
