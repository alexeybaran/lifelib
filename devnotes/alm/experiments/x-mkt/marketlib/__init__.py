"""marketlib: one node of a ScenarioSet plus a shock -> a MarketContext kernels price on.

``make_context(info, path, as_of, shock)`` is the only constructor.  ``info`` (``SetInfo``)
holds the label-derived integer arrays of a set, computed once per set.
"""
from __future__ import annotations

import numpy as np

from .context import MarketContext

SIMPLE, COMPOUNDED, CONTINUOUS = 0, 1, 2         # QuantLib / pureql Compounding codes
NO_FREQUENCY, ANNUAL = -1, 1                     # Frequency codes
DISC, PROJ, SPREAD = 0, 1, 2
from . import shocks
from .shocks import Shock, KEY_TENORS, keyrate_weight, standard_set

__all__ = ['MarketContext', 'SetInfo', 'make_context', 'Shock', 'KEY_TENORS', 'shocks',
           'standard_set', 'keyrate_weight', 'SIMPLE', 'COMPOUNDED', 'CONTINUOUS',
           'NO_FREQUENCY', 'ANNUAL']

_KIND = {'disc': DISC, 'proj': PROJ, 'spread': SPREAD}


class SetInfo:
    """Label-derived arrays of one ScenarioSet (immutable, shared by all its contexts)."""

    def __init__(self, sset):
        self.grid = np.ascontiguousarray(sset.grid, dtype=np.float64)
        self.roles = sset.roles
        self.role_index = {r.name: i for i, r in enumerate(sset.roles)}
        self.currencies = sset.currencies
        self.reporting_ccy = sset.reporting_ccy
        self.interp = 0 if sset.interp == 'linear_zero' else 1
        C, K = len(sset.roles), len(sset.currencies)
        self.kind = np.array([_KIND[r.kind] for r in sset.roles], dtype=np.int32)
        self.base = np.array([self.role_index[r.base] if r.kind == 'spread' else -1
                              for r in sset.roles], dtype=np.int32)
        self.scomp = np.array([r.spread_comp for r in sset.roles], dtype=np.int32)
        self.sfreq = np.array([r.spread_freq for r in sset.roles], dtype=np.int32)
        disc_of = -np.ones((K, K), dtype=np.int32)
        for c, r in enumerate(sset.roles):
            if r.kind == 'disc':
                disc_of[sset.currencies.index(r.ccy), sset.currencies.index(r.csa or r.ccy)] = c
        self.disc_of = disc_of
        self.fixings = {f.index: f for f in sset.fixings}
        self.n_curves = C


def make_context(info: SetInfo, path, as_of: int, shock: Shock | None = None,
                 n_table: int = 0) -> MarketContext:
    """The market observed after month ``as_of`` on ``path``, with ``shock`` applied.

    ``as_of`` must be a time node of the path.  The context copies only the node it needs
    (C x G doubles) and keeps a read-only view of the observed history up to ``as_of``.
    ``n_table`` > 0 enables per-month discount tables for months 0..n_table-1 after as_of.
    """
    months = path.months
    i = int(np.searchsorted(months, as_of))
    if i >= len(months) or months[i] != as_of:
        raise KeyError(f'month {as_of} is not a time node of the path')
    if shock is None or shock.kind == 'none':
        z = np.array(path.zero[i], dtype=np.float64)          # always a private copy
        fx = np.array(path.fx[i], dtype=np.float64)
    else:
        z, fx = shocks.apply(shock, info, path.zero[i], path.fx[i])
    hist = path.zero[:i + 1]
    if not hist.flags.c_contiguous:
        hist = np.ascontiguousarray(hist)
    hm = months[:i + 1]
    if hm.dtype != np.int32 or not hm.flags.c_contiguous:
        hm = np.ascontiguousarray(hm, dtype=np.int32)
    return MarketContext(int(as_of), info.grid, z, info.interp, info.kind, info.base,
                         info.scomp, info.sfreq, fx, np.array(path.cash[i], dtype=np.float64),
                         info.disc_of, hist, hm, int(n_table), info.fixings, info, shock)
