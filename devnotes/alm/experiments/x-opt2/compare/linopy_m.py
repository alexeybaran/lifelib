"""The X-OPT mandate (grouped sells) in linopy: variables over xarray coordinates, vectorised
expressions, groupby sums.  Grouped sums over different label sets are combined with an
explicit ``join='outer'`` (linopy's default legacy semantics aligns equal-sized coordinates
by position -- a silently wrong model; see REPORT)."""
import warnings

import linopy
import numpy as np
import pandas as pd
import xarray as xr

from compare.common import limit_rows, HIGHS_OPTS

warnings.filterwarnings('ignore', category=FutureWarning)


def build(R):
    p, c, h = R.p, R.c, R.h
    m = linopy.Model()
    CJ, CB = R.C * R.J, R.C * R.nb
    cand = pd.RangeIndex(R.nc, name='cand')
    buy = m.add_variables(lower=0, coords=[cand], name='buy')
    sell = m.add_variables(lower=0, upper=1, coords=[pd.RangeIndex(R.ng, name='grp')], name='sell')
    cash = m.add_variables(lower=0, coords=[pd.RangeIndex(R.C, name='ccy')], name='cash')
    fx = m.add_variables(lower=0, coords=[pd.RangeIndex(len(R.pf), name='pair')], name='fx')
    buf = m.add_variables(lower=0, name='buf')
    hs = np.nonzero(h.grp >= 0)[0]
    Hd = lambda a: xr.DataArray(a[hs], dims='held')
    Cd = lambda a: xr.DataArray(a, dims='cand')
    sold = sell.isel(grp=Hd(h.grp)) * Hd(h.free)                   # units sold, per held unit
    d_held = sold * Hd(-h.sgn)                                       # signed change

    def post(ah, ac, dim, pre=True):
        """attribute over post-trade units; ah/ac carry an extra dimension ``dim`` or none."""
        Ah = xr.DataArray(ah[hs], dims=('held',) + ((dim,) if ah.ndim > 1 else ()))
        Ac = xr.DataArray(ac, dims=('cand',) + ((dim,) if ac.ndim > 1 else ()))
        e = (Ac * buy).sum('cand') + (Ah * d_held).sum('held')
        return e + xr.DataArray(h.q @ ah, dims=(dim,) if ah.ndim > 1 else ()) if pre else e

    m.add_constraints(cash + (Cd(c.price) * buy).groupby(Cd(c.ccy).rename('ccy')).sum()
                      .sub((Hd(h.proceeds) * sold).groupby(Hd(h.ccy).rename('ccy')).sum(), join='outer')
                      .add(fx.groupby(xr.DataArray(R.pf, dims='pair', name='ccy')).sum(), join='outer')
                      .sub((xr.DataArray(R.prate, dims='pair') * fx)
                           .groupby(xr.DataArray(R.pt, dims='pair', name='ccy')).sum(), join='outer')
                      == xr.DataArray(R.cash0, dims='ccy'), name='cash')
    krk = pd.RangeIndex(CJ, name='krk')
    under = m.add_variables(lower=0, upper=xr.DataArray(R.band, dims='krk'), coords=[krk], name='kr_under')
    over = m.add_variables(lower=0, upper=xr.DataArray(R.band, dims='krk'), coords=[krk], name='kr_over')
    m.add_constraints(post(h.kr, c.kr, 'krk') + under - over == xr.DataArray(R.L_kr, dims='krk'),
                      name='kr')
    onehot = xr.DataArray(np.repeat(np.eye(R.C), R.nb, axis=0), dims=('lad', 'ccy'))
    m.add_constraints(post(h.lad, c.lad, 'lad') + (onehot * cash).sum('ccy')
                      >= xr.DataArray(R.liab_lad, dims='lad'), name='ladder')
    m.add_constraints((xr.DataArray(R.fx, dims='ccy') * cash).sum() - buf
                      >= p.min_cash_share * R.base, name='mincash')
    vm = post(h.dvd, c.dvd, None)
    m.add_constraints(buf + vm >= 0, name='vm_up')
    m.add_constraints(buf - vm >= 0, name='vm_down')
    for lim in p.limits:
        keys, lo, hi = limit_rows(R, lim)
        if not keys:
            continue
        ga = lambda a: a.rename(lim.attr)
        e = ((Cd(c.inv) * buy).groupby(ga(Cd(getattr(c, lim.attr)))).sum()
             .add((Hd(h.inv) * d_held).groupby(ga(Hd(getattr(h, lim.attr)))).sum(),
                  join='outer'))
        pre = pd.Series(h.inv * h.q).groupby(getattr(h, lim.attr)).sum()
        k = xr.DataArray(keys, dims=lim.attr)
        e = e.sel({lim.attr: k}) + xr.DataArray(pre.reindex(keys, fill_value=0.0).values, dims=lim.attr)
        m.add_constraints(e <= xr.DataArray(hi, dims=lim.attr), name=f'limit_{lim.name}')
        m.add_constraints(e >= xr.DataArray(lo, dims=lim.attr), name=f'limit_{lim.name}_lo')
    lim = p.fx_exposure_max * R.base
    e = post(h.vccy, c.vccy, 'ccy') + xr.DataArray(R.fx, dims='ccy') * cash
    e = e.isel(ccy=slice(1, None))
    lv = xr.DataArray(R.liab_v[1:], dims='ccy')
    m.add_constraints(e <= lv + lim, name='fxexp_hi')
    m.add_constraints(e >= lv - lim, name='fxexp_lo')
    m.add_constraints((Cd(c.absinv) * buy).sum() + (Hd(h.absinv) * sold).sum()
                      <= p.turnover_max * R.base, name='turnover')
    m.add_constraints(float(h.absq @ h.notional) + (Cd(c.notional) * buy).sum()
                      - (Hd(h.notional) * sold).sum() <= p.deriv_notional_max * R.base, name='notional')
    obj = (p.cost_weight * ((Cd(c.cost) * buy).sum() + (Hd(h.cost) * sold).sum()
                            + (xr.DataArray(R.pcost, dims='pair') * fx).sum())
           - p.carry_weight * post(h.carry, c.carry, None, pre=False)     # no constants allowed
           + p.kr_penalty * (under.sum() + over.sum()) + (Cd(R.tb) * buy).sum())
    m.add_objective(obj)
    return m, dict(buy=buy, const=float(-p.carry_weight * (h.q @ h.carry)))


def solve(m, V):
    st, cond = m.solve('highs', **HIGHS_OPTS)
    xb = V['buy'].solution.values
    duals = {}
    for name in m.constraints:
        d = m.constraints[name].dual.values.ravel()
        for i in np.nonzero(d)[0]:
            duals[f'{name}[{i}]'] = float(d[i])
    return cond, float(m.objective.value), xb, duals
