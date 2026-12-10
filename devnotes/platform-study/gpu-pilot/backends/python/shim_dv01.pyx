# cython: language_level=3, boundscheck=False, wraparound=False, initializedcheck=False, cdivision=True
"""CPU check of the nested GPU form (kernel_dv01.cuh): the kernels' per-thread code (the same generated model.h),
driven in the device's order: dv01_policy per policy; dv01_item per block of 128 threads (one item, 128 consecutive
policies, item-major), the block stepping through the months together, the warp tree (lane l += lane l + o,
o = 16, 8, 4, 2, 1) and the warps in order into one float64 partial per block (and per month for the base items);
dv01_reduce adds an item's blocks in block order."""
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
    ctypedef struct v_Book:
        pass
    ctypedef struct v_State:
        i64 err
        i64 err_cell
        i64 L
        i64 T0
    i64 PolInit(const Book* B, i64 nd, State* s, i64 T)
    void Month(const Book* B, i64 nd, State* s, i64 t0, double* o)
    i64 v_PolInit(const v_Book* B, i64 nd, v_State* s, i64 T)
    void v_Month(const v_Book* B, i64 nd, v_State* s, i64 t0, double* o)
    void v_SetItem(v_State* s, i64 p0, i64 p1, const double* q)
    const int PILOT_NQ
    const int PILOT_DMAX
    const int PILOT_T
    const int V_PILOT_NQ
    const int V_PILOT_DMAX
    const int V_PILOT_T
    const int V_Q_NET_CF
    const int V_Q_PV_ACC

DEF BLOCK = 128
DEF WARPS = 4


cdef double block_sum(double* x) noexcept nogil:
    """128 lane values -> the warp tree per warp, then the warps in order."""
    cdef double v[32]
    cdef double acc = 0.0
    cdef int w, lane, off
    for w in range(WARPS):
        for lane in range(32):
            v[lane] = x[w * 32 + lane]
        off = 16
        while off > 0:
            for lane in range(off):
                v[lane] = v[lane] + v[lane + off]
            off >>= 1
        acc = acc + v[0]
    return acc


cdef inline void note(i64* errinfo, i64 n, i64 e, i64 cell, i64 item) noexcept nogil:
    errinfo[0] += 1
    errinfo[1] |= e
    if errinfo[2] < 0 or n < errinfo[2]:
        errinfo[2] = n
    if cell:
        errinfo[3] = cell
    errinfo[4] = item


def run_chunk(size_t book_addr, size_t vbook_addr, i64 rowmod, i64 n0, i64 count, i64[::1] closes, i64[::1] curves,
              double[::1] lp, double[::1] lptot, double[:, ::1] cftot, i64[::1] maxL, i64[::1] errinfo):
    """Policies n0 .. n0+count-1. lp [count*C*K] (this chunk's); lptot [C*K] (+=); cftot [C][VT] (+=);
    maxL [1]; errinfo [5]. Returns the number of item blocks."""
    cdef const Book* B = <const Book*> book_addr
    cdef const v_Book* VB = <const v_Book*> vbook_addr
    cdef int C = closes.shape[0], K = curves.shape[0], ci, kk, q, item, tid
    cdef i64 bpi = (count + BLOCK - 1) // BLOCK
    cdef i64 nitems = C * K
    cdef double* cap = <double*> malloc(count * C * PILOT_NQ * sizeof(double))
    cdef double* lppart = <double*> malloc(nitems * bpi * sizeof(double))
    cdef double* cfpart = <double*> malloc(C * bpi * V_PILOT_T * sizeof(double))
    cdef v_State* st = <v_State*> malloc(BLOCK * sizeof(v_State))
    cdef i64* L = <i64*> malloc(BLOCK * sizeof(i64))
    cdef double* o = <double*> malloc(BLOCK * 256 * sizeof(double))
    cdef double x[BLOCK]
    cdef double pv[BLOCK]
    cdef State s
    cdef double ot[256]
    cdef i64 i, n, nd, Lp, t0, b, blk, Lmax, Tb
    cdef double acc
    memset(cfpart, 0, C * bpi * V_PILOT_T * sizeof(double))
    with nogil:
        # 1. dv01_policy
        for i in range(count):
            n = n0 + i
            nd = n % rowmod
            for q in range(C * PILOT_NQ):
                cap[i * C * PILOT_NQ + q] = 0.0
            Lp = PolInit(B, nd, &s, PILOT_T)
            for t0 in range(Lp + PILOT_DMAX):
                Month(B, nd, &s, t0, ot)
                for ci in range(C):
                    if closes[ci] + 1 == t0:
                        for q in range(PILOT_NQ):
                            cap[(i * C + ci) * PILOT_NQ + q] = ot[q]
            if s.err:
                note(&errinfo[0], n, s.err, s.err_cell, -1)
        # 2. dv01_item: blocks in launch order (the device runs them in any order; each writes only its own partials)
        for blk in range(nitems * bpi):
            item = blk // bpi
            b = blk % bpi
            ci = item // K
            kk = item % K
            Lmax = 0
            for tid in range(BLOCK):
                i = b * BLOCK + tid
                L[tid] = 0
                pv[tid] = 0.0
                st[tid].err = 0
                st[tid].err_cell = 0
                st[tid].T0 = 0
                if i < count:
                    v_SetItem(&st[tid], closes[ci], curves[kk], &cap[(i * C + ci) * PILOT_NQ])
                    L[tid] = v_PolInit(VB, (n0 + i) % rowmod, &st[tid], V_PILOT_T)
                if L[tid] > Lmax:
                    Lmax = L[tid]
            Tb = closes[ci] + 1
            for t0 in range(Tb, Lmax + V_PILOT_DMAX):
                for tid in range(BLOCK):
                    i = b * BLOCK + tid
                    x[tid] = 0.0
                    if i < count and t0 >= st[tid].T0 and t0 < L[tid] + V_PILOT_DMAX:
                        v_Month(VB, (n0 + i) % rowmod, &st[tid], t0, &o[tid * 256])
                        if t0 == L[tid] - 1:
                            pv[tid] = o[tid * 256 + V_Q_PV_ACC]
                        if t0 < L[tid]:
                            x[tid] = o[tid * 256 + V_Q_NET_CF]
                if kk == 0 and t0 < V_PILOT_T:
                    cfpart[(ci * bpi + b) * V_PILOT_T + t0] = block_sum(x)
            for tid in range(BLOCK):
                i = b * BLOCK + tid
                x[tid] = 0.0
                if i < count:
                    lp[i * nitems + item] = -pv[tid]
                    x[tid] = -pv[tid]
                    if st[tid].err:
                        note(&errinfo[0], n0 + i, st[tid].err, st[tid].err_cell, item)
            lppart[item * bpi + b] = block_sum(x)
            if Lmax > maxL[0]:
                maxL[0] = Lmax
        # 3. dv01_reduce
        for item in range(nitems):
            acc = 0.0
            for b in range(bpi):
                acc = acc + lppart[item * bpi + b]
            lptot[item] += acc
        for ci in range(C):
            for t0 in range(V_PILOT_T):
                acc = 0.0
                for b in range(bpi):
                    acc = acc + cfpart[(ci * bpi + b) * V_PILOT_T + t0]
                cftot[ci, t0] += acc
    free(cap); free(lppart); free(cfpart); free(st); free(L); free(o)
    return nitems * bpi
