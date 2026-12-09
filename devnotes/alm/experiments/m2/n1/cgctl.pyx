# cython: language_level=3
"""Callgrind client requests: zero the counters and dump them, around a region of a run."""
cdef extern from *:
    """
    #include <valgrind/callgrind.h>
    static void n1_cg_zero(void) { CALLGRIND_ZERO_STATS; }
    static void n1_cg_dump(const char *s) { CALLGRIND_DUMP_STATS_AT(s); }
    """
    void n1_cg_zero()
    void n1_cg_dump(const char *s)


def zero():
    n1_cg_zero()


def dump(str name):
    b = name.encode()
    n1_cg_dump(b)
