"""Independent numpy oracle for xc_bond: values and 14-shock risk by np.interp on -ln P."""
import numpy as np


def ld_at(grid, ld, tau):
    """-ln P at tau: linear in tau through (0, 0) below grid[0], linear between nodes, the last
    interval's line beyond the last node."""
    out = np.interp(tau, grid, ld)
    lo = tau < grid[0]
    out[lo] = ld[0] * tau[lo] / grid[0]
    hi = tau >= grid[-1]
    slope = (ld[-1] - ld[-2]) / (grid[-1] - grid[-2])
    out[hi] = ld[-2] + slope * (tau[hi] - grid[-2])
    return out


def values(row_ptr, month, amt, grid, ld, as_of=0):
    tau = (month - as_of) / 12.0
    pv = np.where(month > as_of, amt * np.exp(-ld_at(grid, ld, tau)), 0.0)
    return np.add.reduceat(pv, row_ptr[:-1])


def risk(row_ptr, month, amt, grid, ld, dld, as_of=0):
    base = values(row_ptr, month, amt, grid, ld, as_of)
    return np.stack([values(row_ptr, month, amt, grid, ld + dld[j], as_of) - base
                     for j in range(dld.shape[0])], axis=1)
