# cython: boundscheck=False, wraparound=False, cdivision=True, initializedcheck=False
"""The leg kernel (X-INT): one kernel for every family that is a set of dated flows.

Consolidated from X-DERIV's ``legkern`` (families, sparse one-pass risk, package conversion)
and X-MKT's ``MarketContext`` (the market it reads).  Python-authored Cython (pure-Python
mode): runs as plain Python, compiles with cythonize.  Stateless functions over immutable
prepared books; the caller allocates the outputs.

Book layout (CSR by leg, per unit of notional, signed: cash received > 0; field names follow
BondPortfolio's ``Legs`` where the concept is the same):

* leg l: flows ``cf_lo[l]..cf_lo[l+1]``; ``lg_ccy`` currency; ``lg_disc`` discount curve
  role (currency x CSA, or a credit spread role over one); ``lg_proj`` projection role (-1:
  no floating flows); ``lg_index`` row of the fixing table; ``lg_zs`` instrument z-spread
  (continuous, Act/365F) on top of ``lg_disc``.
* flow q: ``cf_kind`` FIXED (``cf_amount`` is the amount) or FLOAT (amount =
  (gearing * F + spread) * accrual * nominal, F the fixing of ``cf_fixing_date`` for the
  index period ``cf_index_start``..``cf_index_end`` with index year fraction
  ``cf_index_tau``); ``cf_date`` payment date serial; ``cf_month`` the model month that
  contains it (node u < date <= node u + 1).

Market: a ``marketlib.MarketContext`` (one node of a path, one shock).  Discount factors
come from its per-day memo (``df_day``: tau = days / 365); a fixing dated on or before the
context date is read from its (cut) fixing table, a later one is forecast on the projection
curve.  Flows paid on or before the context date are excluded.

Shocks (``Shocks``): the analytic subset of marketlib's shocks -- key rate and parallel
(continuous zero-rate bumps, per currency or all), basis (curves with csa != ccy), spread
(credit spread roles by bucket), FX (relative bump of the quote; package level).  Risk is
value(shocked) - value(base) in the same pass, with expm1.  Shocks outside this subset are
valued on shocked contexts by the caller (``assetlib.risk``).
"""
import cython

if cython.compiled:
    from cython.cimports.libc.math import exp, expm1
    from cython.cimports.almcore.marketlib.context import MarketContext
else:
    from math import exp, expm1
    from ..marketlib.context import MarketContext

FIXED = cython.declare(cython.int, 0)
FLOAT = cython.declare(cython.int, 1)
SH_KR = cython.declare(cython.int, 0)
SH_BASIS = cython.declare(cython.int, 1)
SH_SPREAD = cython.declare(cython.int, 2)
SH_FX = cython.declare(cython.int, 3)
SH_PAR = cython.declare(cython.int, 4)
ERR_OK = cython.declare(cython.int, 0)
ERR_FIXING = cython.declare(cython.int, 1)     # a fixing on or before the date is missing


@cython.final
@cython.cclass
class Book:
    nleg = cython.declare(cython.Py_ssize_t, visibility="readonly")
    cf_lo: cython.longlong[::1]
    lg_ccy: cython.int[::1]
    lg_disc: cython.int[::1]
    lg_proj: cython.int[::1]
    lg_index: cython.int[::1]
    lg_zs: cython.double[::1]
    cf_kind: cython.int[::1]
    cf_date: cython.int[::1]
    cf_month: cython.int[::1]
    cf_amount: cython.double[::1]
    cf_nominal: cython.double[::1]
    cf_accrual_period: cython.double[::1]
    cf_gearing: cython.double[::1]
    cf_spread: cython.double[::1]
    cf_fixing_date: cython.int[::1]
    cf_index_start: cython.int[::1]
    cf_index_end: cython.int[::1]
    cf_index_tau: cython.double[::1]

    def __init__(self, a):
        self.nleg = len(a["cf_lo"]) - 1
        self.cf_lo = a["cf_lo"]
        self.lg_ccy = a["lg_ccy"]
        self.lg_disc = a["lg_disc"]
        self.lg_proj = a["lg_proj"]
        self.lg_index = a["lg_index"]
        self.lg_zs = a["lg_zs"]
        self.cf_kind = a["cf_kind"]
        self.cf_date = a["cf_date"]
        self.cf_month = a["cf_month"]
        self.cf_amount = a["cf_amount"]
        self.cf_nominal = a["cf_nominal"]
        self.cf_accrual_period = a["cf_accrual_period"]
        self.cf_gearing = a["cf_gearing"]
        self.cf_spread = a["cf_spread"]
        self.cf_fixing_date = a["cf_fixing_date"]
        self.cf_index_start = a["cf_index_start"]
        self.cf_index_end = a["cf_index_end"]
        self.cf_index_tau = a["cf_index_tau"]


@cython.final
@cython.cclass
class Shocks:
    """Analytic shocks.  ``kr_tab[r, k]``: column of the key-rate shock on key k that applies
    to currency r - 1 (row 0: all currencies), -1 if none; ``par_tab[r]`` the same for
    parallel shocks; ``sh_bucket[j]`` for spread shocks (-1: every bucket)."""
    nj = cython.declare(cython.Py_ssize_t, visibility="readonly")
    sh_type: cython.int[::1]
    sh_key: cython.int[::1]
    sh_ccy: cython.int[::1]
    sh_bucket: cython.int[::1]
    sh_size: cython.double[::1]
    nkey: cython.Py_ssize_t
    keys: cython.double[::1]
    kr_tab: cython.int[:, ::1]
    par_tab: cython.int[::1]
    ntab: cython.Py_ssize_t
    basis_j: cython.int

    def __init__(self, sh_type, sh_key, sh_ccy, sh_bucket, sh_size, keys, kr_tab, par_tab):
        self.nj = len(sh_type)
        self.sh_type = sh_type
        self.sh_key = sh_key
        self.sh_ccy = sh_ccy
        self.sh_bucket = sh_bucket
        self.sh_size = sh_size
        self.keys = keys
        self.nkey = len(keys)
        self.kr_tab = kr_tab
        self.par_tab = par_tab
        self.ntab = kr_tab.shape[0]
        self.basis_j = -1
        for j in range(self.nj):
            if sh_type[j] == SH_BASIS and self.basis_j < 0:
                self.basis_j = j


@cython.cfunc
@cython.exceptval(check=False)
def _sparse(sh: Shocks, mk: MarketContext, c: cython.int, tau: cython.double,
            ij: cython.int[:, ::1], dv: cython.double[:, ::1], r: cython.int) -> cython.int:
    """Non-zero log-DF changes at (curve c, tau): ij[r, e] = shock column, dv[r, e] =
    change; returns the count."""
    n: cython.int = 0
    s: cython.Py_ssize_t
    nk: cython.Py_ssize_t = sh.nkey
    ka: cython.int = -1
    kb: cython.int = -1
    wa: cython.double = 0.0
    wb: cython.double = 0.0
    row: cython.Py_ssize_t
    i: cython.int
    j: cython.int
    b: cython.int
    if nk > 0:
        if tau <= sh.keys[0]:
            ka = 0
            wa = 1.0
        elif tau >= sh.keys[nk - 1]:
            ka = cython.cast(cython.int, nk - 1)
            wa = 1.0
        else:
            s = 0
            while sh.keys[s + 1] <= tau:
                s += 1
            ka = cython.cast(cython.int, s)
            kb = cython.cast(cython.int, s + 1)
            wa = (sh.keys[s + 1] - tau) / (sh.keys[s + 1] - sh.keys[s])
            wb = (tau - sh.keys[s]) / (sh.keys[s + 1] - sh.keys[s])
    for i in range(2):
        row = 0 if i == 0 else mk.crv_ccy[c] + 1
        if row >= sh.ntab:
            continue
        j = sh.par_tab[row]
        if j >= 0:
            ij[r, n] = j
            dv[r, n] = -sh.sh_size[j] * tau
            n += 1
        if nk == 0:
            continue
        j = sh.kr_tab[row, ka]
        if j >= 0 and wa != 0.0:
            ij[r, n] = j
            dv[r, n] = -sh.sh_size[j] * wa * tau
            n += 1
        if kb >= 0:
            j = sh.kr_tab[row, kb]
            if j >= 0 and wb != 0.0:
                ij[r, n] = j
                dv[r, n] = -sh.sh_size[j] * wb * tau
                n += 1
    if sh.basis_j >= 0 and mk.crv_basis[c]:
        ij[r, n] = sh.basis_j
        dv[r, n] = -sh.sh_size[sh.basis_j] * tau
        n += 1
    b = mk.crv_bucket[c]
    if b >= 0:
        for j in range(sh.nj):
            if sh.sh_type[j] == SH_SPREAD and (sh.sh_bucket[j] < 0 or sh.sh_bucket[j] == b):
                ij[r, n] = j
                dv[r, n] = -sh.sh_size[j] * tau
                n += 1
    return n


@cython.ccall
def leg_value_risk(bk: Book, mk: MarketContext, sh: Shocks, l0: cython.Py_ssize_t,
                   l1: cython.Py_ssize_t, do_risk: cython.bint, out_v: cython.double[::1],
                   out_k: cython.double[:, ::1], scr: cython.double[:, ::1],
                   iscr: cython.int[:, ::1]) -> cython.int:
    """out_v[l] = value per unit of leg l (its currency) at the context date; out_k[l, j] =
    value under analytic shock j minus value (FX columns are left 0: package level).

    Risk is accumulated only on the shocks that move a point (sparse), exactly: for shock j,
    dV_j = P_pay x [amt x expm1(dp_j) + (amt_j - amt) x (1 + expm1(dp_j))].
    Scratch ``scr`` / ``iscr``: (6, >= max(nj, 8)).  Returns ERR_FIXING if a fixing on or
    before the date is missing."""
    l: cython.Py_ssize_t
    q: cython.Py_ssize_t
    j: cython.Py_ssize_t
    e: cython.Py_ssize_t
    nj: cython.Py_ssize_t = sh.nj
    c: cython.int
    p: cython.int
    ix: cython.int
    date: cython.int = mk.date
    day: cython.int
    fi: cython.int
    zs: cython.double
    tp: cython.double
    Pp: cython.double
    R: cython.double
    F: cython.double
    amt: cython.double
    amtj: cython.double
    gna: cython.double
    v: cython.double
    x: cython.double
    d: cython.double
    err: cython.int = ERR_OK
    npt: cython.int
    nst: cython.int
    nen: cython.int
    nt: cython.int
    if do_risk:
        for j in range(nj):
            iscr[0, j] = 0
            scr[0, j] = 0.0
            scr[1, j] = 0.0
    for l in range(l0, l1):
        c = bk.lg_disc[l]
        p = bk.lg_proj[l]
        ix = bk.lg_index[l]
        zs = bk.lg_zs[l]
        v = 0.0
        if do_risk:
            for j in range(nj):
                scr[2, j] = 0.0
        for q in range(bk.cf_lo[l], bk.cf_lo[l + 1]):
            day = bk.cf_date[q] - date
            if day <= 0:
                continue
            tp = day / 365.0
            Pp = mk.df_day(c, day)
            if zs != 0.0:
                Pp = Pp * exp(-zs * tp)
            if bk.cf_kind[q] == FIXED:
                amt = bk.cf_amount[q]
                v += amt * Pp
                if do_risk:
                    npt = _sparse(sh, mk, c, tp, iscr, scr, 3)
                    x = amt * Pp
                    for e in range(npt):
                        scr[2, iscr[3, e]] += x * expm1(scr[3, e])
                continue
            if bk.cf_fixing_date[q] <= date:
                fi = bk.cf_fixing_date[q] - mk.fix_base
                if fi < 0 or fi >= mk.fix_n:
                    err = ERR_FIXING
                    F = 0.0
                else:
                    F = mk.fix[ix, fi]
                    if F != F:
                        err = ERR_FIXING
                        F = 0.0
                amt = (bk.cf_gearing[q] * F + bk.cf_spread[q]) * bk.cf_accrual_period[q] * bk.cf_nominal[q]
                v += amt * Pp
                if do_risk:
                    npt = _sparse(sh, mk, c, tp, iscr, scr, 3)
                    x = amt * Pp
                    for e in range(npt):
                        scr[2, iscr[3, e]] += x * expm1(scr[3, e])
                continue
            R = mk.df_day(p, bk.cf_index_start[q] - date) / mk.df_day(p, bk.cf_index_end[q] - date)
            F = (R - 1.0) / bk.cf_index_tau[q]
            amt = (bk.cf_gearing[q] * F + bk.cf_spread[q]) * bk.cf_accrual_period[q] * bk.cf_nominal[q]
            v += amt * Pp
            if do_risk:
                npt = _sparse(sh, mk, c, tp, iscr, scr, 3)
                nst = _sparse(sh, mk, p, (bk.cf_index_start[q] - date) / 365.0, iscr, scr, 4)
                nen = _sparse(sh, mk, p, (bk.cf_index_end[q] - date) / 365.0, iscr, scr, 5)
                if npt + nst + nen == 0:
                    continue
                nt = 0
                for e in range(nst):
                    j = iscr[4, e]
                    if iscr[0, j] == 0:
                        iscr[0, j] = 1
                        iscr[1, nt] = cython.cast(cython.int, j)
                        nt += 1
                    scr[0, j] += scr[4, e]
                for e in range(nen):
                    j = iscr[5, e]
                    if iscr[0, j] == 0:
                        iscr[0, j] = 1
                        iscr[1, nt] = cython.cast(cython.int, j)
                        nt += 1
                    scr[0, j] -= scr[5, e]
                for e in range(npt):
                    j = iscr[3, e]
                    if iscr[0, j] == 0:
                        iscr[0, j] = 1
                        iscr[1, nt] = cython.cast(cython.int, j)
                        nt += 1
                    scr[1, j] += scr[3, e]
                gna = bk.cf_gearing[q] * bk.cf_nominal[q] * bk.cf_accrual_period[q] * R / bk.cf_index_tau[q]
                for e in range(nt):
                    j = iscr[1, e]
                    d = 0.0
                    amtj = amt
                    if scr[0, j] != 0.0:
                        d = gna * expm1(scr[0, j])
                        amtj = amt + d
                    if scr[1, j] != 0.0:
                        d += amtj * expm1(scr[1, j])
                    scr[2, j] += Pp * d
                    scr[0, j] = 0.0
                    scr[1, j] = 0.0
                    iscr[0, j] = 0
        out_v[l] = v
        if do_risk:
            for j in range(nj):
                out_k[l, j] = scr[2, j]
    return err


@cython.ccall
def leg_receipts(bk: Book, fix: cython.double[:, ::1], fix_base: cython.int, m0: cython.int,
                 l0: cython.Py_ssize_t, l1: cython.Py_ssize_t,
                 out: cython.double[:, ::1]) -> cython.int:
    """out[l - l0, m] += cash per unit of leg l paid in model month m0 + m, on the fixings of
    one path (``fix``: the path's fixing table; every fixing a payment needs is dated before
    the payment).  Returns ERR_FIXING if a needed fixing is missing."""
    l: cython.Py_ssize_t
    q: cython.Py_ssize_t
    m: cython.int
    nm: cython.int = cython.cast(cython.int, out.shape[1])
    nf: cython.int = cython.cast(cython.int, fix.shape[1])
    ix: cython.int
    fi: cython.int
    F: cython.double
    err: cython.int = ERR_OK
    for l in range(l0, l1):
        ix = bk.lg_index[l]
        for q in range(bk.cf_lo[l], bk.cf_lo[l + 1]):
            m = bk.cf_month[q] - m0
            if m < 0 or m >= nm:
                continue
            if bk.cf_kind[q] == FIXED:
                out[l - l0, m] += bk.cf_amount[q]
            else:
                fi = bk.cf_fixing_date[q] - fix_base
                if fi < 0 or fi >= nf:
                    err = ERR_FIXING
                    continue
                F = fix[ix, fi]
                if F != F:
                    err = ERR_FIXING
                    continue
                out[l - l0, m] += (bk.cf_gearing[q] * F + bk.cf_spread[q]) * bk.cf_accrual_period[q] * bk.cf_nominal[q]
    return err


@cython.ccall
def pkg_value_risk(pk_lo: cython.longlong[::1], pk_leg: cython.longlong[::1],
                   pk_ratio: cython.double[::1], bk: Book, mk: MarketContext, sh: Shocks,
                   leg_v: cython.double[::1], leg_k: cython.double[:, ::1],
                   p0: cython.Py_ssize_t, p1: cython.Py_ssize_t, do_risk: cython.bint,
                   out_v: cython.double[::1], out_k: cython.double[:, ::1],
                   scr: cython.double[:, ::1], iscr: cython.int[:, ::1]) -> cython.void:
    """Package value and risk per unit of package in the reporting currency.

    A leg in the reporting currency adds ratio x value.  A foreign leg is converted as
    QuantLib's FX engines do: its value is carried to the FX spot date on its own discount
    curve, converted at the quoted spot and discounted back on the reporting curve:
    ratio x v x S x P_rep(spot) / P_leg(spot).  Rate shocks move both spot-date discount
    factors (the quote is held fixed); an FX shock is a relative bump of the quote."""
    p: cython.Py_ssize_t
    e: cython.Py_ssize_t
    l: cython.Py_ssize_t
    j: cython.Py_ssize_t
    nj: cython.Py_ssize_t = sh.nj
    c: cython.int
    n0: cython.int = 0
    n1: cython.int
    sd: cython.int = mk.spot_day
    w: cython.double
    x: cython.double
    d: cython.double
    ts: cython.double = sd / 365.0
    Prep: cython.double = mk.df_day(mk.rep_curve, sd)
    if do_risk:
        for j in range(nj):
            scr[0, j] = 0.0
        n0 = _sparse(sh, mk, mk.rep_curve, ts, iscr, scr, 3)
        for e in range(n0):
            scr[0, iscr[3, e]] += scr[3, e]
    for p in range(p0, p1):
        x = 0.0
        if do_risk:
            for j in range(nj):
                out_k[p, j] = 0.0
        for e in range(pk_lo[p], pk_lo[p + 1]):
            l = pk_leg[e]
            if bk.lg_ccy[l] == mk.rep:
                w = pk_ratio[e]
                x += w * leg_v[l]
                if do_risk:
                    for j in range(nj):
                        if sh.sh_type[j] != SH_FX:
                            out_k[p, j] += w * leg_k[l, j]
                continue
            c = bk.lg_disc[l]
            w = pk_ratio[e] * mk.fxq[bk.lg_ccy[l]] * Prep / mk.df_day(c, sd)
            x += w * leg_v[l]
            if do_risk:
                for j in range(nj):
                    scr[1, j] = 0.0
                n1 = _sparse(sh, mk, c, ts, iscr, scr, 4)
                for j in range(n1):
                    scr[1, iscr[4, j]] += scr[4, j]
                for j in range(nj):
                    if sh.sh_type[j] == SH_FX:
                        if sh.sh_ccy[j] == bk.lg_ccy[l]:
                            out_k[p, j] += w * leg_v[l] * sh.sh_size[j]
                    else:
                        d = scr[0, j] - scr[1, j]
                        if d != 0.0:
                            d = expm1(d)
                            out_k[p, j] += w * (leg_k[l, j] * (1.0 + d) + leg_v[l] * d)
                        else:
                            out_k[p, j] += w * leg_k[l, j]
        out_v[p] = x
