# cython: language_level=3, boundscheck=False, wraparound=False, initializedcheck=False, cdivision=True
"""CPU loop form (BACKEND-TASK 2): the generated model.h bodies driven nogil.

W workers = OpenMP threads (prange, schedule dynamic, one task per iteration: the shared counter of the
reference driver); a task is `task` consecutive policies; each worker keeps its own totals [Q][T] in float64,
added in worker order at the end (in run_book's caller). W = 1: a plain loop, no parallel machinery.
"""
from cython.parallel cimport prange, parallel, threadid
from libc.stdlib cimport malloc, free

cdef extern from "model.h" nogil:
    ctypedef long long i64
    ctypedef struct Book:
        pass
    ctypedef struct State:
        i64 err
        i64 err_cell
        i64 L
    i64 PolInit(const Book* B, i64 nd, State* s, i64 T)
    void Month(const Book* B, i64 nd, State* s, i64 t0, double* o)
    void Disc(const State* s, i64 t0, i64* d, i64 T)
    const int PILOT_NQ
    const int PILOT_DMAX
    const int PILOT_NK
    const i64* QDELAY

NQ = PILOT_NQ
NK = PILOT_NK
DMAX = PILOT_DMAX


cdef void do_range(const Book* B, i64 P, i64 n0, i64 n1, i64 T, double* tot, double* res, i64* disc,
                   i64* errs) noexcept nogil:
    cdef State s
    cdef double o[256]
    cdef i64 n, nd, L, t0, tq
    cdef int q
    for n in range(n0, n1):
        nd = n % P
        L = PolInit(B, nd, &s, T)
        for t0 in range(L + PILOT_DMAX):
            Month(B, nd, &s, t0, o)
            for q in range(PILOT_NQ):
                tq = t0 - QDELAY[q]
                if tq >= 0 and tq < L:
                    tot[q * T + tq] += o[q]
                    if res != NULL:
                        res[(n * PILOT_NQ + q) * T + tq] = o[q]
            if disc != NULL:
                Disc(&s, t0, disc + n * PILOT_NK * T, T)
        if s.err != 0:
            errs[0] += 1
            errs[1] |= s.err
            if errs[2] < 0 or n < errs[2]:
                errs[2] = n
                errs[3] = s.err_cell


def run_book(size_t book_addr, i64 P, i64 N, i64 T, int W, double[:, :, ::1] tot, size_t res_addr,
             size_t disc_addr, i64[:, ::1] errs):
    """Run policies 0..N-1 (data row n mod P) on W workers. tot: [W][Q][T] zeroed by the caller;
    res: float64 [N][Q][T] or 0; disc: int64 [N][K][T] or 0; errs: [W][4] (count, flags, first, cell)."""
    cdef const Book* B = <const Book*> book_addr
    cdef double* res = <double*> res_addr
    cdef i64* disc = <i64*> disc_addr
    cdef i64 task = (N + 8 * W - 1) // (8 * W)
    if task < 64:
        task = 64
    if task > 4096:
        task = 4096
    cdef i64 ntasks = (N + task - 1) // task
    cdef i64 k, a, b
    cdef int w
    assert PILOT_NQ <= 256
    if W == 1:
        with nogil:
            do_range(B, P, 0, N, T, &tot[0, 0, 0], res, disc, &errs[0, 0])
        return task
    with nogil, parallel(num_threads=W):
        for k in prange(ntasks, schedule='dynamic', chunksize=1):
            w = threadid()
            a = k * task
            b = a + task
            if b > N:
                b = N
            do_range(B, P, a, b, T, &tot[w, 0, 0], res, disc, &errs[w, 0])
    return task
