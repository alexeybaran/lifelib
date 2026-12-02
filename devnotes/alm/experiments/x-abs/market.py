"""Market paths and views for X-ABS (NumPy; the conventions of X-MKT's monthly grid).

A path s is a one-factor Hull-White short rate fitted to an initial curve; ``curves(s)`` gives
ln P(t, t + tau) for t = 0..360 and tau = 0..480 months. A **view** is what the loan and
waterfall formulas read: three month rows over absolute months w = 0..360,

* ``mr[w]``   mortgage market rate observed at w (10-year zero rate + spread),
* ``idx[w]``  one-month index observed at w (continuous one-month zero rate),
* ``ldf[w]``  ln P(v, w) for w >= v (discounting from the valuation date; 0 before).

The path itself (local view 0) has observed ``mr`` and ``idx`` in every month and no ``ldf``.
A conditional view from (v, shock) has the observed values for w <= v and the values implied by
the curve observed at v (shocked) for w > v: nothing after v on the path is read (no look-ahead).
Shocks: -1 none; 0..4 a 1bp continuous key-rate bump (triangles on 2/5/10/20/30 years, flat
outside).
"""
import math

import numpy as np

import absparams as P


def initial_zero(tau_years):
    return 0.030 + 0.012 * (1.0 - np.exp(-np.asarray(tau_years) / 6.0))


def _lnp0(months):
    tau = np.asarray(months, dtype=float) / 12.0
    return -initial_zero(tau) * tau


def curves(s, n_t=P.NW, n_tau=P.TENORS + 1):
    """ln P(t, t+tau) [t, tau] on path s (s = 0: the short-rate factor stays at 0)."""
    a, sig = P.HW_A, P.HW_SIGMA
    dt = 1.0 / 12.0
    x = np.zeros(n_t)
    if s > 0:
        rng = np.random.default_rng(1000 + s)
        e = math.exp(-a * dt)
        sd = sig * math.sqrt((1.0 - e * e) / (2.0 * a))
        z = rng.standard_normal(n_t - 1)
        for t in range(1, n_t):
            x[t] = x[t - 1] * e + sd * z[t - 1]
    t = np.arange(n_t)[:, None] / 12.0
    tau = np.arange(n_tau)[None, :] / 12.0
    T = t + tau
    lnp0_T = _lnp0(T * 12.0)
    lnp0_t = _lnp0(t * 12.0)
    h = 1.0e-4
    f0 = -(_lnp0((t + h) * 12.0) - _lnp0((t - h) * 12.0)) / (2.0 * h)   # instantaneous forward
    B = (1.0 - np.exp(-a * tau)) / a
    lnA = lnp0_T - lnp0_t + B * f0 - sig * sig / (4.0 * a) * (1.0 - np.exp(-2.0 * a * t)) * B * B
    # r(t) = x(t) + alpha(t), alpha = f0 + sig^2/(2a^2)(1-e^{-at})^2
    alpha = f0 + sig * sig / (2.0 * a * a) * (1.0 - np.exp(-a * t)) ** 2
    r = x[:, None] + alpha
    return lnA - B * r


def kr_weight(j, tau_years):
    """Triangular key-rate weight of key j at tenor tau (years); flat beyond the end keys."""
    k = P.KR_YEARS
    x = np.asarray(tau_years, dtype=float)
    w = np.zeros_like(x)
    kj = k[j]
    if j == 0:
        w = np.where(x <= kj, 1.0, w)
    else:
        lo = k[j - 1]
        w = np.where((x > lo) & (x <= kj), (x - lo) / (kj - lo), w)
    if j == len(k) - 1:
        w = np.where(x > kj, 1.0, w)
    else:
        hi = k[j + 1]
        w = np.where((x > kj) & (x < hi), (hi - x) / (hi - kj), w)
    return w


def observed(lnp):
    """(mr, idx) observed on the path, months 0..360."""
    mr = -lnp[:P.NW, P.MR_TENOR] / (P.MR_TENOR / 12.0) + P.MR_SPREAD
    idx = -lnp[:P.NW, 1] * 12.0
    return mr, idx


def view(lnp, v, shock=-1):
    """(mr, idx, ldf), each [361], of the view from close v with key-rate shock (v = -1: the path)."""
    mr_o, idx_o = observed(lnp)
    if v < 0:
        return mr_o.copy(), idx_o.copy(), np.zeros(P.NW)
    c = lnp[v].copy()                                   # ln P(v, v + tau), tau = 0..480
    if shock >= 0:
        tau = np.arange(c.size) / 12.0
        c = c - P.BP * kr_weight(shock, tau) * tau
    mr, idx, ldf = mr_o.copy(), idx_o.copy(), np.zeros(P.NW)
    w = np.arange(v, P.NW)
    h = w - v
    ldf[v:] = c[h]
    fw = w > v
    hh = h[fw]
    mr[v + 1:] = -(c[hh + P.MR_TENOR] - c[hh]) / (P.MR_TENOR / 12.0) + P.MR_SPREAD
    idx[v + 1:] = -(c[hh + 1] - c[hh]) * 12.0
    return mr, idx, ldf


def view_table(s):
    """[VIEWS_PER_PATH, 3, 361]: local view 0 = path; 1 + d*6 + (shock+1) = date d, shock."""
    lnp = curves(s)
    out = np.zeros((P.VIEWS_PER_PATH, 3, P.NW))
    out[0] = view(lnp, -1)
    for d, v in enumerate(P.VDATES):
        for sh in range(-1, P.N_KR):
            out[1 + d * P.VIEWS_PER_DATE + sh + 1] = view(lnp, v, sh)
    return out


def local_view(d, shock):
    return 1 + d * P.VIEWS_PER_DATE + shock + 1
