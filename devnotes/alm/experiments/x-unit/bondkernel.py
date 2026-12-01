"""Representation (a): batch kernels over a CSR flow table, Cython pure-Python mode.

The same source runs uncompiled (CPython) and compiled (cythonize -> extension).  Stateless; the
caller allocates the outputs.  Flows of a row are sorted by month (hence by time).
"""
import cython

if cython.compiled:
    from cython.cimports.libc.math import exp, expm1
else:
    from math import exp, expm1



@cython.boundscheck(False)
@cython.wraparound(False)
@cython.ccall
def receipts(row_ptr: cython.longlong[::1], f_month: cython.int[::1], f_amt: cython.double[::1],
             r0: cython.Py_ssize_t, r1: cython.Py_ssize_t, out: cython.double[:, ::1]) -> cython.void:
    """out[i - r0, m] += amount of each flow of rows r0..r1-1 in month m (0 <= m < out.shape[1])."""
    i: cython.Py_ssize_t
    q: cython.Py_ssize_t
    m: cython.int
    nm: cython.int = out.shape[1]
    for i in range(r0, r1):
        for q in range(row_ptr[i], row_ptr[i + 1]):
            m = f_month[q]
            if 0 <= m < nm:
                out[i - r0, m] += f_amt[q]


@cython.boundscheck(False)
@cython.wraparound(False)
@cython.cdivision(True)
@cython.ccall
def value_risk(row_ptr: cython.longlong[::1], f_month: cython.int[::1], f_time: cython.double[::1],
               f_amt: cython.double[::1], zspread: cython.double[::1], issue: cython.longlong[::1],
               x: cython.double[::1], L: cython.double[:, ::1], keys: cython.double[::1],
               dec_month: cython.longlong[::1], val_time: cython.double[::1],
               r0: cython.Py_ssize_t, r1: cython.Py_ssize_t, d0: cython.Py_ssize_t, d1: cython.Py_ssize_t,
               do_risk: cython.bint, out_v: cython.double[:, ::1], out_k: cython.double[:, :, ::1]) -> cython.Py_ssize_t:
    """Value (and risk) per unit of rows r0..r1-1 at decision dates d0..d1-1.

    out_v[i - r0, d - d0]; out_k[i - r0, d - d0, j] for j < 14 when do_risk.  Returns the number of
    flows visited (for ns/flow accounting)."""
    i: cython.Py_ssize_t
    d: cython.Py_ssize_t
    q: cython.Py_ssize_t
    lo: cython.Py_ssize_t
    hi: cython.Py_ssize_t
    a: cython.Py_ssize_t
    b: cython.Py_ssize_t
    mid: cython.Py_ssize_t
    seg: cython.Py_ssize_t
    ks: cython.Py_ssize_t
    j: cython.Py_ssize_t
    M: cython.longlong
    T: cython.double
    tau: cython.double
    l: cython.double
    pv: cython.double
    v: cython.double
    z: cython.double
    w: cython.double
    nseg: cython.Py_ssize_t = x.shape[0] - 2
    acc = cython.declare(cython.double[14])
    visited: cython.Py_ssize_t = 0
    BP: cython.double = 1e-4          # typed locals: module globals would be Python objects
    NKEY: cython.Py_ssize_t = 12
    for d in range(d0, d1):
        M = dec_month[d]
        T = val_time[d]
        for i in range(r0, r1):
            if issue[i] > M:
                continue
            lo = row_ptr[i]
            hi = row_ptr[i + 1]
            if hi == lo or f_month[hi - 1] < M:
                continue
            a = lo
            b = hi
            while a < b:
                mid = (a + b) // 2
                if f_month[mid] < M:
                    a = mid + 1
                else:
                    b = mid
            z = zspread[i]
            v = 0.0
            seg = 0
            ks = 0
            for j in range(14):
                acc[j] = 0.0
            for q in range(a, hi):
                tau = f_time[q] - T
                while seg < nseg and tau >= x[seg + 1]:
                    seg += 1
                l = L[M, seg] + (tau - x[seg]) * (L[M, seg + 1] - L[M, seg]) / (x[seg + 1] - x[seg])
                pv = f_amt[q] * exp(l - z * tau)
                v += pv
                if do_risk:
                    while ks < NKEY and tau >= keys[ks]:
                        ks += 1
                    if ks == 0:
                        acc[0] += pv * expm1(-BP * tau)
                    elif ks == NKEY:
                        acc[NKEY - 1] += pv * expm1(-BP * tau)
                    else:
                        w = (tau - keys[ks - 1]) / (keys[ks] - keys[ks - 1])
                        acc[ks] += pv * expm1(-BP * w * tau)
                        w = (keys[ks] - tau) / (keys[ks] - keys[ks - 1])
                        acc[ks - 1] += pv * expm1(-BP * w * tau)
                    acc[12] += pv * expm1(-BP * tau)
            visited += hi - a
            out_v[i - r0, d - d0] = v
            if do_risk:
                for j in range(14):
                    out_k[i - r0, d - d0, j] = acc[j]
    return visited
