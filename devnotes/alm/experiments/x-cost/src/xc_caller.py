"""Hand-written Cython caller of xc_boundary through cimport: the C-level reference for task 2.

Each loop performs the same arithmetic as the modelx Cells in xcost_model.py.
"""
import cython
from cython.cimports.xc_boundary import f_dd, f_mv, Rec, make_rec


@cython.ccall
def loop_base(n: cython.Py_ssize_t) -> cython.double:
    s: cython.double = 0.0
    i: cython.Py_ssize_t
    for i in range(n):
        s += 1e-9 * i * 1.0 + 1.0
    return s


@cython.ccall
def loop_dd(n: cython.Py_ssize_t) -> cython.double:
    s: cython.double = 0.0
    i: cython.Py_ssize_t
    for i in range(n):
        s += f_dd(1e-9 * i, 1.0)
    return s


@cython.ccall
def loop_mv(n: cython.Py_ssize_t, x: cython.double[::1], o: cython.double[::1]) -> cython.double:
    s: cython.double = 0.0
    i: cython.Py_ssize_t
    for i in range(n):
        s += f_mv(x, o)
    return s


@cython.ccall
def loop_mv_obj(n: cython.Py_ssize_t, x: object, o: object) -> cython.double:
    """The arrays passed as Python objects: a buffer acquisition per call, as from untyped code."""
    s: cython.double = 0.0
    i: cython.Py_ssize_t
    for i in range(n):
        s += f_mv(x, o)
    return s


@cython.ccall
def loop_meth(n: cython.Py_ssize_t, r: Rec) -> cython.double:
    s: cython.double = 0.0
    i: cython.Py_ssize_t
    for i in range(n):
        s += r.value(1e-9 * i)
    return s


@cython.ccall
def loop_attr(n: cython.Py_ssize_t, r: Rec) -> cython.double:
    s: cython.double = 0.0
    i: cython.Py_ssize_t
    for i in range(n):
        s += r.a
    return s


@cython.ccall
def loop_make(n: cython.Py_ssize_t) -> cython.double:
    s: cython.double = 0.0
    i: cython.Py_ssize_t
    r: Rec
    for i in range(n):
        r = make_rec(1e-9 * i, 1.0, 3)
        s += r.a
    return s
