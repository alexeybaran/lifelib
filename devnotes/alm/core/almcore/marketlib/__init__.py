"""marketlib: one node of a ScenarioSet plus a shock -> a MarketContext kernels price on.

``make_context(info, path, as_of, shock)`` is the only constructor.  ``info`` (``SetInfo``)
holds the label-derived integer arrays of a set, computed once per set.
"""
from __future__ import annotations

import numpy as np

from .context import MarketContext
from . import fixings
from .fixings import IndexDef, FixingTable

SIMPLE, COMPOUNDED, CONTINUOUS = 0, 1, 2         # QuantLib / pureql Compounding codes
NO_FREQUENCY, ANNUAL = -1, 1                     # Frequency codes
DISC, PROJ, SPREAD = 0, 1, 2
from . import shocks
from .shocks import Shock, KEY_TENORS, keyrate_weight, standard_set

__all__ = ['MarketContext', 'SetInfo', 'make_context', 'Shock', 'KEY_TENORS', 'shocks',
           'standard_set', 'keyrate_weight', 'SIMPLE', 'COMPOUNDED', 'CONTINUOUS',
           'NO_FREQUENCY', 'ANNUAL', 'IndexDef', 'FixingTable', 'fixings']

_KIND = {'disc': DISC, 'proj': PROJ, 'spread': SPREAD}


class SetInfo:
    """Label-derived arrays of one ScenarioSet (immutable, shared by all its contexts).

    X-INT additions: node dates (``node_date``), the FX spot lag in days per node
    (``spot_days``: an int or a callable serial -> spot serial, e.g. two business days on the
    joint calendar), the FX convention of the stored arrays (``fx``: 'today' = value today of
    one unit, the generators' convention; 'quote' = the quote for the spot date), curve
    attributes for the leg kernel, the per-day memo horizon."""

    def __init__(self, sset, spot_days=0, memo_days=11700, fx=None, indices=()):
        self.indices = tuple(indices)
        self.index_names = tuple(ix.name for ix in self.indices)
        for ix in self.indices:
            if ix.role not in [r.name for r in sset.roles]:
                raise KeyError(f'index {ix.name!r} projects on {ix.role!r}, not a role of the set')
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
        self.interp_name = sset.interp
        self.base_date = int(sset.base_date)
        self.rep = sset.currencies.index(sset.reporting_ccy)
        self.crv_ccy = np.array([sset.currencies.index(r.ccy) for r in sset.roles], dtype=np.int32)
        self.crv_basis = np.array([1 if (r.kind == 'disc' and (r.csa or r.ccy) != r.ccy) else 0
                                   for r in sset.roles], dtype=np.int32)
        self.buckets = tuple(sorted({r.bucket for r in sset.roles if r.kind == 'spread'}))
        self.crv_bucket = np.array([self.buckets.index(r.bucket) if r.kind == 'spread' else -1
                                    for r in sset.roles], dtype=np.int32)
        self.spot_days = spot_days
        self.memo_days = int(memo_days)
        self.fx_convention = fx or sset.meta.get('fx', 'today')
        self._dates = {}
        # the labels books are attached to (assetlib.attach): names only, never positions
        self.key = (tuple(r.name for r in sset.roles), tuple(sset.currencies),
                    self.index_names, self.base_date, self.reporting_ccy)

    def node_date(self, m):
        d = self._dates.get(int(m))
        if d is None:
            from ..scenariolib.schema import node_date
            d = self._dates[int(m)] = node_date(self.base_date, int(m))
        return d

    def node_dates_of(self, months):
        return np.array([self.node_date(m) for m in months], dtype=np.int64)

    def spot_day(self, m):
        """Days from node m's date to its FX spot date."""
        if callable(self.spot_days):
            d = self.node_date(m)
            return int(self.spot_days(d)) - d
        if hasattr(self.spot_days, '__getitem__'):
            return int(self.spot_days[int(m)])
        return int(self.spot_days)


def make_context(info: SetInfo, path, as_of: int, shock: Shock | None = None,
                 n_table: int = 0, fix: FixingTable | None = None) -> MarketContext:
    """The market observed at time node ``as_of`` on ``path``, with ``shock`` applied.

    ``as_of`` must be a time node of the path.  The context copies only the node it needs
    (C x G doubles) and keeps read-only views of the observed history up to ``as_of``: the
    curves, and the fixing table ``fix`` cut at the node's date.  ``n_table`` > 0 enables
    per-month discount tables for months 0..n_table-1 after as_of.

    FX (owner's decision 2026-12-02): the context holds the **quote for the spot date**,
    computed from the unshocked node and held fixed under rate shocks; an FX shock bumps the
    quote.  Value-today conversion is ``fx_today(k)`` (spot parity on the context's curves).
    """
    months = path.months
    i = int(np.searchsorted(months, as_of))
    if i >= len(months) or months[i] != as_of:
        raise KeyError(f'month {as_of} is not a time node of the path')
    z_base = np.array(path.zero[i], dtype=np.float64)
    fx_base = np.array(path.fx[i], dtype=np.float64)
    date = info.node_date(as_of)
    sd = info.spot_day(as_of)
    fxq = _quote(info, z_base, fx_base, sd)
    if shock is None or shock.kind == 'none':
        z, fx = z_base, fx_base
    else:
        z, fx = shocks.apply(shock, info, z_base, fx_base)
        if shock.touches_fx():
            fxq = fxq * (fx / np.where(fx_base == 0.0, 1.0, fx_base))
    hist = path.zero[:i + 1]
    if not hist.flags.c_contiguous:
        hist = np.ascontiguousarray(hist)
    hm = months[:i + 1]
    if hm.dtype != np.int32 or not hm.flags.c_contiguous:
        hm = np.ascontiguousarray(hm, dtype=np.int32)
    if fix is not None:
        n = max(0, min(fix.table.shape[1], date - fix.base + 1))
        ftab, fbase = fix.table[:, :n], fix.base
        if n == 0:
            ftab = np.full((fix.table.shape[0], 1), np.nan)
    else:
        ftab, fbase = None, 0
    return MarketContext(int(as_of), info.grid, z, info.interp, info.kind, info.base,
                         info.scomp, info.sfreq, fx, np.array(path.cash[i], dtype=np.float64),
                         info.disc_of, hist, hm, int(n_table), info.fixings, info, shock,
                         int(date), int(sd), int(info.rep), info.crv_ccy, info.crv_basis,
                         info.crv_bucket, fxq, ftab, int(fbase), info.memo_days)


def _quote(info, z, fx, spot_day):
    """Quote for the spot date from the stored FX (value today unless the set stores quotes):
    S_quote = S_today * P_k^{csa rep}(spot) / P_rep(spot)."""
    if info.fx_convention == 'quote' or spot_day == 0:
        return np.array(fx, dtype=np.float64)
    from ..scenariolib import curves
    tau = np.array([spot_day / 365.0])
    rep = info.rep
    out = np.array(fx, dtype=np.float64)
    c_rep = info.disc_of[rep, rep]
    l_rep = curves.lnp(info.grid, z[c_rep], tau, info.interp_name)[0]
    for k in range(len(out)):
        if k != rep and info.disc_of[k, rep] >= 0:
            l_k = curves.lnp(info.grid, z[info.disc_of[k, rep]], tau, info.interp_name)[0]
            out[k] = fx[k] * np.exp(l_k - l_rep)
    return out
