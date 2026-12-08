# cython: language_level=3, boundscheck=False, wraparound=False
"""A hand-written compiled caller (proxy for a compiled model calling the kernel natively):
the loop over cohort-months in C, the kernel reached by ``cimport`` (C calls through the
module's exported function pointers), no Python object created per call."""
from almcore.marketlib.context cimport MarketContext
from nkern.nlegkern cimport PBook, cohort_values, pkg_value


def drive_cohort(list bs, list mks, list outs):
    """(2) one native call per cohort-month."""
    cdef Py_ssize_t k, n = len(bs)
    cdef int err = 0
    cdef tuple o
    for k in range(n):
        o = <tuple>outs[k]
        err |= cohort_values(<PBook>bs[k], <MarketContext>mks[k], o[0], o[1], o[2])
    return err


def drive_pkg(list bs, list mks, double[::1] pv, double[::1] pvc, double[::1] pvd,
              long long[::1] off):
    """(3) one native call per package-month (scalar kernel, no arrays)."""
    cdef Py_ssize_t k, p, o, n = len(bs)
    cdef PBook b
    cdef MarketContext mk
    for k in range(n):
        b = <PBook>bs[k]
        mk = <MarketContext>mks[k]
        o = off[k]
        for p in range(b.npkg):
            pv[o + p] = pkg_value(b, mk, p)
            pvc[o + p] = b.o_pvc
            pvd[o + p] = b.o_pvd
    return 0


def drive_entry(list atts, list mks, f):
    """(1) today's Python-level entry (``assetlib.values``) called from compiled code."""
    cdef Py_ssize_t k, n = len(atts)
    out = [None] * n
    for k in range(n):
        out[k] = f(atts[k], mks[k])
    return out
