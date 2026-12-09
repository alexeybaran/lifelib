# cython: language_level=3
# Declarations of kbookb.pyx (W6): form K's book under numerical contract (b).  Every entry is a
# module-level cpdef function taking the book object and C numbers only (native calls from
# compiled modelx Cells, ``native_kernels: ['nkern.kbookb']``).  The per-path table is
# ``nkern.kbook.PathTab`` (N2), shared with form C.
from nkern.kbook cimport PathTab

cdef class KBookB:
    cdef readonly PathTab tb
    cdef readonly int T, C, NS, G, ND, MC, nopen
    cdef readonly double owner          # the key of the item the book belongs to
    cdef readonly int opened
    cdef long long[::1] oal_lo          # [T + 2] opening rows held after month t: oal[oal_lo[t + 1] ..]
    cdef long long[::1] oal
    cdef int *c_n                       # rows of cohort ci (0 opening; 1 + j decision j's new issues)
    cdef int *c_born                    # decision month of cohort ci, -1 opening, -2 none
    cdef int **c_rows                   # pool (book) row of each cohort row
    cdef int **c_cls                    # class of a new-issue row
    cdef int **c_slots                  # PathTab slot of each row
    cdef double **c_u                   # [(T + 1) * n] storage of units after month t (row t + 1)
    cdef double ***c_row                # [T + 1] units after month t (shared when unchanged)
    cdef double ***c_dq                 # [T] -> [n] trade of month t (NULL: none)
    cdef double **c_new                 # new units of a decision's cohort
    cdef int *ordv                      # [(T + 1) * MC] cohorts held after month t, ascending
    cdef int *ordn
    cdef double *rec, *mtm_pre, *mtm_post, *tcs, *mv, *vs, *fs, *cost, *xg, *fg
    cdef int *kind                      # 0 none, 1 decision, 2 funding
    cdef int *moved
    cdef double *mtm0
    cdef double w[16]
    cdef double tau[16]
    cdef int w_month
    cdef readonly double open_scale
    cdef readonly double wpv
    # timing build only (TIMING = 1): nanoseconds by part
    cdef readonly double ns_pre, ns_dec, ns_dec_tc, ns_fund, ns_fund_tc, ns_close_units, ns_close_sums


cpdef int k_open(KBookB bk, double key, double target, double cash0) except -1
cpdef double k_mtm_open(KBookB bk, double key, int n) except? -1
cpdef int k_pre(KBookB bk, double key, int t) except -1
cpdef double k_rec(KBookB bk, double key, int t, int k) except? -1
cpdef double k_mtm_pre(KBookB bk, double key, int t, int n) except? -1
cpdef double k_vsum(KBookB bk, double key, int t) except? -1
cpdef double k_decide(KBookB bk, double key, int t, double L, double F, double fxc) except? -1
cpdef double k_fund(KBookB bk, double key, int t, double need, double fx_cost) except? -1
cpdef double k_tc(KBookB bk, double key, int t, int k) except? -1
cpdef int k_close(KBookB bk, double key, int t) except -1
cpdef double k_mtm_post(KBookB bk, double key, int t, int n) except? -1
cpdef double k_mv(KBookB bk, double key, int t) except? -1
cpdef int k_kind(KBookB bk, double key, int t) except -1
cpdef double k_s(KBookB bk, double key, int t) except? -1
cpdef double k_cost(KBookB bk, double key, int t) except? -1
cpdef double k_x(KBookB bk, double key, int t, int g) except? -1
cpdef double k_f(KBookB bk, double key, int t, int g) except? -1
cpdef int k_nbuy(KBookB bk, double key, int j) except -1
cpdef int k_qcls(KBookB bk, double key, int j, int r) except -1
cpdef long long k_qrow(KBookB bk, double key, int j, int r) except -1
cpdef double k_units(KBookB bk, double key, long long i, int t) except? -1
cpdef double k_value_i(KBookB bk, double key, long long i, int t) except? -1
cpdef double k_trade_i(KBookB bk, double key, long long i, int t) except? -1
cpdef double k_class_value(KBookB bk, double key, int g, int t) except? -1
cpdef double k_sold(KBookB bk, double key, int t) except? -1
cpdef int k_ncoh(KBookB bk, double key, int t) except -1
cpdef double clock_ns() noexcept
# per-instrument reads of the path's table (forms C and K+): book b, row p, month t
cpdef double t_pv(PathTab tb, int b, long long p, int t) except? -1
cpdef double t_pvc(PathTab tb, int b, long long p, int t) except? -1
cpdef double t_pvd(PathTab tb, int b, long long p, int t) except? -1
cpdef double t_lv(PathTab tb, int b, long long p, int k, int t) except? -1
cpdef double t_R(PathTab tb, int b, long long p, int k, int t) except? -1
cpdef int cnt_add(int part, double ns) noexcept
