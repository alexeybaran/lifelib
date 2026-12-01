"""Boundary probe for X-COST task 2: the four call shapes a compiled Cell makes into a kernel.

Cython pure-Python mode; the .pxd beside it lets another Cython module cimport the entry points.
Runs uncompiled as plain Python too.
"""
import cython


@cython.ccall
def f_dd(x: cython.double, y: cython.double) -> cython.double:
    """Doubles in, double out."""
    return x * y + 1.0


@cython.ccall
def f_mv(x: cython.double[::1], out: cython.double[::1]) -> cython.int:
    """Memoryview hand-off: out[i] = 2 x[i]; returns len(x)."""
    n: cython.Py_ssize_t = x.shape[0]
    i: cython.Py_ssize_t
    for i in range(n):
        out[i] = 2.0 * x[i]
    return n


@cython.cclass
class Rec:
    """A record with typed attributes and a ccall method."""
    a = cython.declare(cython.double, visibility='public')
    b = cython.declare(cython.double, visibility='public')
    n = cython.declare(cython.int, visibility='public')

    def __init__(self, a: cython.double, b: cython.double, n: cython.int):
        self.a = a
        self.b = b
        self.n = n

    @cython.ccall
    def value(self, t: cython.double) -> cython.double:
        return self.a + self.b * t


@cython.ccall
def make_rec(a: cython.double, b: cython.double, n: cython.int) -> Rec:
    """A function returning a record."""
    r: Rec = Rec.__new__(Rec)
    r.a = a
    r.b = b
    r.n = n
    return r


def noop():
    """Python-level baseline: a def taking nothing."""
    return None
