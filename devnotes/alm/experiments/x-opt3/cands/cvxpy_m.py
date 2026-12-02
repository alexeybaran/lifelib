"""The X-OPT mandate (grouped sells) in CVXPY: vector variables, numpy/scipy data, matrix
algebra; group sums through constant 0/1 matrices.  Variants: default = data as constants
(the whole problem is canonicalised each decision); ``dpp`` = every number that changes
between decisions is a ``cp.Parameter`` (disciplined parametrised programming): the first
solve canonicalises once, later decisions only set parameter values and re-solve."""
import time

import cvxpy as cp
import numpy as np
import scipy.sparse as sp

from compare.common import limit_rows
from harness.common import HIGHS_OPTS
from cands import names

DPP = False


def variant(v):
    global DPP
    DPP = v == 'dpp'


class M:
    pass


def onehot(codes, keys, n):
    """[len(keys) x n] 0/1 matrix: row k picks the entries whose code is keys[k]."""
    pos = {k: i for i, k in enumerate(keys)}
    r = np.array([pos.get(int(k), -1) for k in codes])
    i = np.nonzero(r >= 0)[0]
    return sp.csr_matrix((np.ones(len(i)), (r[i], i)), shape=(len(keys), n))


def data(R):
    """Every number that changes between decisions (the parameter values)."""
    c, h = R.c, R.h
    hs = np.nonzero(h.grp >= 0)[0]
    return dict(c_price=c.price, h_proceeds=h.proceeds[hs], c_kr=c.kr, h_kr=h.kr[hs],
                c_lad=c.lad, h_lad=h.lad[hs], c_dvd=c.dvd, h_dvd=h.dvd[hs], c_inv=c.inv,
                h_inv=h.inv[hs], c_vccy=c.vccy, h_vccy=h.vccy[hs], c_absinv=c.absinv,
                h_absinv=h.absinv[hs], c_cost=c.cost, h_cost=h.cost[hs], c_carry=c.carry,
                h_carry=h.carry[hs], L_kr=R.L_kr, band=R.band, liab_lad=R.liab_lad,
                cash0=R.cash0,
                pre_kr=h.q @ h.kr, pre_lad=h.q @ h.lad, pre_dvd=float(h.q @ h.dvd),
                pre_vccy=h.q @ h.vccy, pre_carry=float(h.q @ h.carry),
                **{f'pre_{lim.name}': onehot(getattr(h, lim.attr), limit_rows(R, lim)[0], R.nh)
                   @ (h.inv * h.q) for lim in R.p.limits if limit_rows(R, lim)[0]})


def build(R):
    p, c, h = R.p, R.c, R.h
    d = data(R)
    if DPP:
        P = {k: cp.Parameter(np.shape(v), value=v, name=k) for k, v in d.items()}
    else:
        P = {k: v for k, v in d.items()}
    hs = np.nonzero(h.grp >= 0)[0]
    nh = len(hs)
    buy = cp.Variable(R.nc, name='buy', bounds=[0, None])
    sell = cp.Variable(R.ng, name='sell', bounds=[0, 1])
    cash = cp.Variable(R.C, name='cash', bounds=[0, None])
    fx = cp.Variable(len(R.pf), name='fx', bounds=[0, None])
    buf = cp.Variable(name='buf', bounds=[0, None])
    under = cp.Variable(R.C * R.J, name='kr_under', nonneg=True)
    over = cp.Variable(R.C * R.J, name='kr_over', nonneg=True)
    S = sp.csr_matrix((h.free[hs], (np.arange(nh), h.grp[hs])), shape=(nh, R.ng))
    sold = S @ sell                                        # units sold per sellable held unit
    dheld = cp.multiply(-h.sgn[hs], sold)                  # signed change of each held unit
    Cc, Ch = onehot(c.ccy, range(R.C), R.nc), onehot(h.ccy[hs], range(R.C), nh)
    Fo, Fi = onehot(R.pf, range(R.C), len(R.pf)), onehot(R.pt, range(R.C), len(R.pf))
    lad_ccy = onehot(np.repeat(np.arange(R.C), R.nb), range(R.C), R.C * R.nb).T

    def post(a_c, a_h, pre):                               # attribute over post-trade units
        return a_c.T @ buy + a_h.T @ dheld + pre

    cons = {}
    cons['cash'] = (cash + Cc @ cp.multiply(P['c_price'], buy) - Ch @ cp.multiply(P['h_proceeds'], sold)
                    + Fo @ fx - Fi @ cp.multiply(R.prate, fx) == P['cash0'])
    cons['kr'] = post(P['c_kr'], P['h_kr'], P['pre_kr']) + under - over == P['L_kr']
    cons['ladder'] = post(P['c_lad'], P['h_lad'], P['pre_lad']) + lad_ccy @ cash >= P['liab_lad']
    cons['mincash'] = R.fx @ cash - buf >= p.min_cash_share * R.base
    vm = P['c_dvd'] @ buy + P['h_dvd'] @ dheld + P['pre_dvd']
    cons['vm.up'] = buf + vm >= 0
    cons['vm.down'] = buf - vm >= 0
    for lim in p.limits:
        keys, lo, hi = limit_rows(R, lim)
        if not keys:
            continue
        Gc = onehot(getattr(c, lim.attr), keys, R.nc)
        Gh = onehot(getattr(h, lim.attr), keys, R.nh)
        pre = P[f'pre_{lim.name}']             # a parameter: data left as a constant goes stale
        e = Gc @ cp.multiply(P['c_inv'], buy) + Gh[:, hs] @ cp.multiply(P['h_inv'], dheld) + pre
        cons[f'limit.{lim.name}'] = e <= np.asarray(hi)
        if any(l_ > 0 for l_ in lo):
            cons[f'limit.{lim.name}.lo'] = e >= np.asarray(lo)
    lm = p.fx_exposure_max * R.base
    e = post(P['c_vccy'], P['h_vccy'], P['pre_vccy']) + cp.multiply(R.fx, cash)
    cons['fxexp.hi'] = e[1:] <= R.liab_v[1:] + lm
    cons['fxexp.lo'] = e[1:] >= R.liab_v[1:] - lm
    cons['turnover'] = P['c_absinv'] @ buy + P['h_absinv'] @ sold <= p.turnover_max * R.base
    cons['notional'] = (float(h.absq @ h.notional) + c.notional @ buy - h.notional[hs] @ sold
                        <= p.deriv_notional_max * R.base)
    cons['kr.band'] = cp.hstack([under, over]) <= cp.hstack([P['band'], P['band']])
    obj = (p.cost_weight * (P['c_cost'] @ buy + P['h_cost'] @ sold + R.pcost @ fx)
           - p.carry_weight * (P['c_carry'] @ buy + P['h_carry'] @ dheld + P['pre_carry'])
           + p.kr_penalty * (cp.sum(under) + cp.sum(over)) + R.tb @ buy)
    prob = cp.Problem(cp.Minimize(obj), list(cons.values()))
    out = M()
    out.prob, out.cons, out.buy, out.P = prob, cons, buy, P
    out.labels = dict(cash=[names.ccy(k) for k in range(R.C)], kr=[s[3:-1] for s in names.kr(R)],
                      ladder=[s[7:-1] for s in names.ladder(R)])
    for lim in p.limits:
        out.labels[f'limit.{lim.name}'] = limit_rows(R, lim)[0]
        out.labels[f'limit.{lim.name}.lo'] = limit_rows(R, lim)[0]
    out.labels['fxexp.hi'] = out.labels['fxexp.lo'] = [names.ccy(k) for k in range(1, R.C)]
    return out


def solve(M_):
    M_.prob.solve(solver=cp.HIGHS, highs_options={k: v for k, v in HIGHS_OPTS.items() if k != 'output_flag'})
    st = M_.prob.solver_stats
    M_.t_solver = st.solve_time
    M_.t_compile = M_.prob.compilation_time
    return M_.prob.status


def extract(M_):
    xb = M_.buy.value
    duals = {}
    for name, con in M_.cons.items():
        d = np.atleast_1d(con.dual_value)
        lab = M_.labels.get(name)
        for i in np.nonzero(d)[0]:
            duals[f'{name}[{lab[i]}]' if lab is not None and len(d) > 1 else name] = float(d[i])
    return M_.prob.value, xb, duals


def update(M_, R):
    if not DPP:
        return build(R)
    for k, v in data(R).items():
        M_.P[k].value = v
    return M_
