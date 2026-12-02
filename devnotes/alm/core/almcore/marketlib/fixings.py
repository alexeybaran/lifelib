"""The observed fixing history of one path (path-determined; facts, never shocked).

An index (``IndexDef``) fixes every calendar day d: its value is the simple forward, in the
index's Act/360 convention, for the period [d + lag, d + lag + tenor_days] on the projection
curve observed at the last time node on or before d (no look-ahead).  Fixings before the
first node come from node 0 (the set's published ``FixingHistory`` is not read here yet:
an open item).  The table is dense ``[index, serial - base]``; a context sees it only up to its own
date (a view), so a valuation cannot read a later fixing.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from ..scenariolib import curves


@dataclass(frozen=True)
class IndexDef:
    """One floating-rate index: its projection curve and fixing model (market layer) and its
    coupon conventions (asset layer, QuantLib IborIndex terms).  One definition serves both."""
    name: str            # e.g. 'USD3M'
    role: str            # projection curve role, e.g. 'USD.IDX3M'
    ccy: str = 'USD'
    cal: str = 'UnitedStates.Settlement'   # fixing / index calendar (BondPortfolio names)
    fixing_days: int = 2                   # business days, fixing -> value date
    months: int = 3                        # index tenor
    dc: str = 'Actual360'
    bdc: str = 'ModifiedFollowing'
    eom: bool = False
    lag_days: int = 2    # fixing model: value date = fixing date + lag (calendar days)
    tenor_days: int = 91
    basis: float = 360.0


@dataclass
class FixingTable:
    base: int            # serial of column 0
    table: np.ndarray    # [index, day] float64, NaN where unknown
    names: tuple

    def index(self, name):
        return self.names.index(name)

    def get(self, ix, serial):
        return float(self.table[ix, int(serial) - self.base])


def build(info, path, indices=None, start=None, end=None):
    """Fixings of every index for every day start..end (serials) on ``path``; ``indices``
    defaults to the set's (``info.indices``: the row order books are attached to)."""
    if indices is None:
        indices = info.indices
    nd = info.node_dates_of(path.months)
    out = np.full((len(indices), int(end) - int(start) + 1), np.nan)
    days = np.arange(int(start), int(end) + 1)
    node = np.clip(np.searchsorted(nd, days, side='right') - 1, 0, len(nd) - 1)
    for ix, d in enumerate(indices):
        c = info.role_index[d.role]
        for i in np.unique(node):
            sel = node == i
            t1 = (days[sel] + d.lag_days - nd[i]) / 365.0
            t2 = t1 + d.tenor_days / 365.0
            z = path.zero[i, c]
            l1 = curves.lnp(info.grid, z, t1, info.interp_name)
            l2 = curves.lnp(info.grid, z, t2, info.interp_name)
            out[ix, sel] = np.expm1(l1 - l2) / (d.tenor_days / d.basis)
    return FixingTable(int(start), out, tuple(d.name for d in indices))
