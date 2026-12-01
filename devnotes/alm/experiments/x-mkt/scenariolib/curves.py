"""Vectorised curve arithmetic on one zero-rate row (same formulas and operation order as
``marketlib.context``, so derived sets and contexts agree to rounding)."""
import numpy as np


def _seg(grid, tau):
    n = len(grid)
    return np.clip(np.searchsorted(grid, tau, side='right') - 1, 0, n - 2)


def lnp(grid, z, tau, interp='linear_zero'):
    """ln P(tau) for an array of tau >= 0 on the curve with zero rates z at grid."""
    grid = np.asarray(grid, dtype=float)
    z = np.asarray(z, dtype=float)
    tau = np.asarray(tau, dtype=float)
    n = len(grid)
    tl = grid[-1]
    i = _seg(grid, tau)
    out = np.empty_like(tau)
    inside = tau <= tl
    if interp == 'linear_zero':
        slope = (z[1:] - z[:-1]) / (grid[1:] - grid[:-1])
        r = z[i] + (tau - grid[i]) * slope[i]
        inst = z[n - 1] + tl * slope[n - 2]
        with np.errstate(divide='ignore', invalid='ignore'):
            r_out = (z[n - 1] * tl + inst * (tau - tl)) / tau
        r = np.where(inside, r, r_out)
        out = -r * tau
    else:
        lp = -z * grid
        slope = (lp[1:] - lp[:-1]) / (grid[1:] - grid[:-1])
        out = np.where(inside, lp[i] + (tau - grid[i]) * slope[i],
                       lp[n - 1] + (tau - tl) * slope[n - 2])
    return np.where(tau == 0.0, 0.0, out)


def inst_forward(grid, z, t, interp='linear_zero'):
    """Instantaneous forward f(t) of the interpolated curve (right derivative)."""
    grid = np.asarray(grid, dtype=float)
    z = np.asarray(z, dtype=float)
    t = np.asarray(t, dtype=float)
    n = len(grid)
    tl = grid[-1]
    i = _seg(grid, t)
    if interp == 'linear_zero':
        slope = (z[1:] - z[:-1]) / (grid[1:] - grid[:-1])
        f_in = z[i] + slope[i] * (2.0 * t - grid[i])
        f_out = z[n - 1] + tl * slope[n - 2]
    else:
        lp = -z * grid
        slope = (lp[1:] - lp[:-1]) / (grid[1:] - grid[:-1])
        f_in = -slope[i]
        f_out = -slope[n - 2]
    return np.where(t <= tl, f_in, f_out)


def forward_curves(grid, z, starts, interp='linear_zero'):
    """Forward-implied zero curves on ``grid`` starting at each time in ``starts`` (years):
    z_fwd[u, g] = -(lnP(starts[u] + grid[g]) - lnP(starts[u])) / grid[g]; at grid[0] = 0 the
    instantaneous forward at starts[u]."""
    starts = np.asarray(starts, dtype=float)[:, None]
    tau = np.asarray(grid, dtype=float)[None, :]
    l1 = lnp(grid, z, starts + tau, interp)
    l0 = lnp(grid, z, starts, interp)
    with np.errstate(divide='ignore', invalid='ignore'):
        out = -(l1 - l0) / tau
    out[:, 0] = inst_forward(grid, z, starts[:, 0], interp)
    return out
