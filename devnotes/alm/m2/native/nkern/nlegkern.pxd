# cython: language_level=3
# Declarations of nlegkern.pyx: the leg kernel's valuation (no risk) as a cohort call and as a
# scalar per-package call, both callable as C from another Cython module or from a model compiled
# by modelx-cython with ``native_kernels`` (X1, native call granularity).
from almcore.marketlib.context cimport MarketContext

cdef class PBook:
    cdef readonly Py_ssize_t nleg
    cdef readonly Py_ssize_t npkg
    cdef long long[::1] cf_lo
    cdef int[::1] lg_ccy
    cdef int[::1] lg_disc
    cdef int[::1] lg_proj
    cdef int[::1] lg_index
    cdef double[::1] lg_zs
    cdef int[::1] cf_kind
    cdef int[::1] cf_date
    cdef double[::1] cf_amount
    cdef double[::1] cf_nominal
    cdef double[::1] cf_accrual_period
    cdef double[::1] cf_gearing
    cdef double[::1] cf_spread
    cdef int[::1] cf_fixing_date
    cdef int[::1] cf_index_start
    cdef int[::1] cf_index_end
    cdef double[::1] cf_index_tau
    cdef long long[::1] pk_lo
    cdef long long[::1] pk_leg
    cdef double[::1] pk_ratio
    cdef double[::1] pk_cash_ratio
    cdef double[::1] pk_deriv_ratio
    cdef double[::1] lv
    cdef readonly double o_pvc
    cdef readonly double o_pvd
    cdef readonly int err

cdef double leg_value(PBook b, MarketContext mk, Py_ssize_t l) noexcept
cdef double leg_value_from(PBook b, MarketContext mk, Py_ssize_t l, long long lo) noexcept
cpdef int cohort_values(PBook b, MarketContext mk, double[::1] pv, double[::1] pvc,
                        double[::1] pvd) noexcept
cpdef double pkg_value(PBook b, MarketContext mk, Py_ssize_t p) noexcept
