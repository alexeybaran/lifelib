# cython: language_level=3, boundscheck=False, wraparound=False, initializedcheck=False, cdivision=True
"""CPU check of the GPU form (BACKEND-TASK 5): the GPU kernel's per-thread code (the same generated model.h),
driven as kernel.cu drives it on the device: blocks of 128 threads stepping through the months together, the warp
tree (lane l += lane l + o, o = 16, 8, 4, 2, 1) and the warps in order into one float64 partial per block,
quantity and month, then the blocks added in block order into the totals."""
from libc.stdlib cimport malloc, free
from libc.string cimport memset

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

DEF BLOCK = 128
DEF WARPS = 4


def run_chunk(size_t book_addr, i64 n0, i64 count, i64 T, double[::1] totals, size_t perpol_addr,
              size_t disc_addr, i64[::1] errinfo):
    """Policies n0 .. n0+count-1, data row = n (a materialised book: nrows = the book's size).
    totals [Q*T] (+=); perpol [count][Q][T] or 0; disc [count][K][T] or 0; errinfo [4]."""
    cdef const Book* B = <const Book*> book_addr
    cdef double* perpol = <double*> perpol_addr
    cdef i64* disc = <i64*> disc_addr
    cdef i64 nblocks = (count + BLOCK - 1) // BLOCK
    cdef State* st = <State*> malloc(BLOCK * sizeof(State))
    cdef i64* L = <i64*> malloc(BLOCK * sizeof(i64))
    cdef double* o = <double*> malloc(BLOCK * PILOT_NQ * sizeof(double))
    cdef double* part = <double*> malloc(nblocks * PILOT_NQ * T * sizeof(double))
    cdef double v[32]
    cdef double ws[WARPS]
    cdef i64 b, tid, i, n, Lmax, t0, tq, k
    cdef int q, w, lane, off
    cdef double acc
    memset(part, 0, nblocks * PILOT_NQ * T * sizeof(double))
    with nogil:
        for b in range(nblocks):
            Lmax = 0
            for tid in range(BLOCK):
                i = b * BLOCK + tid
                L[tid] = 0
                st[tid].err = 0
                st[tid].err_cell = 0
                if i < count:
                    L[tid] = PolInit(B, n0 + i, &st[tid], T)
                if L[tid] > Lmax:
                    Lmax = L[tid]
            for t0 in range(Lmax + PILOT_DMAX):
                for tid in range(BLOCK):
                    i = b * BLOCK + tid
                    if i < count and t0 < L[tid] + PILOT_DMAX:
                        Month(B, n0 + i, &st[tid], t0, &o[tid * PILOT_NQ])
                        if disc != NULL:
                            Disc(&st[tid], t0, disc + i * PILOT_NK * T, T)
                for q in range(PILOT_NQ):
                    tq = t0 - QDELAY[q]
                    for w in range(WARPS):
                        for lane in range(32):
                            tid = w * 32 + lane
                            i = b * BLOCK + tid
                            if i < count and t0 < L[tid] + PILOT_DMAX and tq >= 0 and tq < L[tid]:
                                v[lane] = o[tid * PILOT_NQ + q]
                                if perpol != NULL:
                                    perpol[(i * PILOT_NQ + q) * T + tq] = v[lane]
                            else:
                                v[lane] = 0.0
                        off = 16
                        while off > 0:
                            for lane in range(off):
                                v[lane] = v[lane] + v[lane + off]
                            off >>= 1
                        ws[w] = v[0]
                    if tq >= 0 and tq < T:
                        acc = 0.0
                        for w in range(WARPS):
                            acc = acc + ws[w]
                        part[(b * PILOT_NQ + q) * T + tq] = acc
            for tid in range(BLOCK):
                i = b * BLOCK + tid
                if i < count and st[tid].err != 0:
                    errinfo[0] += 1
                    errinfo[1] |= st[tid].err
                    if errinfo[2] < 0 or n0 + i < errinfo[2]:
                        errinfo[2] = n0 + i
                        errinfo[3] = st[tid].err_cell
        for k in range(PILOT_NQ * T):
            acc = 0.0
            for b in range(nblocks):
                acc = acc + part[b * PILOT_NQ * T + k]
            totals[k] += acc
    free(st); free(L); free(o); free(part)
    return nblocks
