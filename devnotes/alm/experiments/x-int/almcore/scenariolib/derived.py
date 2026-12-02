"""Derived scenario sets, expressed as lazy sources over a base set (no copy of the base).

* ``conditional(base, s, v, horizon)``: the market seen from month ``v`` of path ``s``:
  history = path s up to v; future nodes v+1..v+horizon carry the curves implied by the
  curve observed at v (forward-implied), FX forwards and forward cash rates.  One path.
* ``shocked(base, shock)``: every node of every path with ``shock`` applied.
* ``prescribed(base, s, v, horizon)``: the nine Bermuda SBA interest-rate paths built from
  the curve observed at (s, v) (R1 section 2; BMA rules para 28(7)-(8); BMA template S5).

A derived path is computed when it is read (``ScenarioSet.path``); the only data copied is
the observed history before ``v`` (C x G doubles per month, once per derived path), which a
context needs for fixings.
"""
from __future__ import annotations

import dataclasses

import numpy as np

from . import curves
from .schema import ScenarioPath, ScenarioSet

# --- The nine SBA scenarios ---------------------------------------------------------------
# BMA rules para 28(7)(a)-(i), checked against the BMA template (S5, 6 May 2026) ReadMe and
# sheets Scen_1..Scen_8: (name, time profile, shifts at anchor tenors 1y / 10y / 30y).
# 'ramp': linear from 0 at year 0 to full at year 10, constant after.
# 'hump': linear to full at year 5, back to 0 at year 10, 0 after.
SBA_ANCHORS = (1.0, 10.0, 30.0)
SBA_SCENARIOS = (
    ('a_base', 'ramp', (0.0, 0.0, 0.0)),
    ('b_down', 'ramp', (-0.015, -0.015, -0.015)),
    ('c_up', 'ramp', (0.015, 0.015, 0.015)),
    ('d_down_up', 'hump', (-0.015, -0.015, -0.015)),
    ('e_up_down', 'hump', (0.015, 0.015, 0.015)),
    ('f_down_pos_twist', 'ramp', (-0.015, -0.010, -0.005)),
    ('g_down_neg_twist', 'ramp', (-0.005, -0.010, -0.015)),
    ('h_up_pos_twist', 'ramp', (0.005, 0.010, 0.015)),
    ('i_up_neg_twist', 'ramp', (0.015, 0.010, 0.005)),
)
SBA_GRADE_YEARS = 10.0


def sba_time_profile(kind, years, grade=SBA_GRADE_YEARS):
    x = np.minimum(np.asarray(years, dtype=float) / grade, 1.0)
    if kind == 'ramp':
        return x
    if kind == 'hump':
        return np.where(x <= 0.5, 2.0 * x, 2.0 * (1.0 - x))
    raise ValueError(kind)


def sba_tenor_shift(anchors, tau_years):
    """Linear between anchors; the 30y shift beyond 30y [V: template note 3]; the 1y shift
    below 1y [U: the template has no tenor below 1y]."""
    return np.interp(tau_years, SBA_ANCHORS, anchors)


def sba_shift(k, years, tau_years):
    """Additive shift to the annually compounded spot rate, path k, [years, tau]."""
    _, kind, anchors = SBA_SCENARIOS[k]
    return (sba_time_profile(kind, years)[:, None]
            * sba_tenor_shift(anchors, tau_years)[None, :])


# --- helpers ------------------------------------------------------------------------------

@dataclasses.dataclass(frozen=True)
class SpreadView:
    """How credit spreads evolve in a forward view (owner's decision, 2026-12-02).

    ``mode``: 'auto' (default) = the scenario's own spread path where the set supplies one
    (``meta['spread_paths']``), otherwise 'graded'; 'graded' = linear in calendar time from
    the observed spread curve to ``long_term[bucket]`` over ``grade_months`` (then constant);
    'flat' = held at the observed curve; 'forward' = forward-implied from the spreaded curve
    (continuous-compounding spread roles only).  ``long_term``: bucket -> level (a number:
    flat in tenor), missing buckets are held flat; ``grade_months``: grading period."""
    mode: str = 'auto'
    long_term: tuple = ()          # ((bucket, level), ...)
    grade_months: int = 120


def _spread_rows(base, path, i, horizon, c, r, starts, interp, view, z0):
    grid = base.grid
    mode = view.mode
    if mode == 'auto':
        mode = 'scenario' if base.meta.get('spread_paths') else 'graded'
    if mode == 'scenario':
        return path.zero[i + 1:i + 1 + horizon, c, :] if path.zero.shape[0] >= i + 1 + horizon \
            else np.vstack([path.zero[i + 1:, c, :],
                            np.repeat(path.zero[-1:, c, :], i + 1 + horizon - path.zero.shape[0], 0)])
    if mode == 'flat':
        return np.repeat(z0[c][None, :], horizon, 0)
    if mode == 'graded':
        lt = dict(view.long_term).get(r.bucket)
        if lt is None:
            return np.repeat(z0[c][None, :], horizon, 0)
        w = np.minimum(np.arange(1, horizon + 1) / float(view.grade_months), 1.0)[:, None]
        return z0[c][None, :] * (1.0 - w) + float(lt) * w
    if mode == 'forward':
        from .schema import CONTINUOUS
        if r.spread_comp != CONTINUOUS:
            raise ValueError('forward-implied spreads need a continuous spread role')
        b = base.role_index(r.base)
        f_all = curves.forward_curves(grid, z0[b] + z0[c], starts, interp)
        f_base = curves.forward_curves(grid, z0[b], starts, interp)
        return f_all - f_base
    raise ValueError(f'unknown spread view {view.mode!r}')


def _forward_node_arrays(base, path, i, horizon, interp, view=None):
    """Forward-implied zero[u, C, G], fx[u, K], cash[u, K] for u = 1..horizon months after
    node i of ``path``; spread roles follow ``view`` (SpreadView; default: graded / scenario).
    FX: the stored FX is the value today of one unit (the quote converted to today by the
    market layer when a spot lag is set); its forwards follow covered parity with basis."""
    view = view or SpreadView()
    grid = base.grid
    starts = np.arange(1, horizon + 1) / 12.0
    z0 = path.zero[i]
    C, G = z0.shape
    out = np.empty((horizon, C, G))
    for c, r in enumerate(base.roles):
        if r.kind == 'spread':
            out[:, c, :] = _spread_rows(base, path, i, horizon, c, r, starts, interp, view, z0)
        else:
            out[:, c, :] = curves.forward_curves(grid, z0[c], starts, interp)
    K = len(base.currencies)
    fx = np.empty((horizon, K))
    cash = np.empty((horizon, K))
    rep = base.ccy_index(base.reporting_ccy)
    c_rep = base.disc_index(base.reporting_ccy)
    l_rep = curves.lnp(grid, z0[c_rep], starts, interp)
    for k, ccy in enumerate(base.currencies):
        c_own = base.disc_index(ccy)
        if k == rep:
            fx[:, k] = path.fx[i, k]
        else:
            c_csa = base.disc_index(ccy, base.reporting_ccy)
            fx[:, k] = path.fx[i, k] * np.exp(curves.lnp(grid, z0[c_csa], starts, interp) - l_rep)
        # one-month forward rate, continuous, from the currency's own curve
        l_a = curves.lnp(grid, z0[c_own], starts, interp)
        l_b = curves.lnp(grid, z0[c_own], starts + 1.0 / 12.0, interp)
        cash[:, k] = -(l_b - l_a) * 12.0                      # rate from month u to u+1
    return out, fx, cash


class _ConditionalSource:
    def __init__(self, base, s, v, horizon, shift=None, view=None):
        self.base, self.s, self.v, self.horizon, self.shift = base, s, v, horizon, shift
        self.view = view

    def __call__(self, k):
        base, v, H = self.base, self.v, self.horizon
        p = base.path(self.s)
        i = int(np.searchsorted(p.months, v))
        if i >= len(p.months) or p.months[i] != v:
            raise KeyError(f'month {v} is not a time node of path {self.s}')
        fz, ffx, fcash = _forward_node_arrays(base, p, i, H, base.interp, self.view)
        if self.shift is not None:
            fz = self.shift(k, fz)
        T = i + 1 + H
        C, G = p.zero.shape[1:]
        zero = np.empty((T, C, G))
        zero[:i + 1] = p.zero[:i + 1]          # observed history, incl. the node at v
        zero[i + 1:] = fz
        months = np.concatenate([p.months[:i + 1], v + np.arange(1, H + 1)]).astype(np.int32)
        fx = np.concatenate([p.fx[:i + 1], ffx])
        cash = np.concatenate([p.cash[:i + 1], fcash])
        return ScenarioPath(months, zero, fx, cash)


def conditional(base: ScenarioSet, s: int, v: int, horizon: int,
                spread_view=None) -> ScenarioSet:
    """One path: observed history of (s, <= v), then forward-implied nodes v+1..v+horizon;
    spreads per ``spread_view`` (SpreadView)."""
    src = _ConditionalSource(base, s, v, horizon, view=spread_view)
    p = base.path(s)
    i = int(np.searchsorted(p.months, v))
    months = np.concatenate([p.months[:i + 1], v + np.arange(1, horizon + 1)])
    return dataclasses.replace(base, months=months, n_scen=1, source=src,
                               meta={**base.meta, 'derived': 'conditional', 's': s, 'v': v})


def prescribed(base: ScenarioSet, s: int, v: int, horizon: int, *, roles=None,
               fx='forward', spread_view=None) -> ScenarioSet:
    """The nine SBA paths from the curve observed at (s, v), k = 0..8 (a..i).

    Future spot curves are forward-implied from the curve at v (para 28(8)(a)-(b)); the
    shift of path k is added to the **annually compounded** spot rate (the template's
    convention), linear in calendar time (monthly here: template note 5) and in tenor between
    the 1/10/30y anchors.  ``roles``: names of the curves shifted (default: every disc and proj
    curve: the shifts apply to every currency at once [U: R1 open question 3]).  Spread roles
    are not shifted.  ``fx``: 'forward' (FX forwards implied by the unshifted curves) or
    'flat' (held at the observed spot) [U: R1 open question 3]."""
    shifted = [c for c, r in enumerate(base.roles)
               if (r.name in roles if roles is not None else r.kind in ('disc', 'proj'))]
    grid = base.grid
    years = np.arange(1, horizon + 1) / 12.0

    def shift(k, fz):
        d = sba_shift(k, years, grid)             # [u, G]
        out = fz.copy()
        for c in shifted:
            out[:, c, :] = np.log1p(np.expm1(fz[:, c, :]) + d)
        return out

    src = _ConditionalSource(base, s, v, horizon, shift, view=spread_view)
    if fx == 'flat':
        inner = src

        def src(k):
            p = inner(k)
            i = int(np.searchsorted(p.months, v))
            p.fx[i + 1:] = p.fx[i]
            return p
    p = base.path(s)
    i = int(np.searchsorted(p.months, v))
    months = np.concatenate([p.months[:i + 1], v + np.arange(1, horizon + 1)])
    return dataclasses.replace(
        base, months=months, n_scen=len(SBA_SCENARIOS), source=src,
        meta={**base.meta, 'derived': 'prescribed', 's': s, 'v': v,
              'paths': [n for n, _, _ in SBA_SCENARIOS]})


def shocked(base: ScenarioSet, shock) -> ScenarioSet:
    """Every node of every path shocked (e.g. an instantaneous-and-persistent stress)."""
    from ..marketlib import SetInfo, shocks as _sh
    info = SetInfo(base)

    def src(s):
        p = base.path(s)
        zero = np.empty(p.zero.shape)
        fx = np.empty(p.fx.shape)
        for i in range(len(p.months)):
            zero[i], fx[i] = _sh.apply(shock, info, p.zero[i], p.fx[i])
        return ScenarioPath(p.months, zero, fx, p.cash, p.credit)

    return dataclasses.replace(base, source=src,
                               meta={**base.meta, 'derived': 'shocked', 'shock': repr(shock)})


def stressed(base: ScenarioSet, shock, from_month: int, scenarios=None) -> ScenarioSet:
    """Paths of ``base`` with ``shock`` applied to every node at or after ``from_month``
    (an instantaneous and persistent stress: the jump happens between node from_month - 1
    and node from_month).  Fixings observed before the jump are unchanged by construction."""
    from ..marketlib import SetInfo, shocks as _sh
    info = SetInfo(base)

    def src(s):
        p = base.path(s)
        zero = np.array(p.zero, copy=True)
        fx = np.array(p.fx, copy=True)
        for i in range(len(p.months)):
            if p.months[i] >= from_month:
                zero[i], fx[i] = _sh.apply(shock, info, p.zero[i], p.fx[i])
        return ScenarioPath(p.months, zero, fx, p.cash, p.credit)

    return dataclasses.replace(base, source=src, meta={**base.meta, 'derived': 'stressed',
                                                       'shock': repr(shock), 'from': from_month})


def forward_path(base: ScenarioSet, horizon: int, spread_view=None) -> ScenarioSet:
    """The deterministic path: every node forward-implied from the curve observed at node 0
    (identical in every scenario of a set generated from one initial curve)."""
    return conditional(base, 0, int(base.months[0]), horizon, spread_view)
