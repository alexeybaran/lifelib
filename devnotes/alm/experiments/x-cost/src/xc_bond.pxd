cimport cython

@cython.final
cdef class FixedBook:
    cdef readonly Py_ssize_t n, nnz
    cdef Py_ssize_t[::1] row_ptr
    cdef int[::1] flow_month
    cdef double[::1] flow_amt
    cdef readonly object row_ptr_a, flow_month_a, flow_amt_a

@cython.final
cdef class Curve:
    cdef readonly Py_ssize_t ng, nshock
    cdef double[::1] grid, ld
    cdef double[:, ::1] dld
    cdef readonly object grid_a, ld_a, dld_a

cpdef Py_ssize_t values(FixedBook book, Curve c, int as_of, double[::1] out)
cpdef Py_ssize_t risk(FixedBook book, Curve c, int as_of, double[:, ::1] out)
cpdef Py_ssize_t values_tab(FixedBook book, Curve c, int as_of, double[::1] out)
cpdef Py_ssize_t risk_tab(FixedBook book, Curve c, int as_of, double[:, ::1] out)
cpdef receipts_matrix(FixedBook book, Py_ssize_t months)
cpdef value_matrix(FixedBook book, Curve c, Py_ssize_t months)
cpdef double row_dot(double[::1] q, double[:, ::1] M, Py_ssize_t row)
cpdef int scale_into(double[::1] q, double f, double[::1] out)
cpdef double trial_native(double[:, ::1] R, double[:, ::1] V, double b, double liab0, Py_ssize_t months)
cpdef double trial_native_alloc(double[:, ::1] R, double[:, ::1] V, double b, double liab0, Py_ssize_t months)
