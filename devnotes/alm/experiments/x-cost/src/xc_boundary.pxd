cdef class Rec:
    cdef public double a
    cdef public double b
    cdef public int n
    cpdef double value(self, double t)

cpdef double f_dd(double x, double y)
cpdef int f_mv(double[::1] x, double[::1] out)
cpdef Rec make_rec(double a, double b, int n)
