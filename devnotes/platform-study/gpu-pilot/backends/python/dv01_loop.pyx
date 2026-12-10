# cython: language_level=3, boundscheck=False, wraparound=False, initializedcheck=False, cdivision=True
"""CPU loop form of a nested model (BACKEND-SPEC 10; DV01): per policy, the policy level's months, then each
valuation item from the policy's captured quantities.

W workers = OpenMP threads (prange, schedule dynamic, one task per iteration); a task is `task` consecutive
policies. Each worker keeps its base items' net_cf totals [close][month] in float64 (added in worker order by
the caller); the liability_pv of every (policy, close, curve) is written to lp[N][C][K], and the report's
index-order sums are taken from it (book_sums), so dv01 does not depend on W.
"""
from cython.parallel cimport prange, parallel, threadid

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
    double v_kf_mkt_price(const v_Book* B, i64 nd, v_State* s, i64 t, i64 as_of, i64 sh, i64 mat)
    const int PILOT_NQ
    const int PILOT_DMAX
    const int PILOT_T
    const int V_PILOT_NQ
    const int V_PILOT_DMAX
    const int V_PILOT_T
    const int V_Q_NET_CF
    const int V_Q_PV_ACC

NQ = PILOT_NQ
VT = V_PILOT_T
TOP_T = PILOT_T
DEF MAXC = 8
DEF MAXQ = 16


cdef inline void note_err(i64* errs, i64 n, i64 e, i64 cell, i64 level) noexcept nogil:
    errs[0] += 1
    errs[1] |= e
    if errs[2] < 0 or n < errs[2]:
        errs[2] = n
        errs[3] = cell
        errs[4] = level


cdef void do_range(const Book* B, const v_Book* VB, i64 P, i64 rowmod, i64 n0, i64 n1, const i64* closes, int C,
                   const i64* curves, int K, double* lp, double* cf, i64* errs, i64* maxL) noexcept nogil:
    cdef State s
    cdef v_State v
    cdef double o[256]
    cdef double cap[MAXC * MAXQ]
    cdef i64 n, nd, L, Lv, t0, cm, m, T0
    cdef int ci, kk, q
    cdef double pv
    for n in range(n0, n1):
        nd = n % rowmod
        # 1. the policy level, months 0 .. L-1; the quantities at each close's import month m + 1
        for q in range(MAXC * MAXQ):
            cap[q] = 0.0
        L = PolInit(B, nd, &s, PILOT_T)
        for t0 in range(L + PILOT_DMAX):
            Month(B, nd, &s, t0, o)
            for ci in range(C):
                if closes[ci] + 1 == t0:
                    for q in range(PILOT_NQ):
                        cap[ci * MAXQ + q] = o[q]
        if s.err != 0:
            note_err(errs, n, s.err, s.err_cell, -1)
        # 2-3. each close, each curve (base first): one valuation item
        for ci in range(C):
            m = closes[ci]
            for kk in range(K):
                v_SetItem(&v, m, curves[kk], &cap[ci * MAXQ])
                Lv = v_PolInit(VB, nd, &v, V_PILOT_T)
                T0 = v.T0
                pv = 0.0
                for t0 in range(T0, Lv + V_PILOT_DMAX):
                    v_Month(VB, nd, &v, t0, o)
                    if t0 < Lv:
                        if kk == 0:
                            cf[ci * V_PILOT_T + t0] += o[V_Q_NET_CF]
                        if t0 == Lv - 1:
                            pv = o[V_Q_PV_ACC]
                lp[(n * C + ci) * K + kk] = -pv
                if v.err != 0:
                    note_err(errs, n, v.err, v.err_cell, ci * K + kk)
                if Lv > maxL[0]:
                    maxL[0] = Lv


def run_book(size_t book_addr, size_t vbook_addr, i64 P, i64 rowmod, i64 N, int W, i64[::1] closes,
             i64[::1] curves, double[::1] lp, double[:, :, ::1] cf, i64[:, ::1] errs, i64[::1] maxL):
    """Policies 0..N-1, data row n mod rowmod. lp: float64 [N*C*K]; cf: [W][C][VT] zeroed; errs: [W][5]
    (count, flags, first policy, its cell, its item or -1 for the policy level); maxL: [W] (largest horizon)."""
    cdef const Book* B = <const Book*> book_addr
    cdef const v_Book* VB = <const v_Book*> vbook_addr
    cdef int C = closes.shape[0], K = curves.shape[0]
    cdef i64 task = (N + 8 * W - 1) // (8 * W)
    if task > 4096:
        task = 4096
    cdef i64 ntasks = (N + task - 1) // task
    cdef i64 k, a, b
    cdef int w
    assert C <= MAXC and PILOT_NQ <= MAXQ and V_PILOT_NQ <= 256
    if W == 1:
        with nogil:
            do_range(B, VB, P, rowmod, 0, N, &closes[0], C, &curves[0], K, &lp[0], &cf[0, 0, 0], &errs[0, 0],
                     &maxL[0])
        return task
    with nogil, parallel(num_threads=W):
        for k in prange(ntasks, schedule='dynamic', chunksize=1):
            w = threadid()
            a = k * task
            b = a + task
            if b > N:
                b = N
            do_range(B, VB, P, rowmod, a, b, &closes[0], C, &curves[0], K, &lp[0], &cf[w, 0, 0], &errs[w, 0],
                     &maxL[w])
    return task


def book_sums(double[:, :, ::1] lp, double[:, ::1] out):
    """out[c][k] = sum over policies in index order of lp[n][c][k], one accumulator from 0.0 each."""
    cdef i64 N = lp.shape[0], n
    cdef int C = lp.shape[1], K = lp.shape[2], c, k
    cdef double acc
    with nogil:
        for c in range(C):
            for k in range(K):
                acc = 0.0
                for n in range(N):
                    acc = acc + lp[n, c, k]
                out[c, k] = acc


def mkt_price(size_t vbook_addr, i64 as_of, i64 sh, i64 mat):
    """The valuation level's keyed function mkt_price, in this build's precision, as float64."""
    cdef v_State v
    v.err = 0
    v.err_cell = 0
    v.L = 0
    v.T0 = 0
    return v_kf_mkt_price(<const v_Book*> vbook_addr, 0, &v, 0, as_of, sh, mat)
