"""The X-OPT mandate (grouped sells) in the minimal own layer (``minlayer/mini.py``)."""
import numpy as np

from compare.common import limit_rows
from cands import names
from minlayer.mini import Model


class M:
    pass


def build(R):
    p, c, h, C = R.p, R.c, R.h, R.C
    CCY = [names.ccy(k) for k in range(C)]
    KR = [s[3:-1] for s in names.kr(R)]                       # 'EUR,10y'
    LAD = [s[7:-1] for s in names.ladder(R)]                  # 'EUR,b3'
    m = Model()
    buy = m.var('buy', R.nc)
    sell = m.var('sell', R.ng, ub=1.0)                        # share of each group sold
    cash = m.var('cash', C, labels=CCY)
    fx = m.var('fx', len(R.pf))
    buf = m.var('buf', 1)
    hs = np.nonzero(h.grp >= 0)[0]                            # sellable held units
    H = lambda a: a[hs]
    sold = sell.take(h.grp[hs], weight=h.free[hs])            # units sold per held unit
    dheld = sold * -h.sgn[hs]                                  # signed change per held unit
    by_ccy = dict(keys=range(C), names=lambda k: CCY[k])

    def post(ac, ah, labels=None):                            # an attribute after the trades
        return m.const(h.q @ ah, labels) + ac.T @ buy + H(ah).T @ dheld

    m.subject_to('cash', cash == m.const(R.cash0, CCY) - (c.price * buy).sum(by=c.ccy, **by_ccy)
                 + (H(h.proceeds) * sold).sum(by=H(h.ccy), **by_ccy)
                 - fx.sum(by=R.pf, **by_ccy) + (R.prate * fx).sum(by=R.pt, **by_ccy))
    m.subject_to('kr', post(c.kr, h.kr, KR) == R.L_kr, soft=p.kr_penalty, band=R.band)
    m.subject_to('ladder', post(c.lad, h.lad, LAD) + cash.take(np.repeat(np.arange(C), R.nb))
                 >= R.liab_lad)
    m.subject_to('mincash', R.fx @ cash - buf >= p.min_cash_share * R.base)
    vm = post(c.dvd, h.dvd)
    m.subject_to('vm.up', buf + vm >= 0.0)
    m.subject_to('vm.down', buf - vm >= 0.0)
    for lim in p.limits:
        keys, lo, hi = limit_rows(R, lim)
        if keys:
            at = lim.attr
            e = ((c.inv * buy).sum(by=getattr(c, at), keys=keys)
                 + (H(h.inv) * dheld).sum(by=H(getattr(h, at)), keys=keys)
                 + m.const(h.inv * h.q).sum(by=getattr(h, at), keys=keys))
            m.subject_to(f'limit.{lim.name}', e, lo=lo, hi=hi)
    lm = p.fx_exposure_max * R.base
    m.subject_to('fxexp', (post(c.vccy, h.vccy, CCY) + cash * R.fx).sel(CCY[1:]),
                 lo=R.liab_v[1:] - lm, hi=R.liab_v[1:] + lm)
    m.subject_to('turnover', c.absinv @ buy + H(h.absinv) @ sold <= p.turnover_max * R.base)
    m.subject_to('notional', float(h.absq @ h.notional) + c.notional @ buy - H(h.notional) @ sold
                 <= p.deriv_notional_max * R.base)
    m.minimize(cost=p.cost_weight * (c.cost @ buy + H(h.cost) @ sold + R.pcost @ fx),
               carry=-p.carry_weight * post(c.carry, h.carry))
    m.tiebreak(buy, R.tb)
    o = M()
    o.m, o.buy = m, buy
    return o


def solve(M_):
    import time
    M_.sol = M_.m.solve()
    M_.t_solver = M_.sol.r['highs'].getRunTime()
    return M_.sol.status


def extract(M_):
    s = M_.sol
    xb = s[M_.buy]
    duals = dict(s.binding(10**6))
    return s.objective + float(xb @ M_.m.tb[0][1]), xb, duals
