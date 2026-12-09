# cython: language_level=3
# Declarations of nstep.pyx: the step's monthly kernels (valuation, receipts, margin) as native
# entries that take no per-call arrays.  A book's units are bound once per month (``bind``);
# outputs live in the book (``NBook``) and in an accumulator (``NAcc``).  Callable as C from
# another Cython module (cimport) or from a model compiled by modelx-cython with
# ``native_kernels: ['nkern.nstep']`` (F2).
from almcore.marketlib.context cimport MarketContext
from nkern.nlegkern cimport PBook

cdef class NAcc:
    cdef readonly int C
    cdef readonly int NS
    cdef readonly object rec_np
    cdef readonly object lost_np
    cdef readonly object mtm_np
    cdef double[::1] rec
    cdef double[::1] lost
    cdef double[::1] mtm

cdef class NBook(PBook):
    cdef readonly int C
    cdef readonly int NS
    cdef readonly int T
    cdef readonly bint all_rows
    cdef readonly Py_ssize_t nrows
    cdef readonly object lv_np
    cdef readonly object pv_np
    cdef readonly object pvc_np
    cdef readonly object pvd_np
    cdef readonly object uv
    cdef readonly object R_obj
    cdef double[:, ::1] R
    cdef int[::1] lccy
    cdef long long[::1] netting
    cdef double[::1] u
    cdef long long[::1] rows
    cdef double[::1] pv
    cdef double[::1] pvc
    cdef double[::1] pvd
    cdef double[::1] lu
    cdef double[::1] rc
    cdef double[::1] mt
    cdef long long[::1] cur
    cdef int cur_date

cpdef int acc_reset(NAcc acc) noexcept
cpdef Py_ssize_t bind(NBook b, double[::1] u) noexcept
cpdef int value_held(NBook b, MarketContext mk) noexcept
cpdef int receipts_add(NBook b, int m, NAcc acc) noexcept
cpdef int margin_add(NBook b, NAcc acc) noexcept
cpdef int cohort_month(NBook b, MarketContext mk, int m, NAcc acc) noexcept
cpdef int margin_units_add(NBook b, double[::1] u, double[::1] pvd, NAcc acc) noexcept
cpdef double pkg_value(NBook b, MarketContext mk, Py_ssize_t p) noexcept
