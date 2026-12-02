"""The X-OPT mandate (grouped sells) in highspy's own modelling interface: addVariables gives
numpy object arrays of highs_var; expressions are highs_linear_expression objects."""
import highspy
import numpy as np

from compare.common import limit_rows, HIGHS_OPTS


def build(R):
    p, c, h = R.p, R.c, R.h
    m = highspy.Highs()
    m.silent()
    for k, v in HIGHS_OPTS.items():
        m.setOptionValue(k, v)
    buy = m.addVariables(R.nc, lb=0, name_prefix='buy')
    sell = m.addVariables(R.ng, lb=0, ub=1, name_prefix='sell')
    cash = m.addVariables(R.C, lb=0, name_prefix='cash')
    fx = m.addVariables(len(R.pf), lb=0, name_prefix='fx')
    buf = m.addVariable(lb=0, name='buf')
    hs = np.nonzero(h.grp >= 0)[0]
    w = h.free[hs]
    sold = sell[h.grp[hs]]                              # group variable of each held unit

    def post(ah, ac, hi=None, ci=None):
        hm = np.ones(R.nh, bool) if hi is None else hi
        cm = np.ones(R.nc, bool) if ci is None else ci
        e = (ac[cm] * buy[cm]).sum() if cm.any() else 0
        hk = hm[hs]
        if hk.any():
            e = e - (ah[hs][hk] * h.sgn[hs][hk] * w[hk] * sold[hk]).sum()
        return e + float(ah[hm] @ h.q[hm])

    cons = {}
    for k in range(R.C):
        ci, hk = c.ccy == k, h.ccy[hs] == k
        e = cash[k] + (c.price[ci] * buy[ci]).sum() - (h.proceeds[hs][hk] * w[hk] * sold[hk]).sum()
        e = e + m.qsum(fx[R.pf == k]) - (R.prate[R.pt == k] * fx[R.pt == k]).sum()
        cons[f'cash_{k}'] = m.addConstr(e == R.cash0[k], name=f'cash_{k}')
    under = m.addVariables(R.C * R.J, lb=0, ub=list(R.band), name_prefix='kr_under')
    over = m.addVariables(R.C * R.J, lb=0, ub=list(R.band), name_prefix='kr_over')
    for j in range(R.C * R.J):
        cons[f'kr_{j}'] = m.addConstr(post(h.kr[:, j], c.kr[:, j]) + under[j] - over[j]
                                      == R.L_kr[j], name=f'kr_{j}')
    for j in range(R.C * R.nb):
        cons[f'ladder_{j}'] = m.addConstr(post(h.lad[:, j], c.lad[:, j]) + cash[j // R.nb]
                                          >= R.liab_lad[j], name=f'ladder_{j}')
    cons['mincash'] = m.addConstr((R.fx * cash).sum() - buf >= p.min_cash_share * R.base,
                                  name='mincash')
    vm = post(h.dvd, c.dvd)
    cons['vm_up'] = m.addConstr(buf + vm >= 0, name='vm_up')
    cons['vm_down'] = m.addConstr(buf - vm >= 0, name='vm_down')
    for lim in p.limits:
        keys, lo, hi = limit_rows(R, lim)
        for k, l_, u_ in zip(keys, lo, hi):
            e = post(h.inv, c.inv, getattr(h, lim.attr) == k, getattr(c, lim.attr) == k)
            cons[f'limit_{lim.name}_{k}'] = m.addConstr(l_ <= e <= u_, name=f'limit_{lim.name}_{k}')
    lim = p.fx_exposure_max * R.base
    for k in range(1, R.C):
        e = post(h.vccy[:, k], c.vccy[:, k]) + R.fx[k] * cash[k]
        cons[f'fxexp_{k}'] = m.addConstr(R.liab_v[k] - lim <= e <= R.liab_v[k] + lim,
                                         name=f'fxexp_{k}')
    cons['turnover'] = m.addConstr((c.absinv * buy).sum() + (h.absinv[hs] * w * sold).sum()
                                   <= p.turnover_max * R.base, name='turnover')
    cons['notional'] = m.addConstr(float(h.absq @ h.notional) + (c.notional * buy).sum()
                                   - (h.notional[hs] * w * sold).sum()
                                   <= p.deriv_notional_max * R.base, name='notional')
    obj = (p.cost_weight * ((c.cost * buy).sum() + (h.cost[hs] * w * sold).sum()
                            + (R.pcost * fx).sum())
           - p.carry_weight * post(h.carry, c.carry)
           + p.kr_penalty * (m.qsum(under) + m.qsum(over)) + (R.tb * buy).sum())
    return m, dict(buy=buy, obj=obj, cons=cons)


def solve(m, V):
    m.minimize(V['obj'])
    st = m.modelStatusToString(m.getModelStatus())
    xb = np.asarray(m.vals(V['buy']))
    duals = {k: m.constrDual(c) for k, c in V['cons'].items()}
    return st, m.getObjectiveValue(), xb, {k: d for k, d in duals.items() if d}
