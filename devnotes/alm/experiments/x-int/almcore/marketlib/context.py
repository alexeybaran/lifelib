# cython: boundscheck=False, wraparound=False, cdivision=True, initializedcheck=False
"""MarketContext: the market observed after month ``as_of`` on one path, one shock applied.

Cython pure-Python mode (declarations in ``context.pxd``): runs uncompiled as plain Python and
compiles to a ``cdef`` class whose ``cpdef`` methods are direct C calls from a typed kernel.

Conventions (DESIGN.md section 3):

* ``tau`` is a time in years from the context date.  Whole-month consumers pass ``m / 12``
  (``df_month``); date-based consumers pass Act/365F year fractions.
* Discount curves are QuantLib ``ZeroCurve`` (continuous zero rates, linear in the zero rate,
  flat-forward extrapolation after the last node) or, if the set says ``loglinear_df``,
  ``DiscountCurve<LogLinear>`` (flat forwards between nodes).
* A ``spread`` role is a QuantLib ``ZeroSpreadedTermStructure`` over its base curve: the
  base zero rate, quoted in the spread's compounding, plus the spread, converted back to
  continuous compounding.  ``df_spread`` adds an instrument spread with explicit compounding.
* ``hist`` is a read-only view of the path's observed (unshocked) curves at time nodes
  <= ``as_of``: nothing later is reachable from a context (no look-ahead).

The context is immutable except for the per-month discount tables, which are filled lazily
and deterministically (idempotent writes).
"""
import cython

if cython.compiled:
    from cython.cimports.libc.math import exp, log, pow as cpow, NAN
else:
    from math import exp, log, nan as NAN
    from math import pow as cpow

import numpy as np

# Codes (C constants when compiled; the public names are in marketlib/__init__.py).
_SIMPLE = cython.declare(cython.int, 0)
_COMPOUNDED = cython.declare(cython.int, 1)
_CONTINUOUS = cython.declare(cython.int, 2)
_NO_FREQUENCY = cython.declare(cython.int, -1)
_SPREAD = cython.declare(cython.int, 2)


def compound_factor(r, comp, freq, t):
    """QuantLib ``InterestRate::compoundFactor`` (Simple, Compounded, Continuous)."""
    f: cython.double = freq
    if comp == _SIMPLE:
        return 1.0 + r * t
    elif comp == _COMPOUNDED:
        return cpow(1.0 + r / f, f * t)
    return exp(r * t)


def implied_rate(compound, comp, freq, t):
    """QuantLib ``InterestRate::impliedRate`` for t > 0."""
    f: cython.double = freq
    if compound == 1.0:
        return 0.0
    if comp == _SIMPLE:
        return (compound - 1.0) / t
    elif comp == _COMPOUNDED:
        return (cpow(compound, 1.0 / (f * t)) - 1.0) * f
    return log(compound) / t


def locate(grid, n, tau):
    """QuantLib ``Interpolation::locate``: segment i with grid[i] <= tau < grid[i+1],
    clamped to 0..n-2."""
    lo: cython.int
    hi: cython.int
    mid: cython.int
    if tau < grid[0]:
        return 0
    if tau > grid[n - 1]:
        return n - 2
    lo = 0
    hi = n - 1
    while lo < hi:
        mid = (lo + hi) // 2
        if tau < grid[mid]:
            hi = mid
        else:
            lo = mid + 1
    return lo - 1


def lnp_row(grid, z, n, interp, tau):
    """ln P(tau) of one curve row of zero rates (used for history; the current curve uses
    the precomputed slopes, which are the same expressions)."""
    i: cython.int
    r: cython.double
    s: cython.double
    tl: cython.double
    inst: cython.double
    if tau < 0.0:
        return NAN
    if tau == 0.0:
        return 0.0
    tl = grid[n - 1]
    if interp == 0:
        if tau <= tl:
            i = locate(grid, n, tau)
            r = z[i] + (tau - grid[i]) * ((z[i + 1] - z[i]) / (grid[i + 1] - grid[i]))
        else:
            s = (z[n - 1] - z[n - 2]) / (grid[n - 1] - grid[n - 2])
            inst = z[n - 1] + tl * s
            r = (z[n - 1] * tl + inst * (tau - tl)) / tau
        return -r * tau
    if tau <= tl:
        i = locate(grid, n, tau)
        return -z[i] * grid[i] + (tau - grid[i]) * (
            (-z[i + 1] * grid[i + 1] + z[i] * grid[i]) / (grid[i + 1] - grid[i]))
    s = (-z[n - 1] * grid[n - 1] + z[n - 2] * grid[n - 2]) / (grid[n - 1] - grid[n - 2])
    return -z[n - 1] * tl + (tau - tl) * s


class MarketContext:
    """Immutable market of one (path, as_of, shock).  Build with ``marketlib.make_context``."""

    def __init__(self, as_of, grid, zero, interp, kind, base, scomp, sfreq, fx, cash, disc_of,
                 hist, hist_month, n_table, fixings, info, shock, date=0, spot_day=0, rep=0,
                 crv_ccy=None, crv_basis=None, crv_bucket=None, fxq=None, fix=None,
                 fix_base=0, memo_days=0):
        c: cython.int
        g: cython.int
        n: cython.int
        self.as_of = as_of
        self.grid = grid
        self.zero = zero
        self.n_curves = zero.shape[0]
        self.n_nodes = zero.shape[1]
        self.interp = interp
        self.kind = kind
        self.base = base
        self.scomp = scomp
        self.sfreq = sfreq
        self.fx = fx
        self.cash = cash
        self.disc_of = disc_of
        self.hist = hist
        self.hist_month = hist_month
        self.fixings = fixings
        self.info = info
        self.shock = shock
        n = self.n_nodes
        lnp_a = np.empty((self.n_curves, n))
        slope_a = np.zeros((self.n_curves, n))
        lnp: cython.double[:, ::1] = lnp_a
        slope: cython.double[:, ::1] = slope_a
        zv: cython.double[:, ::1] = self.zero
        gv: cython.double[::1] = self.grid
        kv: cython.int[::1] = self.kind
        for c in range(self.n_curves):
            for g in range(n):
                lnp[c, g] = -zv[c, g] * gv[g]
            for g in range(n - 1):
                if interp == 0 or kv[c] == _SPREAD:
                    slope[c, g] = (zv[c, g + 1] - zv[c, g]) / (gv[g + 1] - gv[g])
                else:
                    slope[c, g] = (lnp[c, g + 1] - lnp[c, g]) / (gv[g + 1] - gv[g])
        self.lnp = lnp_a
        self.slope = slope_a
        self.n_table = n_table
        self._table = np.empty((self.n_curves, max(n_table, 1)))
        self._has_table = np.zeros(self.n_curves, dtype=np.int8)
        # X-INT: the calendar date of the node, the FX spot convention, curve attributes the
        # leg kernel needs, the observed fixing table (a view ending at ``date``) and a lazy
        # per-day discount-factor memo (deterministic, idempotent writes).
        self.date = date
        self.spot_day = spot_day
        self.rep = rep
        self.rep_curve = disc_of[rep, rep]
        self.crv_ccy = crv_ccy if crv_ccy is not None else np.zeros(self.n_curves, np.int32)
        self.crv_basis = crv_basis if crv_basis is not None else np.zeros(self.n_curves, np.int32)
        self.crv_bucket = crv_bucket if crv_bucket is not None else -np.ones(self.n_curves, np.int32)
        self.fxq = fxq if fxq is not None else np.array(fx, dtype=np.float64)
        if fix is None:
            fix = np.full((1, 1), NAN)
        self.fix = fix
        self.fix_base = fix_base
        self.fix_n = fix.shape[1]
        self.memo_days = memo_days
        self._memo = np.empty((0, 0))
        self._has_memo = 0

    # -- curves ------------------------------------------------------------------------------
    def _lnp_plain(self, c, tau):
        """ln P(tau) of a disc or proj curve."""
        n: cython.int = self.n_nodes
        i: cython.int
        r: cython.double
        tl: cython.double
        zmax: cython.double
        inst: cython.double
        if tau < 0.0:
            return NAN
        if tau == 0.0:
            return 0.0
        tl = self.grid[n - 1]
        if self.interp == 0:
            if tau <= tl:
                i = locate(self.grid, n, tau)
                r = self.zero[c, i] + (tau - self.grid[i]) * self.slope[c, i]
            else:
                zmax = self.zero[c, n - 1]
                inst = zmax + tl * self.slope[c, n - 2]
                r = (zmax * tl + inst * (tau - tl)) / tau
            return -r * tau
        if tau <= tl:
            i = locate(self.grid, n, tau)
            return self.lnp[c, i] + (tau - self.grid[i]) * self.slope[c, i]
        return self.lnp[c, n - 1] + (tau - tl) * self.slope[c, n - 2]

    def _spread_value(self, c, tau):
        """Spread of a spread role at tau: linear between nodes, flat outside."""
        n: cython.int = self.n_nodes
        i: cython.int
        if tau >= self.grid[n - 1]:
            return self.zero[c, n - 1]
        i = locate(self.grid, n, tau)
        return self.zero[c, i] + (tau - self.grid[i]) * self.slope[c, i]

    def zero_rate(self, c, tau):
        """Continuously compounded zero rate of curve c (for a spread role: its spread)."""
        if self.kind[c] == _SPREAD:
            return self._spread_value(c, tau)
        if tau == 0.0:
            return self.zero[c, 0]
        return -self._lnp_plain(c, tau) / tau

    def logdf(self, c, tau):
        if self.kind[c] == _SPREAD:
            return log(self.df(c, tau))
        return self._lnp_plain(c, tau)

    def df(self, c, tau):
        """Discount factor P(as_of, as_of + tau) of curve c; for a spread role, its base curve
        spreaded in the role's compounding."""
        if self.kind[c] == _SPREAD:
            return self.df_spread(c, tau, 0.0, -1, 0)
        return exp(self._lnp_plain(c, tau))

    def df_spread(self, c, tau, extra, comp, freq):
        """ZeroSpreaded discount factor: curve c (a disc/proj curve, or a spread role over its
        base) plus ``extra``, both quoted with compounding ``comp``/``freq`` (comp < 0: the
        role's own).  Same operation order as QuantLib / BondPortfolio."""
        b: cython.int = c
        s: cython.double = extra
        zr: cython.double
        rc: cython.double
        if tau < 0.0:
            return NAN
        if tau == 0.0:
            return 1.0
        if self.kind[c] == _SPREAD:
            b = self.base[c]
            s = self._spread_value(c, tau) + extra
            if comp < 0:
                comp = self.scomp[c]
                freq = self.sfreq[c]
        elif comp < 0:
            comp = _CONTINUOUS
        zr = implied_rate(1.0 / exp(self._lnp_plain(b, tau)), comp, freq, tau) + s
        rc = implied_rate(compound_factor(zr, comp, freq, tau), _CONTINUOUS, _NO_FREQUENCY, tau)
        return exp(-rc * tau)

    def _fill_table(self, c):
        m: cython.int
        for m in range(self.n_table):
            self._table[c, m] = self.df(c, m / 12.0)
        self._has_table[c] = 1

    def df_month(self, c, m):
        """P(as_of, as_of + m months) at tau = m / 12, from the per-month table when m is
        inside it (filled on first use, one per curve)."""
        if 0 <= m < self.n_table:
            if self._has_table[c] == 0:
                self._fill_table(c)
            return self._table[c, m]
        return self.df(c, m / 12.0)

    def df_table(self, c):
        """The per-month table of curve c as a read-only array [n_table]."""
        if self._has_table[c] == 0:
            self._fill_table(c)
        a = np.asarray(self._table[c])
        a.flags.writeable = False
        return a

    def fwd_rate(self, c, t1, t2, comp, freq):
        """Forward rate between t1 and t2 (years from as_of) in the given compounding."""
        return implied_rate(self.df(c, t1) / self.df(c, t2), comp, freq, t2 - t1)

    # -- fixings: the observed past -----------------------------------------------------------
    def hist_index(self, month):
        """Index into ``hist`` of the time node at ``month`` (<= as_of)."""
        lo: cython.int = 0
        hi: cython.int = self.hist_month.shape[0]
        mid: cython.int
        if month > self.as_of:
            raise ValueError(f'month {month} is after the context date {self.as_of}: '
                             'no look-ahead')
        while lo < hi:
            mid = (lo + hi) // 2
            if self.hist_month[mid] < month:
                lo = mid + 1
            else:
                hi = mid
        if lo == self.hist_month.shape[0] or self.hist_month[lo] != month:
            raise KeyError(f'month {month} is not an observed time node')
        return lo

    def fixing(self, c, month, tenor_m, comp, freq):
        """Rate of tenor ``tenor_m`` months observed at ``month`` <= as_of on curve c
        (unshocked: a fixing is a fact), quoted with comp/freq over tau = tenor_m / 12."""
        h: cython.int = self.hist_index(month)
        tau: cython.double = tenor_m / 12.0
        lnp: cython.double = lnp_row(self.grid, self.hist[h, c], self.n_nodes, self.interp, tau)
        return implied_rate(exp(-lnp), comp, freq, tau)

    def annual_rate_months(self, c, tenor_m, fwd_m):
        """dv01_sec's ``Market.rate(tenor_month, forward_month)``: the annually compounded
        rate for ``tenor_m`` months starting at absolute month ``fwd_m``: the observed spot
        rate if fwd_m < as_of, else the forward on this (shocked) curve."""
        h: cython.int
        p1: cython.double
        p2: cython.double
        if tenor_m == 0:
            return 0.0
        if fwd_m < self.as_of:
            h = self.hist_index(fwd_m)
            p2 = exp(lnp_row(self.grid, self.hist[h, c], self.n_nodes, self.interp,
                             tenor_m / 12.0))
            return cpow(1.0 / p2, 12.0 / tenor_m) - 1.0
        p1 = self.df_month(c, fwd_m - self.as_of)
        p2 = self.df_month(c, fwd_m + tenor_m - self.as_of)
        return cpow(p1 / p2, 12.0 / tenor_m) - 1.0

    def past_fixing(self, index, month):
        """A published fixing before month 0 (``FixingHistory``)."""
        f = self.fixings.get(index)
        if f is None:
            raise KeyError(index)
        i = int(np.searchsorted(f.months, month))
        if i == len(f.months) or f.months[i] != month:
            raise KeyError(f'no {index} fixing at month {month}')
        return float(f.rates[i])

    # -- FX ----------------------------------------------------------------------------------
    def fx_spot(self, k, j):
        """Units of currency j per unit of currency k."""
        return self.fx[k] / self.fx[j]

    def fx_forward(self, k, j, tau):
        """Forward price of one unit of k in units of j for delivery at tau: spot times the
        k discount factor collateralised in j (it carries the cross-currency basis) over
        j's own discount factor.  NaN if the set has no such curve."""
        ck: cython.int = self.disc_of[k, j]
        cj: cython.int = self.disc_of[j, j]
        if ck < 0 or cj < 0:
            return NAN
        return self.fx[k] / self.fx[j] * self.df(ck, tau) / self.df(cj, tau)

    # -- X-INT: dated access for the leg kernel ------------------------------------------------
    def _alloc_memo(self):
        # zeros (calloc): pages are committed only when a day on them is used; 0.0 marks
        # "not computed yet" (a discount factor is never exactly 0)
        self._memo = np.zeros((self.n_curves, max(self.memo_days, 1)))
        self._has_memo = 1

    def df_day(self, c, day):
        """P(date, date + day) of curve c at tau = day / 365 (Act/365F), memoised per
        (curve, day) for 0 <= day < memo_days (flows fall on whole days, so the memo is exact)."""
        x: cython.double
        if 0 <= day < self.memo_days:
            if self._has_memo == 0:
                self._alloc_memo()
            x = self._memo[c, day]
            if x == 0.0:
                x = self.df(c, day / 365.0)
                self._memo[c, day] = x
            return x
        return self.df(c, day / 365.0)

    def fx_today(self, k):
        """Value today, in the reporting currency, of one unit of currency k: the quoted spot
        (for the spot date) carried back on k's curve collateralised in the reporting currency
        and discounted on the reporting curve (QuantLib's FX engines)."""
        if k == self.rep:
            return 1.0
        return (self.fxq[k] * self.df_day(self.rep_curve, self.spot_day)
                / self.df_day(self.disc_of[k, self.rep], self.spot_day))

    def fixing_at(self, index, serial):
        """Published value of index ``index`` fixed on date ``serial`` <= the context date
        (NaN where the table has no value)."""
        i: cython.int = serial - self.fix_base
        if serial > self.date:
            raise ValueError(f'fixing on {serial} is after the context date {self.date}: '
                             'no look-ahead')
        if i < 0 or i >= self.fix_n:
            return NAN
        return self.fix[index, i]
