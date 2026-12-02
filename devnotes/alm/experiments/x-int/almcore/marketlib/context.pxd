# cython: language_level=3
# Declarations of marketlib/context.py (Cython pure-Python mode).  A kernel types its
# argument as ``MarketContext`` with ``from cython.cimports.marketlib.context import
# MarketContext`` and then calls df / df_month / df_spread as direct C calls.
cimport cython

cdef double compound_factor(double r, int comp, int freq, double t) noexcept
cdef double implied_rate(double compound, int comp, int freq, double t) noexcept
cdef int locate(const double[::1] grid, int n, double tau) noexcept
cdef double lnp_row(const double[::1] grid, const double[:] z, int n, int interp,
                    double tau) noexcept


@cython.final
cdef class MarketContext:
    cdef readonly int as_of
    cdef readonly int n_curves
    cdef readonly int n_nodes
    cdef readonly int interp
    cdef readonly int n_table
    cdef readonly double[::1] grid
    cdef readonly double[:, ::1] zero
    cdef readonly double[:, ::1] lnp
    cdef readonly double[:, ::1] slope
    cdef readonly int[::1] kind
    cdef readonly int[::1] base
    cdef readonly int[::1] scomp
    cdef readonly int[::1] sfreq
    cdef readonly double[::1] fx
    cdef readonly double[::1] cash
    cdef readonly int[:, ::1] disc_of
    cdef readonly const double[:, :, ::1] hist
    cdef readonly int[::1] hist_month
    cdef double[:, ::1] _table
    cdef signed char[::1] _has_table
    cdef readonly int date
    cdef readonly int spot_day
    cdef readonly int rep
    cdef readonly int rep_curve
    cdef readonly int[::1] crv_ccy
    cdef readonly int[::1] crv_basis
    cdef readonly int[::1] crv_bucket
    cdef readonly double[::1] fxq
    cdef readonly const double[:, :] fix
    cdef readonly int fix_base
    cdef readonly int fix_n
    cdef readonly int memo_days
    cdef double[:, ::1] _memo
    cdef int _has_memo
    cdef readonly object fixings
    cdef readonly object info
    cdef readonly object shock

    cdef double _lnp_plain(self, int c, double tau) noexcept
    cdef double _spread_value(self, int c, double tau) noexcept
    cdef void _fill_table(self, int c) noexcept
    cpdef double zero_rate(self, int c, double tau) noexcept
    cpdef double logdf(self, int c, double tau) noexcept
    cpdef double df(self, int c, double tau) noexcept
    cpdef double df_spread(self, int c, double tau, double extra, int comp, int freq) noexcept
    cpdef double df_month(self, int c, int m) noexcept
    cpdef object df_table(self, int c)
    cpdef double fwd_rate(self, int c, double t1, double t2, int comp, int freq) noexcept
    cpdef double annual_rate_months(self, int c, int tenor_m, int fwd_m) except? -1.0
    cpdef double fixing(self, int c, int month, int tenor_m, int comp, int freq) except? -1.0
    cpdef double fx_spot(self, int k, int j) noexcept
    cpdef double fx_forward(self, int k, int j, double tau) noexcept
    cpdef int hist_index(self, int month) except -2
    cdef void _alloc_memo(self)
    cpdef double df_day(self, int c, int day) noexcept
    cpdef double fx_today(self, int k) noexcept
    cpdef double fixing_at(self, int index, int serial) except? -1.0
