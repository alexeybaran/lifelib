"""Adapters from lifelib's G2++ generator (``economic/CashValue_ME_G2PP`` ESG) to a ScenarioSet.

The ESG's own factors are used as they are: ``x(i)``, ``y(i)``, ``accum_xy(i)`` and the
initial-curve knots (log-linear discount factors, i.e. flat forwards between knots).  The
zero curve on path s at month i for tenor tau is the G2++ closed form

    ln P(t_i, t_i + tau) = ln P^M(0, t_i + tau) - ln P^M(0, t_i)
                           + 1/2 [V(tau) - V(t_i + tau) + V(t_i)] - B_a(tau) x_i - B_b(tau) y_i

(the ESG's ``P_t_T``), stored as z = -ln P / tau; at tau = 0 the short rate x + y + phi(t_i).
``G2ppFactors.simulate`` re-implements the ESG's simulation in NumPy (same random stream,
checked equal to the Cells in tests) so that a second currency or a large set needs no
modelx model.  Paths are produced on demand (``ScenarioSet.path(s)``), one scenario at a time.

Two currencies (``two_currency``): domestic = reporting currency.  Modelled: each currency
has its own G2++ (independent factors, placeholder correlation 0), a deterministic constant
cross-currency basis beta (the foreign currency's curve collateralised in the domestic one is
its own curve shifted by beta, continuously compounded), and a lognormal FX rate whose drift
makes S * D_dom / (D_for * exp(-beta t)) a martingale (interest parity with basis).  FX is
independent of both rate factors, so no quanto adjustment is needed.  Placeholders: the
projection curve (disc + constant tenor basis), credit spreads (deterministic, flat in
tenor and time), the FX volatility, and every correlation.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .schema import (CurveRole, ScenarioPath, ScenarioSet, COMPOUNDED, CONTINUOUS)

DT = 0.08333333333333333          # the ESG's dt


@dataclass
class G2ppFactors:
    """One currency's G2++ factors on a monthly grid (arrays [n+1, N])."""
    ccy: str
    knots_t: np.ndarray
    knots_lnp: np.ndarray
    a: float
    b: float
    sigma: float
    eta: float
    rho: float
    x: np.ndarray
    y: np.ndarray
    accum: np.ndarray

    @property
    def n_steps(self):
        return self.x.shape[0] - 1

    @property
    def n_scen(self):
        return self.x.shape[1]

    # -- reading lifelib's ESG ------------------------------------------------------------
    @classmethod
    def from_esg(cls, esg, ccy=None):
        n = int(esg.step_size())
        x = np.empty((n + 1, int(esg.scen_size())))
        y = np.empty_like(x)
        acc = np.empty_like(x)
        for i in range(n + 1):           # in order: the Cells recurse on i - 1
            x[i] = esg.x(i)
            y[i] = esg.y(i)
            acc[i] = esg.accum_xy(i)
        kt, kl = esg.curve_knots()
        return cls(ccy or str(esg.curve_id()).split('_')[0], np.asarray(kt), np.asarray(kl),
                   float(esg.a()), float(esg.b()), float(esg.sigma()), float(esg.eta()),
                   float(esg.rho()), x, y, acc)

    # -- the same simulation in NumPy -------------------------------------------------------
    @classmethod
    def simulate(cls, ccy, knots_t, knots_lnp, a, b, sigma, eta, rho, n_steps, n_scen, seed,
                 antithetic=True):
        rng = np.random.default_rng(seed)
        if antithetic:
            half = rng.standard_normal((n_steps, n_scen // 2, 3))
            z = np.concatenate([half, -half], axis=1)
        else:
            z = rng.standard_normal((n_steps, n_scen, 3))
        cov = _cov_step(a, b, sigma, eta, rho)
        try:
            L = np.linalg.cholesky(cov)
        except np.linalg.LinAlgError:
            w, v = np.linalg.eigh(cov)
            L = v @ np.diag(np.sqrt(np.clip(w, 0, None))) @ v.T
        x = np.zeros((n_steps + 1, n_scen))
        y = np.zeros_like(x)
        acc = np.zeros_like(x)
        ea, eb = np.exp(-a * DT), np.exp(-b * DT)
        ba1 = -np.expm1(-a * DT) / a
        bb1 = -np.expm1(-b * DT) / b
        for i in range(n_steps):
            eps = z[i] @ L.T
            x[i + 1] = x[i] * ea + eps[:, 0]
            y[i + 1] = y[i] * eb + eps[:, 1]
            acc[i + 1] = acc[i] + ba1 * x[i] + bb1 * y[i] + eps[:, 2]
        return cls(ccy, np.asarray(knots_t, float), np.asarray(knots_lnp, float), a, b, sigma,
                   eta, rho, x, y, acc)

    # -- closed forms ------------------------------------------------------------------------
    def V(self, tau):
        a_, b_, s, e, r = self.a, self.b, self.sigma, self.eta, self.rho
        tau = np.asarray(tau, dtype=float)
        return (s**2 / a_**2 * (tau + 2 / a_ * np.expm1(-a_ * tau) - np.expm1(-2 * a_ * tau) / (2 * a_))
                + e**2 / b_**2 * (tau + 2 / b_ * np.expm1(-b_ * tau) - np.expm1(-2 * b_ * tau) / (2 * b_))
                + 2 * r * s * e / (a_ * b_) * (tau + np.expm1(-a_ * tau) / a_ + np.expm1(-b_ * tau) / b_
                                               - np.expm1(-(a_ + b_) * tau) / (a_ + b_)))

    def lnpm(self, t):
        t = np.asarray(t, dtype=float)
        if np.any(t > self.knots_t[-1] + 1e-9):
            raise ValueError(f'maturity beyond the initial curve ({self.knots_t[-1]:g}y): the '
                             'ESG does not extrapolate')
        return np.interp(t, self.knots_t, self.knots_lnp)

    def mkt_fwd(self, t):
        kt, kl = self.knots_t, self.knots_lnp
        k = np.minimum(np.searchsorted(kt, np.asarray(t) + 1e-9, side='right') - 1, len(kt) - 2)
        return (kl[k] - kl[k + 1]) / (kt[k + 1] - kt[k])

    def short_rate(self, months, s):
        t = np.asarray(months) * DT
        a_, b_, sg, e, r = self.a, self.b, self.sigma, self.eta, self.rho
        ua, ub = -np.expm1(-a_ * t), -np.expm1(-b_ * t)
        phi = (self.mkt_fwd(t) + sg**2 / (2 * a_**2) * ua**2 + e**2 / (2 * b_**2) * ub**2
               + r * sg * e / (a_ * b_) * ua * ub)
        return self.x[months, s] + self.y[months, s] + phi

    def log_p(self, months, tau, s):
        """ln P(t_i, t_i + tau) for months i [T] and tenors tau [G] on scenario s -> [T, G]."""
        t = (np.asarray(months) * DT)[:, None]
        tau = np.asarray(tau, dtype=float)[None, :]
        Ba = -np.expm1(-self.a * tau) / self.a
        Bb = -np.expm1(-self.b * tau) / self.b
        return (self.lnpm(t + tau) - self.lnpm(t)
                + 0.5 * (self.V(tau) - self.V(t + tau) + self.V(t))
                - Ba * self.x[months, s][:, None] - Bb * self.y[months, s][:, None])

    def zero(self, months, grid, s):
        lp = self.log_p(months, grid, s)
        with np.errstate(divide='ignore', invalid='ignore'):
            z = -lp / np.asarray(grid)[None, :]
        z[:, 0] = self.short_rate(months, s)
        return z

    def log_deflator(self, months, s):
        """ln D(t_i) = ln P^M(0, t_i) - V(t_i)/2 - A(t_i) (the ESG's disc_factor)."""
        t = np.asarray(months) * DT
        return self.lnpm(t) - 0.5 * self.V(t) - self.accum[months, s]


def _cov_step(a_, b_, s, e, r):
    dt = DT
    ua, ub, uab = -np.expm1(-a_ * dt), -np.expm1(-b_ * dt), -np.expm1(-(a_ + b_) * dt)
    c11 = s**2 * -np.expm1(-2 * a_ * dt) / (2 * a_)
    c22 = e**2 * -np.expm1(-2 * b_ * dt) / (2 * b_)
    c12 = r * s * e * uab / (a_ + b_)
    c13 = s**2 * ua**2 / (2 * a_**2) + r * s * e / b_ * (ua / a_ - uab / (a_ + b_))
    c23 = e**2 * ub**2 / (2 * b_**2) + r * s * e / a_ * (ub / b_ - uab / (a_ + b_))
    tau = dt
    c33 = (s**2 / a_**2 * (tau + 2 / a_ * np.expm1(-a_ * tau) - np.expm1(-2 * a_ * tau) / (2 * a_))
           + e**2 / b_**2 * (tau + 2 / b_ * np.expm1(-b_ * tau) - np.expm1(-2 * b_ * tau) / (2 * b_))
           + 2 * r * s * e / (a_ * b_) * (tau + np.expm1(-a_ * tau) / a_ + np.expm1(-b_ * tau) / b_
                                          - np.expm1(-(a_ + b_) * tau) / (a_ + b_)))
    return np.array([[c11, c12, c13], [c12, c22, c23], [c13, c23, c33]])


def read_knots(xlsx, curve_id, compounding='annual'):
    """Knots of a curve of the ESG's input workbook (as ``ESG.curve_knots``)."""
    import pandas as pd
    df = pd.read_excel(xlsx, sheet_name='Curve')
    col = df.set_index('maturity')[curve_id].dropna()
    mats = col.index.to_numpy(dtype=float)
    rates = col.to_numpy(dtype=float)
    lnp = -mats * (np.log1p(rates) if compounding == 'annual' else rates)
    return np.concatenate([[0.0], mats]), np.concatenate([[0.0], lnp])


# ------------------------------------------------------------------------------------------

class _OneCcySource:
    def __init__(self, f, months, grid):
        self.f, self.months, self.grid = f, months, grid

    def __call__(self, s):
        f, m = self.f, self.months
        z = f.zero(m, self.grid, s)[:, None, :]
        lp1 = f.log_p(m, np.array([1.0 / 12.0]), s)[:, 0]
        cash = (-12.0 * lp1)[:, None]
        return ScenarioPath(m, z, np.ones((len(m), 1)), cash)


def one_currency(f: G2ppFactors, grid, months=None, base_date=45657) -> ScenarioSet:
    """One discount curve per path (role ``<CCY>.OIS``) from one G2++ currency."""
    months = np.arange(f.n_steps + 1, dtype=np.int32) if months is None else np.asarray(months, np.int32)
    return ScenarioSet(
        base_date=base_date, months=months, grid=grid,
        roles=(CurveRole(f'{f.ccy}.OIS', 'disc', f.ccy),), currencies=(f.ccy,),
        reporting_ccy=f.ccy, n_scen=f.n_scen, source=_OneCcySource(f, months, np.asarray(grid)),
        meta={'generator': 'G2++ (lifelib CashValue_ME_G2PP)', 'scenario_ids': '1..N = s+1'})


@dataclass
class TwoCcyParams:
    basis: float = -0.0015          # beta: foreign-in-domestic-CSA minus foreign OIS, continuous
    fx0: float = 1.08               # domestic per foreign at month 0
    fx_vol: float = 0.08
    fx_seed: int = 4321
    proj_basis: float = 0.0010      # domestic 3M index over domestic OIS (placeholder)
    for_proj_basis: float = 0.0012  # foreign 3M index over foreign OIS (placeholder, X-INT)
    spreads: tuple = (('A.CORP', 0.0100), ('BBB.CORP', 0.0180))   # flat in tenor (placeholder)
    spread_comp: int = CONTINUOUS   # X-INT: continuous, so rate shocks pass through exactly
    spread_freq: int = -1
    spread_vol: float = 0.0         # > 0: spreads follow a path (scenario-supplied spreads)
    spread_kappa: float = 0.15      # mean reversion per year of ln(spread) to its start level
    spread_seed: int = 777


class _TwoCcySource:
    def __init__(self, dom, fo, months, grid, p, fx_z):
        self.dom, self.fo, self.months, self.grid, self.p, self.fx_z = dom, fo, months, grid, p, fx_z

    def __call__(self, s):
        dom, fo, m, g, p = self.dom, self.fo, self.months, self.grid, self.p
        T, G = len(m), len(g)
        nsp = len(p.spreads)
        zero = np.empty((T, 5 + nsp, G))
        zd = dom.zero(m, g, s)
        zf = fo.zero(m, g, s)
        zero[:, 0] = zd                       # DOM.OIS
        zero[:, 1] = zd + p.proj_basis        # DOM.IDX3M
        zero[:, 2] = zf                       # FOR.OIS
        zero[:, 3] = zf + p.basis             # FOR.DOMcsa
        zero[:, 4] = zf + p.for_proj_basis    # FOR.IDX3M (X-INT: foreign floating legs)
        for j, (_, spr) in enumerate(p.spreads):
            if p.spread_vol > 0.0:
                zero[:, 5 + j] = spr * np.exp(self.spread_x[j, m, s])[:, None]
            else:
                zero[:, 5 + j] = spr
        # FX: ln S_{i+1} = ln S_i + int r_dom - int r_for - beta dt - vol^2 dt / 2 + vol sqrt(dt) Z
        ld = dom.log_deflator(np.arange(m[-1] + 1), s)
        lf = fo.log_deflator(np.arange(m[-1] + 1), s)
        steps = (-(np.diff(ld)) + np.diff(lf) - p.basis * DT - 0.5 * p.fx_vol**2 * DT
                 + p.fx_vol * np.sqrt(DT) * self.fx_z[:m[-1], s])
        lns = np.concatenate([[np.log(p.fx0)], np.log(p.fx0) + np.cumsum(steps)])
        fx = np.empty((T, 2))
        fx[:, 0] = 1.0
        fx[:, 1] = np.exp(lns[m])
        cash = np.empty((T, 2))
        cash[:, 0] = -12.0 * dom.log_p(m, np.array([DT]), s)[:, 0]
        cash[:, 1] = -12.0 * fo.log_p(m, np.array([DT]), s)[:, 0]
        return ScenarioPath(m, zero, fx, cash)


def two_currency(dom: G2ppFactors, fo: G2ppFactors, grid, p: TwoCcyParams = TwoCcyParams(),
                 months=None, base_date=45657) -> ScenarioSet:
    """Seven curves (with the default two spread buckets): DOM.OIS, DOM.IDX3M, FOR.OIS,
    FOR.DOMcsa, FOR.IDX3M, A.CORP.DOM, BBB.CORP.DOM; FX of FOR in DOM (value today); cash in
    both."""
    if dom.n_scen != fo.n_scen or dom.n_steps != fo.n_steps:
        raise ValueError('the two currencies need the same scenarios and steps')
    months = np.arange(dom.n_steps + 1, dtype=np.int32) if months is None else np.asarray(months, np.int32)
    D, F = dom.ccy, fo.ccy
    roles = [CurveRole(f'{D}.OIS', 'disc', D), CurveRole(f'{D}.IDX3M', 'proj', D,
                                                         index=f'{D}3M', index_tenor_months=3),
             CurveRole(f'{F}.OIS', 'disc', F), CurveRole(f'{F}.{D}csa', 'disc', F, csa=D),
             CurveRole(f'{F}.IDX3M', 'proj', F, index=f'{F}3M', index_tenor_months=3)]
    roles += [CurveRole(f'{b}.{D}', 'spread', D, bucket=b, base=f'{D}.OIS',
                        spread_comp=p.spread_comp, spread_freq=p.spread_freq) for b, _ in p.spreads]
    rng = np.random.default_rng(p.fx_seed)
    half = rng.standard_normal((dom.n_steps, dom.n_scen // 2))
    fx_z = np.concatenate([half, -half], axis=1)
    src = _TwoCcySource(dom, fo, months, np.asarray(grid), p, fx_z)
    if p.spread_vol > 0.0:      # OU on ln(spread / start), monthly, one factor per bucket
        rs = np.random.default_rng(p.spread_seed)
        nb = len(p.spreads)
        x = np.zeros((nb, dom.n_steps + 1, dom.n_scen))
        e = np.exp(-p.spread_kappa * DT)
        sd = p.spread_vol * np.sqrt(-np.expm1(-2 * p.spread_kappa * DT) / (2 * p.spread_kappa))
        for i in range(dom.n_steps):
            x[:, i + 1] = x[:, i] * e + sd * rs.standard_normal((nb, dom.n_scen))
        x[:, :, 0] = 0.0          # scenario 0 of a generated set keeps the starting spreads
        src.spread_x = x
    return ScenarioSet(
        base_date=base_date, months=months, grid=grid, roles=tuple(roles), currencies=(D, F),
        reporting_ccy=D, n_scen=dom.n_scen,
        source=src,
        meta={'generator': 'two G2++ + lognormal FX with constant basis', 'params': repr(p),
              'spread_paths': p.spread_vol > 0.0, 'fx': 'today'})
