# cython: language_level=3
# Declarations of kbook.pyx (N1, N2): the simple policy's book as kernel-owned state, for modelx
# Cells compiled by modelx-cython with ``native_kernels: ['nkern.kbook']``.  Every entry is a
# module-level cpdef function taking the book object and C numbers only.
from almcore.marketlib.context cimport MarketContext
from nkern.nstep cimport NBook

ctypedef double (*ddot_t)(long long n, const double *x, long long incx, const double *y,
                          long long incy) noexcept nogil
# MarketContext.df_day's C body (its vtable slot), called without the GIL by the table fill
ctypedef double (*dfday_t)(void *self, int c, int day, int skip_dispatch) noexcept nogil
ctypedef double (*df_t)(void *self, int c, double tau, int skip_dispatch) noexcept nogil

cdef struct Scratch:
    double *m           # [n_curves * memo_days] a thread's memo of one month (0.0: not yet)
    long long *used     # entries set (cleared after the month)
    long long nused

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


# N2: the C view of a leg book (nlegkern.PBook / nstep.NBook arrays), of a market context and of
# the path table, so that the valuation can run without the GIL (parallel table fill)
cdef struct BookC:
    const long long *cf_lo
    const int *lg_ccy
    const int *lg_disc
    const int *lg_proj
    const int *lg_index
    const double *lg_zs
    const int *cf_kind
    const int *cf_date
    const double *cf_amount
    const double *cf_nominal
    const double *cf_accrual_period
    const double *cf_gearing
    const double *cf_spread
    const int *cf_fixing_date
    const int *cf_index_start
    const int *cf_index_end
    const double *cf_index_tau
    const long long *pk_lo
    const long long *pk_leg
    const double *pk_ratio
    const double *pk_cash_ratio
    const double *pk_deriv_ratio
    const int *lccy
    const long long *netting


cdef struct CtxC:
    void *obj           # the MarketContext (borrowed; PathTab.ctxs keeps it alive)
    int date
    int spot_day
    int rep
    int rep_curve
    int memo_days
    long long memo_stride
    double *memo
    const double *fxq
    const char *fix
    long long fix_s0
    long long fix_s1
    int fix_base
    int fix_n


cdef struct TabC:
    int T
    int nopen
    int nleg0
    BookC *bk
    CtxC *cx
    const long long *loff
    double *o_pv
    double *o_pvc
    double *o_pvd
    double *o_lv
    unsigned char *o_has
    Slot *slots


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
    # N2: shared by every run on the path (amount-independent), built once at construction
    cdef TabC tc
    cdef BookC *bkc
    cdef CtxC *cxc
    cdef int *o_mat                     # [nopen] month at whose close the row matures (T: never)
    cdef long long *mat_lo              # [T + 1] opening rows maturing at month t: mat_r[mat_lo[t]..]
    cdef int *mat_r
    cdef long long *rcp_lo              # [T + 1] opening book receipts of month t, nonzero only:
    cdef int *rcp_r                     #   row, package entry, amount per unit (row order)
    cdef long long *rcp_e
    cdef double *rcp_v
    cdef int *dnet_r                    # opening rows with a netting set (ascending)
    cdef int n_dnet
    cdef int *dleg_r                    # opening rows with a derivative leg (ascending)
    cdef int n_dleg
    cdef unsigned char *o_full          # [T + 1] every opening row that can be held is valued
    cdef readonly int filled            # fill_open ran (months with o_full set)
    cdef long long memo_n               # n_curves * memo_days (scratch memo size)
    cdef Scratch lazy_sc                # the lazy path's memo (runs, with the GIL): month lazy_t
    cdef int lazy_t
    cdef readonly double fill_s         # its wall time inside the kernel


cdef class KBook:
    # one run's book (kernel-owned state): cohorts, units by month, the month's results
    cdef readonly PathTab tb
    cdef readonly int T, C, NS, G, ND, MC
    cdef readonly double owner          # N2: the key of the item the book belongs to
    cdef readonly int opened            # N2: k_open has run
    cdef int ncoh
    cdef int *c_id
    cdef int *c_book
    cdef int *c_n
    cdef int *c_born                    # decision month of a new cohort, -1 opening, -2 none
    cdef int **c_rows
    cdef int **c_slots
    cdef double **c_u                   # [(T + 1) * n]: storage of units after month t at row t + 1
    cdef double ***c_row                # N2: [T + 1] units after month t (a month without a
                                        # change of the cohort points at the month before's row)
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


cpdef int k_open(KBook bk, double key, double target, double cash0) except -1
cpdef double k_mtm_open(KBook bk, double key, int n) except? -1
cpdef int k_pre(KBook bk, double key, int t) except -1
cpdef double k_rec(KBook bk, double key, int t, int k) except? -1
cpdef double k_mtm_pre(KBook bk, double key, int t, int n) except? -1
cpdef double k_vpre(KBook bk, double key, int t, double start) except? -1
cpdef double k_decide(KBook bk, double key, int t, double L, double F, double fxc) except? -1
cpdef double k_fund(KBook bk, double key, int t, double need, double fx_cost) except? -1
cpdef double k_tc(KBook bk, double key, int t, int k) except? -1
cpdef int k_close(KBook bk, double key, int t) except -1
cpdef double k_mtm_post(KBook bk, double key, int t, int n) except? -1
cpdef double k_mv(KBook bk, double key, int t) except? -1
cpdef double dot2(double a0, double a1, double b0, double b1) noexcept
cpdef int k_kind(KBook bk, double key, int t) except -1
cpdef double k_s(KBook bk, double key, int t) except? -1
cpdef double k_cost(KBook bk, double key, int t) except? -1
cpdef double k_x(KBook bk, double key, int t, int g) except? -1
cpdef double k_f(KBook bk, double key, int t, int g) except? -1
cpdef double k_units(KBook bk, double key, long long i, int t) except? -1
cpdef double k_value_i(KBook bk, double key, long long i, int t) except? -1
cpdef double k_trade_i(KBook bk, double key, long long i, int t) except? -1
cpdef double k_class_value(KBook bk, double key, int g, int t) except? -1
cpdef double k_sold(KBook bk, double key, int t) except? -1
cpdef int k_ncoh(KBook bk, double key, int t) except -1
# per-instrument table reads (form C): book b, row p, month t
cpdef double t_pv(PathTab tb, int b, long long p, int t) noexcept
cpdef double t_pvc(PathTab tb, int b, long long p, int t) noexcept
cpdef double t_pvd(PathTab tb, int b, long long p, int t) noexcept
cpdef double t_lv(PathTab tb, int b, long long p, int k, int t) noexcept
cpdef double t_R(PathTab tb, int b, long long p, int k, int t) noexcept
