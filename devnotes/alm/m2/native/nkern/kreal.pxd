# cython: language_level=3
# Declarations of kreal.pyx (W1): the kernel-held book on the real state of the step (cohort
# registry that grows and merges, any number of currencies and netting sets, haircuts with
# holding-period clocks, encumbrance, trade FX, Milestone I's funding sale pro rata and by
# priority over lots), for modelx Cells compiled with ``native_kernels: ['nkern.kreal']``.
# Every entry is a module-level cpdef function taking the book object and C numbers only.
from almcore.marketlib.context cimport MarketContext
from nkern.nstep cimport NBook

ctypedef double (*ddot_t)(long long n, const double *x, long long incx, const double *y,
                          long long incy) noexcept nogil
ctypedef double (*dfday_t)(void *self, int c, int day, int skip_dispatch) noexcept nogil
ctypedef double (*df_t)(void *self, int c, double tau, int skip_dispatch) noexcept nogil

cdef struct Scr:
    double *m
    long long *used
    long long nused

cdef struct BkC:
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

# W15: the curve data of a market built from plain arrays (``NMarket``): shared by every node
cdef struct NInfo:
    const double *grid
    int G
    int interp
    const int *kind
    const int *base
    const int *scomp
    const int *sfreq

cdef struct CxC:
    void *obj           # a MarketContext (NULL: the node's curves are nz under ni, W15)
    const double *nz    # W15: zero rates [roles, grid] of the node (NMarket)
    const NInfo *ni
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

# one source book: a book whose rows are valued (the opening book or a Position cohort, and
# every cohort bought); merged cohorts are rows of these
cdef struct Src:
    BkC bk
    int npkg
    int nleg
    int m0              # first month valued (-1: the opening)
    long long nt        # months in the table (T - m0)
    int rmaj            # 1: row-major table (W0: the simple policy's pools)
    long long roff      # first global row
    long long loff      # first global leg
    double *pv          # [(T - m0) * npkg] per-unit values at month t: index _ix(S, t - m0, p)
    double *pvc
    double *pvd
    unsigned char *has
    double *lv          # [(T - m0) * nleg]
    const long long *rlo  # [nleg + 1] receipts per unit of leg: nonzero months of leg l at
    const int *rm         #   rm[rlo[l] .. rlo[l + 1]] (ascending), values rv
    const double *rv
    # W0, an opening source (month-major, m0 = -1), lists built once per path (build_lists):
    # receipts of month t in row then entry order (rc_lo[t] .. rc_lo[t + 1]: row, entry, value
    # per unit of leg), the rows with a netting set (ascending), the rows maturing at month t
    # (the first t with lp <= date[t + 1]: mt_lo[t] .. mt_lo[t + 1], ascending)
    int lists
    long long *rc_lo
    int *rc_p
    int *rc_e
    double *rc_v
    int *dn_p
    long long ndn
    long long *mt_lo
    int *mt_p
    # W15: the rows with a derivative leg (ascending; trade_cash's derivative branch), and per
    # table month 1 once every row of the source is valued (k_pre / k_close then skip the check)
    int *dr_p
    long long ndr
    unsigned char *full

cdef struct Coh:
    long long id
    int n
    int born            # month created (-1 the opening)
    int hasder          # a derivative leg among the cohort's legs (trade_cash's branch)
    int *g              # [n] global rows
    double **u          # [T + 1] units after month t at t + 1 (NULL: not held)
    double **e          # [T + 1] encumbered units after month t (NULL: none)
    int ws              # W0: the whole opening source s (rows roff .. roff + npkg - 1 in
                        #   order, lists built) -- the table's rows read in place; -1 otherwise
    int vd_t            # W0: u @ pv of month vd_t on the units vd_u (k_vpre's term), reused
    double *vd_u        #   by k_close's closing value when the units are unchanged
    double vd
    int nz_t            # W15: the rows held (units != 0) of the units nz_u at month nz_t (k_pre's
    double *nz_u        #   count of instrument-months; kept by k_close, which computes it)
    long long nz


cdef class NMarket:
    cdef readonly int N, R, G, K, rep, rep_curve, interp, memo_days, fix_base, fix_cols
    cdef readonly object keep
    cdef NInfo ni
    cdef const double *z
    cdef const double *fxa
    cdef const int *date
    cdef const int *spot
    cdef const int *disc_of
    cdef const double *fix
    cdef long long fix_s0
    cdef double *fxq
    cdef int has_fxq
    cdef void cxc(self, CxC *c, int i) noexcept


cdef double ndf(const NInfo *ni, const double *z, int c, double tau) noexcept nogil


cdef class WTab:
    cdef readonly int T, C, NS, REP, v0, nsrc, nrow, nleg
    cdef readonly object books, ctxs, keep, market
    cdef Src *src
    cdef CxC *cx
    cdef int *rsrc                      # [rows] source of a global row
    cdef const long long[::1] lp, liq, dtype, pkccy, net, dc, hprec, hpsal, org0, org1, cls
    cdef const double[::1] hs0
    cdef const unsigned char[::1] hasderp, lder
    cdef const double[::1] fxv, fxt
    cdef const int[::1] date
    cdef long long[::1] cur
    cdef int[::1] curd
    cdef long long[::1] rcur            # [legs] receipts cursor and its month
    cdef int[::1] rcurt
    # haircuts
    cdef readonly int hc_on, hc_run, hc_lo, hc_hi, hc_G
    cdef long long hc_pre
    cdef const double[::1] htab
    # funding, merging
    cdef readonly int sale_mode, m_on, m_at_dec, m_thr
    cdef readonly double fx_cost, swap_bp, xccy_bp
    # tape
    cdef const int[::1] tp_kind, isdec
    cdef const long long[::1] tp_slo, tp_sc, tp_sr, tp_flo, tp_ff, tp_ft, tp_nlo, tp_nid, tp_ulo
    cdef const int[::1] tp_nsrc
    cdef const double[::1] tp_sd, tp_cost, tp_fa, tp_fr, tp_fcr, tp_u
    # opening
    cdef readonly int op_kind
    cdef const double[::1] wopen, op_u, op_e, op_cash
    cdef const long long[::1] op_id, op_ulo
    cdef const int[::1] op_src, op_hase
    # W0: the simple policy deciding natively (fixed proportions, fixedprop2) and its pro-rata
    # funding (fund mode 2); decision j at month dmon[j] buys from the struck pool, source
    # dsrc[j], candidates cand[cand_lo[j] .. cand_lo[j + 1]] (rows of the pool)
    cdef readonly int fmode, nd
    cdef readonly int fast_hold         # f8's fast hold: no trade, no maturity -> the order kept
    cdef readonly int ms_inputs         # Milestone I's funding inputs given (fxt, dtype, hs0)
    cdef const int[::1] dec_of, dsrc
    cdef const long long[::1] cand_lo, cand, fcls
    cdef const double[::1] fhs
    cdef const unsigned char[::1] cashi
    cdef int *o_mat                     # opening source: maturity month of each row (fill)
    cdef readonly int filled            # months of the opening source valued ahead (fill_open)
    cdef readonly double fill_s
    cdef Scr sc
    cdef int sc_t
    cdef long long memo_n
    cdef readonly long long n_valued
    cdef readonly long long n_copied    # W15: row-months copied from a base table (fill_open)
    cdef readonly long long n_conv      #   and converted from its leg values (FX changed only)
    cdef readonly double t_val          # seconds spent valuing rows (table fills)


cdef class WBook:
    cdef readonly WTab tb
    cdef readonly int T, C, NS
    cdef readonly double owner
    cdef readonly long long owner_p     # the item's path key (owner: its run key)
    cdef readonly int opened, last
    cdef Coh *coh
    cdef int ncoh, capc
    cdef int *reg_lo                    # [T + 1] registry size before month t's trades
    cdef int *ordv                      # cohort order after month t: ordv[ord_lo[t+1] ...]
    cdef long long nord, capord
    cdef long long *ord_lo
    cdef int *ord_n
    cdef int *tr_ci                     # month t's trades: cohorts (dq dict order)
    cdef double **tr_dq
    cdef unsigned char *tr_new
    cdef long long ntr, captr
    cdef long long *tr_lo
    cdef int *tr_n
    cdef double **blk                   # every allocation (freed with the book)
    cdef long long nblk, capblk
    cdef double *rec, *lost, *mtm_pre, *vpre, *tcs, *conv, *hl, *mtm_post, *mv, *raised, *fcost
    cdef int *kind
    cdef double *mtm0
    cdef double vopen_mv
    cdef double *s1, *s2, *s3, *s4
    cdef long long ns
    cdef int *fidx
    cdef readonly long long held_months  # instrument-months held (rows with units != 0, t - 1)
    cdef double cash0
    cdef long long nblk_bytes
    cdef int pre_t, plan_t               # last month through k_pre, through its plan
    # W0: the simple policy's decision (fixed proportions), its target shares and tenors fixed
    # at the first decision; the decision's net purchase by class
    cdef double w[16]
    cdef double tau[16]
    cdef int w_month
    cdef double *xg                      # [T * 16]
    cdef double tm[4]                    # seconds by part, valuation excluded: 0 receipts and
                                         # margin (k_pre, k_vpre), 1 decisions and funding
                                         # (k_plan, k_fund, k_none), 2 book update (k_close)


cpdef double fma3(double x, double y, double s) noexcept
cpdef int k_open(WBook bk, long long path, double key, double target, double cash0) except -1
cpdef int k_open_from(WBook bk, long long path, double key, WBook src, int v, double lam) except -1
cpdef double k_mtm_open(WBook bk, long long path, double key, int n) except? -1
cpdef double k_mv_open(WBook bk, long long path, double key) except? -1
cpdef double k_cash_open(WBook bk, long long path, double key, int k) except? -1
cpdef int k_pre(WBook bk, long long path, double key, int t) except -1
cpdef double k_rec(WBook bk, long long path, double key, int t, int k) except? -1
cpdef double k_lost(WBook bk, long long path, double key, int t, int k) except? -1
cpdef double k_mtm_pre(WBook bk, long long path, double key, int t, int n) except? -1
cpdef double k_vpre(WBook bk, long long path, double key, int t, double start) except? -1
cpdef int k_plan(WBook bk, long long path, double key, int t) except -1
cpdef double k_fund(WBook bk, long long path, double key, int t, double need) except? -1
cpdef int k_decide(WBook bk, long long path, double key, int t, double L, double F) except -1
cpdef double k_x(WBook bk, long long path, double key, int t, int g) except? -1
cpdef double k_raised(WBook bk, long long path, double key, int t) except? -1
cpdef int k_none(WBook bk, long long path, double key, int t) except -1
cpdef double k_tc(WBook bk, long long path, double key, int t, int k) except? -1
cpdef double k_conv(WBook bk, long long path, double key, int t, int k) except? -1
cpdef double k_hl(WBook bk, long long path, double key, int t, int k) except? -1
cpdef int k_close(WBook bk, long long path, double key, int t) except -1
cpdef double k_mtm_post(WBook bk, long long path, double key, int t, int n) except? -1
cpdef double k_mv(WBook bk, long long path, double key, int t) except? -1
cpdef int k_kind(WBook bk, long long path, double key, int t) except -1
cpdef double k_fcost(WBook bk, long long path, double key, int t) except? -1
cpdef int k_ncoh(WBook bk, long long path, double key, int t) except -1
cpdef long long k_nrows(WBook bk, long long path, double key, int t) except -1
cpdef long long k_nheld(WBook bk, long long path, double key, int t) except -1
cpdef double k_class_value(WBook bk, long long path, double key, int t, int g) except? -1
cpdef double k_ccy_value(WBook bk, long long path, double key, int t, int k) except? -1
cpdef double k_enc_value(WBook bk, long long path, double key, int t) except? -1
cpdef double k_sold(WBook bk, long long path, double key, int t) except? -1
cpdef long long k_coh_id(WBook bk, long long path, double key, int t, int j) except? -1
cpdef int k_coh_n(WBook bk, long long path, double key, int t, int j) except -1
cpdef double k_units(WBook bk, long long path, double key, int t, int j, int r) except? -1
cpdef double k_value_i(WBook bk, long long path, double key, int t, int j, int r) except? -1
