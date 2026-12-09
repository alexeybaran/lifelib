# cython: language_level=3
# Declarations of kbook.pyx (N1): the simple policy's book as kernel-owned state, for modelx
# Cells compiled by modelx-cython with ``native_kernels: ['nkern.kbook']``.  Every entry is a
# module-level cpdef function taking the book object and C numbers only.
from almcore.marketlib.context cimport MarketContext
from nkern.nstep cimport NBook

ctypedef double (*ddot_t)(long long n, const double *x, long long incx, const double *y,
                          long long incy) noexcept nogil

cdef struct Slot:
    int book
    int row
    int nleg
    double *pv
    double *pvc
    double *pvd
    unsigned char *has
    double *lv          # [nleg * (T + 1)]
    double *R           # [nleg * T] receipts per unit of each leg by month


cdef class PathTab:
    # what every run on one path shares: instruments, contexts, the per-path value table
    cdef readonly int T, C, NS, REP, G, ND, nopen, nbooks, nleg0
    cdef readonly double fx_cost
    cdef readonly object books          # list of NBook: 0 the opening book, 1 + j decision j's pool
    cdef readonly object ctxs           # list of MarketContext, month t at t + 1 (t = -1 .. T - 1)
    cdef readonly object keep           # arrays kept alive (dict)
    cdef long long[::1] roff            # [nbooks + 1] first global row of each book
    cdef long long[::1] loff            # [nbooks + 1] first global leg of each book
    cdef long long[::1] cls             # [rows] rating class (fixedprop2.attrs)
    cdef double[::1] hs                 # [rows] half-spread
    cdef long long[::1] lp              # [rows] last payment date (serial day)
    cdef unsigned char[::1] cashi       # [rows] cash instrument (no derivative leg)
    cdef long long[::1] dc              # [rows] CSA currency of the derivative legs, -1 none
    cdef unsigned char[::1] lder        # [legs] derivative leg
    cdef long long[::1] rs_lo           # [legs + 1] sparse receipts of pool legs: offsets
    cdef int[::1] rs_m                  # months
    cdef double[::1] rs_v               # amounts per unit
    cdef long long[::1] slot_of         # [rows] slot of a pool row, -1 none (opening: slot = row)
    cdef int[::1] dmon                  # [ND] decision months
    cdef int[::1] dec_of                # [T] decision index of month t, -1
    cdef int[::1] date                  # [T + 1] context date of month t at t + 1
    cdef long long[::1] cand_lo         # [ND + 1] offsets into cand
    cdef long long[::1] cand            # eligible cash candidates of decision j (pool rows)
    cdef double[::1] fxv                # [(T + 1) * C] fx of month t at (t + 1) * C
    cdef long long[::1] csa_ccy         # [NS]
    cdef double[::1] wopen              # [nopen] opening weights
    cdef double[::1] o_pv, o_pvc, o_pvd, o_lv   # opening book table [(T + 1) * nopen], lv [(T + 1) * nleg0]
    cdef unsigned char[::1] o_has
    cdef long long[::1] cur             # [legs] cursor past paid flows (F10), per leg
    cdef int[::1] curd                  # [legs] date of the cursor
    cdef Slot *slots
    cdef readonly int nslots
    cdef int cap
    cdef readonly long long n_valued    # rows valued (table misses)


cdef class KBook:
    # one run's book (kernel-owned state): cohorts, units by month, the month's results
    cdef readonly PathTab tb
    cdef readonly int T, C, NS, G, ND, MC
    cdef int ncoh
    cdef int *c_id
    cdef int *c_book
    cdef int *c_n
    cdef int *c_born                    # decision month of a new cohort, -1 opening, -2 none
    cdef int **c_rows
    cdef int **c_slots
    cdef double **c_u                   # [(T + 1) * n]: units after month t at row t + 1
    cdef double ***c_dq                 # [T] -> [n] trade of month t, NULL none
    cdef double **c_new                 # new units of a decision's cohort
    cdef int *ordv                      # [(T + 1) * MC] cohort order (dict order) after month t
    cdef int *ordn
    cdef double *rec, *mtm_pre, *mtm_post, *tcs, *mv, *vpre, *fs, *cost, *xg, *fg, *wq
    cdef int *kind                      # 0 none, 1 decision, 2 funding
    cdef int *ndq                       # dq entries (cohorts) of month t
    cdef int *dqord                     # [T * MC] dq keys in order
    cdef int *newg                      # [T * G] candidate chosen per class, -1
    cdef int *moved                     # apply ran in month t
    cdef double *mtm0
    cdef double w[16]
    cdef double tau[16]
    cdef int w_month
    cdef double *s1
    cdef double *s2
    cdef double *s3
    cdef double *s4
    cdef int *si
    cdef readonly double open_scale


cpdef int k_open(KBook bk, double target, double cash0) noexcept
cpdef double k_mtm_open(KBook bk, int n) noexcept
cpdef int k_pre(KBook bk, int t) noexcept
cpdef double k_rec(KBook bk, int t, int k) noexcept
cpdef double k_mtm_pre(KBook bk, int t, int n) noexcept
cpdef double k_vpre(KBook bk, int t, double start) noexcept
cpdef double k_decide(KBook bk, int t, double L, double F, double fxc) noexcept
cpdef double k_fund(KBook bk, int t, double need, double fx_cost) noexcept
cpdef double k_tc(KBook bk, int t, int k) noexcept
cpdef int k_close(KBook bk, int t) noexcept
cpdef double k_mtm_post(KBook bk, int t, int n) noexcept
cpdef double k_mv(KBook bk, int t) noexcept
cpdef double dot2(double a0, double a1, double b0, double b1) noexcept
cpdef int k_kind(KBook bk, int t) noexcept
cpdef double k_s(KBook bk, int t) noexcept
cpdef double k_cost(KBook bk, int t) noexcept
cpdef double k_x(KBook bk, int t, int g) noexcept
cpdef double k_f(KBook bk, int t, int g) noexcept
cpdef double k_units(KBook bk, long long i, int t) noexcept
cpdef double k_value_i(KBook bk, long long i, int t) noexcept
cpdef double k_trade_i(KBook bk, long long i, int t) noexcept
cpdef double k_class_value(KBook bk, int g, int t) noexcept
cpdef double k_sold(KBook bk, int t) noexcept
cpdef int k_ncoh(KBook bk, int t) noexcept
# per-instrument table reads (form C): book b, row p, month t
cpdef double t_pv(PathTab tb, int b, long long p, int t) noexcept
cpdef double t_pvc(PathTab tb, int b, long long p, int t) noexcept
cpdef double t_pvd(PathTab tb, int b, long long p, int t) noexcept
cpdef double t_lv(PathTab tb, int b, long long p, int k, int t) noexcept
cpdef double t_R(PathTab tb, int b, long long p, int k, int t) noexcept
