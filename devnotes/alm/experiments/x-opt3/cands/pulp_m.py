"""The X-OPT mandate (grouped sells) in PuLP (4.x, Rust core), written as a PuLP user would:
one variable object per decision variable, lpSum over generators.  X-OPT2's code with rows
named by business label.  PuLP replaces characters such as '[', ']', ',' and '-' in names."""
import time

import numpy as np
import pulp

from compare.common import limit_rows
from harness.common import HIGHS_OPTS
from cands import names


class M:
    pass


def build(R):
    p, c, h = R.p, R.c, R.h
    prob = pulp.LpProblem('xopt', pulp.LpMinimize)
    V = getattr(prob, 'add_variable', None) or pulp.LpVariable     # PuLP 4 | PuLP 2
    buy = [V(f'buy_{i}', lowBound=0) for i in range(R.nc)]
    sell = [V(f'sell_{g}', lowBound=0, upBound=1) for g in range(R.ng)]
    cash = [V(f'cash_{k}', lowBound=0) for k in range(R.C)]
    fx = [V(f'fx_{k}', lowBound=0) for k in range(len(R.pf))]
    buf = V('buf', lowBound=0)
    hs = np.nonzero(h.grp >= 0)[0]                    # sellable held units
    sold_w = h.free * (h.grp >= 0)                     # units sold per unit of its group

    def lsum(coefs, vars_):
        return pulp.lpSum(float(a) * v for v, a in zip(vars_, coefs) if a != 0)

    def post(ah, ac, hi=None, ci=None):
        """sum of attribute over post-trade units (held a_h q - a_h sgn sold, + a_c buy)."""
        hi = np.arange(R.nh) if hi is None else hi
        ci = np.arange(R.nc) if ci is None else ci
        hk = np.intersect1d(hi, hs)
        return (float(ah[hi] @ h.q[hi]) + lsum(ac[ci], [buy[i] for i in ci])
                - lsum(ah[hk] * h.sgn[hk] * sold_w[hk], [sell[g] for g in h.grp[hk]]))

    for k in range(R.C):
        ci, hk = np.nonzero(c.ccy == k)[0], np.nonzero((h.ccy == k) & (h.grp >= 0))[0]
        prob += (cash[k] + lsum(c.price[ci], [buy[i] for i in ci])
                 - lsum(h.proceeds[hk] * sold_w[hk], [sell[g] for g in h.grp[hk]])
                 + pulp.lpSum(fx[j] for j in range(len(R.pf)) if R.pf[j] == k)
                 - pulp.lpSum(R.prate[j] * fx[j] for j in range(len(R.pf)) if R.pt[j] == k)
                 == R.cash0[k], f'cash[{names.ccy(k)}]')
    under = [V(f'kr_under_{j}', 0, R.band[j]) for j in range(R.C * R.J)]
    over = [V(f'kr_over_{j}', 0, R.band[j]) for j in range(R.C * R.J)]
    for j, nm in enumerate(names.kr(R)):
        prob += post(h.kr[:, j], c.kr[:, j]) + under[j] - over[j] == R.L_kr[j], nm
    for j, nm in enumerate(names.ladder(R)):
        prob += post(h.lad[:, j], c.lad[:, j]) + cash[j // R.nb] >= R.liab_lad[j], nm
    prob += pulp.lpSum(R.fx[k] * cash[k] for k in range(R.C)) - buf >= p.min_cash_share * R.base, 'mincash'
    vm = post(h.dvd, c.dvd)
    prob += buf + vm >= 0, 'vm.up'
    prob += buf - vm >= 0, 'vm.down'
    for lim in p.limits:
        keys, lo, hi = limit_rows(R, lim)
        for k, l_, u_ in zip(keys, lo, hi):
            e = post(h.inv, c.inv, np.nonzero(getattr(h, lim.attr) == k)[0],
                     np.nonzero(getattr(c, lim.attr) == k)[0])
            prob += e <= u_, f'limit.{lim.name}[{k}]'
            if l_ > 0:
                prob += e >= l_, f'limit.{lim.name}[{k}].lo'
    lim = p.fx_exposure_max * R.base
    for k in range(1, R.C):
        e = post(h.vccy[:, k], c.vccy[:, k]) + R.fx[k] * cash[k]
        prob += e <= R.liab_v[k] + lim, f'fxexp[{names.ccy(k)}].hi'
        prob += e >= R.liab_v[k] - lim, f'fxexp[{names.ccy(k)}].lo'
    prob += (lsum(c.absinv, buy) + lsum(h.absinv[hs] * sold_w[hs], [sell[g] for g in h.grp[hs]])
             <= p.turnover_max * R.base, 'turnover')
    prob += (float(h.absq @ h.notional) + lsum(c.notional, buy)
             - lsum(h.notional[hs] * sold_w[hs], [sell[g] for g in h.grp[hs]])
             <= p.deriv_notional_max * R.base, 'notional')
    prob += (p.cost_weight * (lsum(c.cost, buy)
                              + lsum(h.cost[hs] * sold_w[hs], [sell[g] for g in h.grp[hs]])
                              + lsum(R.pcost, fx))
             - p.carry_weight * post(h.carry, c.carry)
             + p.kr_penalty * (pulp.lpSum(under) + pulp.lpSum(over)) + lsum(R.tb, buy))
    m = M()
    m.prob, m.buy = prob, buy
    return m


def solve(m):
    s = pulp.HiGHS(msg=False, mip=False, **{k: v for k, v in HIGHS_OPTS.items()
                                             if k != 'output_flag'})
    m.st = m.prob.solve(s)
    h = m.prob.solverModel
    m.t_solver = h.getRunTime()
    return str(m.st.status)


def extract(m):
    xb = np.array([v.varValue or 0.0 for v in m.buy])
    cons = m.prob.constraints() if callable(m.prob.constraints) else list(m.prob.constraints.values())
    duals = {con.name: con.pi for con in cons if con.pi}
    return pulp.value(m.prob.objective), xb, duals
