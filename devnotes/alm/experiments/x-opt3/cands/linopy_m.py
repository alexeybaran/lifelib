"""The X-OPT mandate (grouped sells) in linopy: variables over xarray coordinates, vectorised
expressions, groupby sums (X-OPT2's code; rows over business coordinates).  Variants:
default = linopy's defaults (legacy semantics, default io_api);
``tuned`` = v1 semantics (strict alignment: mismatched coordinates raise), io_api='direct',
no names passed to the solver; ``update`` keeps the model and the attached HiGHS instance
between decisions (linopy's persistent re-solve) and changes only the data arrays."""
import time
import warnings

import linopy
import numpy as np
import pandas as pd
import xarray as xr

from compare.common import limit_rows
from harness.common import HIGHS_OPTS
from almopt.state import CCY, KEYS

warnings.filterwarnings('ignore', category=FutureWarning)
TUNED = False


def variant(v):
    global TUNED
    TUNED = v in ('tuned', 'update')
    if TUNED:
        linopy.options['semantics'] = 'v1'


class M:
    pass


def build(R):
    p, c, h = R.p, R.c, R.h
    m = linopy.Model()
    CJ, CB = R.C * R.J, R.C * R.nb
    cand = pd.RangeIndex(R.nc, name='cand')
    ccy = pd.Index(list(CCY[:R.C]), name='ccy')
    buy = m.add_variables(lower=0, coords=[cand], name='buy')
    sell = m.add_variables(lower=0, upper=1, coords=[pd.RangeIndex(R.ng, name='grp')], name='sell')
    cash = m.add_variables(lower=0, coords=[ccy], name='cash')
    fx = m.add_variables(lower=0, coords=[pd.RangeIndex(len(R.pf), name='pair')], name='fx')
    buf = m.add_variables(lower=0, name='buf')
    hs = np.nonzero(h.grp >= 0)[0]
    Hd = lambda a: xr.DataArray(a[hs], dims='held')
    Cd = lambda a: xr.DataArray(a, dims='cand')
    sold = sell.isel(grp=Hd(h.grp)) * Hd(h.free)                   # units sold, per held unit
    d_held = sold * Hd(-h.sgn)                                       # signed change
    krk = pd.MultiIndex.from_product([CCY[:R.C], KEYS[:R.J]], names=('kccy', 'key'))
    krk = pd.Index([f'{a},{b}' for a, b in krk], name='krk')
    lad = pd.Index([f'{CCY[j // R.nb]},b{j % R.nb + 1}' for j in range(CB)], name='lad')
    dims = dict(krk=krk, lad=lad, ccy=ccy)

    def post(ah, ac, dim, pre=True):
        """attribute over post-trade units; ah/ac carry an extra dimension ``dim`` or none."""
        co = {dim: dims[dim]} if dim else {}
        Ah = xr.DataArray(ah[hs], dims=('held',) + ((dim,) if ah.ndim > 1 else ()), coords=co)
        Ac = xr.DataArray(ac, dims=('cand',) + ((dim,) if ac.ndim > 1 else ()), coords=co)
        e = (Ac * buy).sum('cand') + (Ah * d_held).sum('held')
        return e + xr.DataArray(h.q @ ah, dims=(dim,) if ah.ndim > 1 else (), coords=co) if pre else e

    byccy = lambda a, d: xr.DataArray(np.asarray(CCY)[a], dims=d, name='ccy')
    al = lambda e: e.sel(ccy=list(ccy))         # groupby sorts the labels: align explicitly
    m.add_constraints(cash + al((Cd(c.price) * buy).groupby(byccy(c.ccy, 'cand')).sum())
                      - al((Hd(h.proceeds) * sold).groupby(byccy(h.ccy[hs], 'held')).sum())
                      + al(fx.groupby(byccy(R.pf, 'pair')).sum())
                      - al((xr.DataArray(R.prate, dims='pair') * fx).groupby(byccy(R.pt, 'pair')).sum())
                      == xr.DataArray(R.cash0, dims='ccy', coords=dict(ccy=ccy)), name='cash')
    under = m.add_variables(lower=0, upper=xr.DataArray(R.band, dims='krk', coords=dict(krk=krk)),
                            coords=[krk], name='kr_under')
    over = m.add_variables(lower=0, upper=xr.DataArray(R.band, dims='krk', coords=dict(krk=krk)),
                           coords=[krk], name='kr_over')
    m.add_constraints(post(h.kr, c.kr, 'krk') + under - over
                      == xr.DataArray(R.L_kr, dims='krk', coords=dict(krk=krk)), name='kr')
    onehot = xr.DataArray(np.repeat(np.eye(R.C), R.nb, axis=0), dims=('lad', 'ccy'),
                          coords=dict(lad=lad, ccy=ccy))
    m.add_constraints(post(h.lad, c.lad, 'lad') + (onehot * cash).sum('ccy')
                      >= xr.DataArray(R.liab_lad, dims='lad', coords=dict(lad=lad)), name='ladder')
    m.add_constraints((xr.DataArray(R.fx, dims='ccy', coords=dict(ccy=ccy)) * cash).sum() - buf
                      >= p.min_cash_share * R.base, name='mincash')
    vm = post(h.dvd, c.dvd, None)
    m.add_constraints(buf + vm >= 0, name='vm.up')
    m.add_constraints(buf - vm >= 0, name='vm.down')
    for lim in p.limits:
        keys, lo, hi = limit_rows(R, lim)
        if not keys:
            continue
        ga = lambda a: a.rename(lim.attr)
        e = ((Cd(c.inv) * buy).groupby(ga(Cd(getattr(c, lim.attr)))).sum()
             .add((Hd(h.inv) * d_held).groupby(ga(Hd(getattr(h, lim.attr)))).sum(),
                  join='outer'))
        pre = pd.Series(h.inv * h.q).groupby(getattr(h, lim.attr)).sum()
        k = xr.DataArray(keys, dims=lim.attr, coords={lim.attr: keys})
        e = e.sel({lim.attr: k}) + xr.DataArray(pre.reindex(keys, fill_value=0.0).values,
                                                dims=lim.attr, coords={lim.attr: keys})
        m.add_constraints(e <= xr.DataArray(hi, dims=lim.attr, coords={lim.attr: keys}),
                          name=f'limit.{lim.name}')
        if any(l_ > 0 for l_ in lo):
            m.add_constraints(e >= xr.DataArray(lo, dims=lim.attr, coords={lim.attr: keys}),
                              name=f'limit.{lim.name}.lo')
    lm = p.fx_exposure_max * R.base
    e = post(h.vccy, c.vccy, 'ccy') + xr.DataArray(R.fx, dims='ccy', coords=dict(ccy=ccy)) * cash
    e = e.isel(ccy=slice(1, None))
    lv = xr.DataArray(R.liab_v[1:], dims='ccy', coords=dict(ccy=ccy[1:]))
    m.add_constraints(e <= lv + lm, name='fxexp.hi')
    m.add_constraints(e >= lv - lm, name='fxexp.lo')
    m.add_constraints((Cd(c.absinv) * buy).sum() + (Hd(h.absinv) * sold).sum()
                      <= p.turnover_max * R.base, name='turnover')
    m.add_constraints(float(h.absq @ h.notional) + (Cd(c.notional) * buy).sum()
                      - (Hd(h.notional) * sold).sum() <= p.deriv_notional_max * R.base, name='notional')
    obj = (p.cost_weight * ((Cd(c.cost) * buy).sum() + (Hd(h.cost) * sold).sum()
                            + (xr.DataArray(R.pcost, dims='pair') * fx).sum())
           - p.carry_weight * post(h.carry, c.carry, None, pre=False)     # no constants allowed
           + p.kr_penalty * (under.sum() + over.sum()) + (Cd(R.tb) * buy).sum())
    m.add_objective(obj)
    out = M()
    out.m, out.buy = m, buy
    out.const = float(-p.carry_weight * (h.q @ h.carry))
    return out


def solve(M_):
    kw = dict(io_api='direct', set_names=False) if TUNED else {}
    st, cond = M_.m.solve('highs', **kw, **{k: v for k, v in HIGHS_OPTS.items()})
    h = M_.m.solver_model
    M_.t_solver = h.getRunTime() if hasattr(h, 'getRunTime') else None
    return cond


def extract(M_):
    m = M_.m
    xb = M_.buy.solution.values
    duals = {}
    for name in m.constraints:
        con = m.constraints[name]
        d = con.dual
        flat = d.values.ravel()
        if d.ndim == 0:
            if flat[0]:
                duals[name] = float(flat[0])
            continue
        lab = d.coords[d.dims[0]].values
        for i in np.nonzero(flat)[0]:
            duals[f'{name}[{lab[i]}]'] = float(flat[i])
    return float(m.objective.value) + M_.const, xb, duals
