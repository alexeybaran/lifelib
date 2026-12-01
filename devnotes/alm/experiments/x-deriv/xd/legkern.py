# cython: boundscheck=False, wraparound=False, cdivision=True, initializedcheck=False
"""Leg kernels (X-DERIV): one kernel for every family that is a set of dated flows.

Python-authored Cython (pure-Python mode): runs as plain Python, compiles with cythonize.
Stateless functions over immutable prepared books; the caller allocates the outputs.

Book layout (CSR by leg, per unit of notional, signed: cash received > 0):

* leg l: ``lg_lo[l]..lg_lo[l+1]`` flows; ``lg_ccy`` currency; ``lg_disc`` discount curve role
  (currency x CSA); ``lg_proj`` projection curve (-1: no floating flows); ``lg_index`` fixing
  history row; ``lg_zs`` z-spread over the discount curve (continuous, Act/365F) and
  ``lg_credit`` (1: the spread shock applies).
* flow q: ``cf_kind`` FIXED (``cf_amt`` is the amount: fixed coupon, redemption, notional
  exchange, FX flow) or FLOAT (amount = (gear * F + spr) * acc * nom, F the fixing of date
  ``cf_fix`` for the index period ``cf_fs``..``cf_fe`` with index year fraction ``cf_ftau``);
  ``cf_pay`` payment date serial; ``cf_month`` the model month that contains it.

Market (``Mkt``): curve times on one grid (years, Act/365F from ``as_of``), log discount
factors per curve, interpolation linear in log DF (QuantLib ``DiscountCurve``/``LogLinear``),
FX spots for value today (reporting units per unit of currency), and the fixing history as a
dense [index, serial - fix_base] table (NaN = no fixing).  A fixing dated on or before
``as_of`` is read from the history; a later one is forecast on the projection curve.

Shocks (``Shocks``): key-rate (hat weights on key tenors, zero-rate bump, one currency or all),
basis (parallel on curves flagged as basis curves), spread (z-spread of credit legs), FX
(relative bump of one currency's spot; applied at package level).  Risk is value(shocked) -
value(base) computed in the same pass as the value, with expm1 for precision.
"""
import cython

if cython.compiled:
    from cython.cimports.libc.math import exp, expm1, isnan
else:
    from math import exp, expm1, isnan

FIXED = cython.declare(cython.int, 0)
FLOAT = cython.declare(cython.int, 1)
SH_KR = cython.declare(cython.int, 0)
SH_BASIS = cython.declare(cython.int, 1)
SH_SPREAD = cython.declare(cython.int, 2)
SH_FX = cython.declare(cython.int, 3)
MAXJ = cython.declare(cython.int, 32)
ERR_OK = cython.declare(cython.int, 0)
ERR_FIXING = cython.declare(cython.int, 1)     # a fixing on or before as_of is missing


@cython.final
@cython.cclass
class Book:
    nleg = cython.declare(cython.Py_ssize_t, visibility="readonly")
    lg_lo: cython.longlong[::1]
    lg_ccy: cython.int[::1]
    lg_disc: cython.int[::1]
    lg_proj: cython.int[::1]
    lg_index: cython.int[::1]
    lg_credit: cython.int[::1]
    lg_zs: cython.double[::1]
    cf_kind: cython.int[::1]
    cf_pay: cython.int[::1]
    cf_month: cython.int[::1]
    cf_amt: cython.double[::1]
    cf_nom: cython.double[::1]
    cf_acc: cython.double[::1]
    cf_gear: cython.double[::1]
    cf_spr: cython.double[::1]
    cf_fix: cython.int[::1]
    cf_fs: cython.int[::1]
    cf_fe: cython.int[::1]
    cf_ftau: cython.double[::1]

    def __init__(self, a):
        self.nleg = len(a["lg_lo"]) - 1
        self.lg_lo = a["lg_lo"]
        self.lg_ccy = a["lg_ccy"]
        self.lg_disc = a["lg_disc"]
        self.lg_proj = a["lg_proj"]
        self.lg_index = a["lg_index"]
        self.lg_credit = a["lg_credit"]
        self.lg_zs = a["lg_zs"]
        self.cf_kind = a["cf_kind"]
        self.cf_pay = a["cf_pay"]
        self.cf_month = a["cf_month"]
        self.cf_amt = a["cf_amt"]
        self.cf_nom = a["cf_nom"]
        self.cf_acc = a["cf_acc"]
        self.cf_gear = a["cf_gear"]
        self.cf_spr = a["cf_spr"]
        self.cf_fix = a["cf_fix"]
        self.cf_fs = a["cf_fs"]
        self.cf_fe = a["cf_fe"]
        self.cf_ftau = a["cf_ftau"]


@cython.final
@cython.cclass
class Mkt:
    as_of = cython.declare(cython.int, visibility="readonly")
    nn: cython.Py_ssize_t
    grid: cython.double[::1]
    logdf: cython.double[:, ::1]
    slope: cython.double[:, ::1]
    crv_ccy: cython.int[::1]
    crv_basis: cython.int[::1]
    fx: cython.double[::1]
    fix: cython.double[:, ::1]
    fix_base: cython.int
    spot_tau: cython.double
    rep_curve: cython.int
    rep_ccy: cython.int
    dfm: cython.double[:, ::1]
    ndays: cython.Py_ssize_t

    def __init__(self, as_of, grid, logdf, slope, crv_ccy, crv_basis, fx, fix, fix_base,
                 spot_tau, rep_curve, rep_ccy, dfm):
        """``dfm``: [curve, day] scratch memo of discount factors (NaN = not yet computed),
        owned by this market; flows fall on whole days, so the memo is exact."""
        self.as_of = as_of
        self.grid = grid
        self.nn = len(grid)
        self.logdf = logdf
        self.slope = slope
        self.crv_ccy = crv_ccy
        self.crv_basis = crv_basis
        self.fx = fx
        self.fix = fix
        self.fix_base = fix_base
        self.spot_tau = spot_tau
        self.rep_curve = rep_curve
        self.rep_ccy = rep_ccy
        self.dfm = dfm
        self.ndays = dfm.shape[1]


@cython.final
@cython.cclass
class Shocks:
    nj = cython.declare(cython.Py_ssize_t, visibility="readonly")
    sh_type: cython.int[::1]
    sh_key: cython.int[::1]
    sh_ccy: cython.int[::1]
    sh_size: cython.double[::1]
    nkey: cython.Py_ssize_t
    keys: cython.double[::1]
    kr_tab: cython.int[:, ::1]
    ntab: cython.Py_ssize_t
    basis_j: cython.int
    spread_j: cython.int

    def __init__(self, sh_type, sh_key, sh_ccy, sh_size, keys, kr_tab):
        """``kr_tab[r, k]``: index of the key-rate shock on key k that applies to currency
        r - 1 (row 0: shocks applying to all currencies), -1 if none."""
        self.nj = len(sh_type)
        self.sh_type = sh_type
        self.sh_key = sh_key
        self.sh_ccy = sh_ccy
        self.sh_size = sh_size
        self.keys = keys
        self.nkey = len(keys)
        self.kr_tab = kr_tab
        self.ntab = kr_tab.shape[0]
        self.basis_j = -1
        self.spread_j = -1
        for j in range(self.nj):
            if sh_type[j] == SH_BASIS and self.basis_j < 0:
                self.basis_j = j
            if sh_type[j] == SH_SPREAD and self.spread_j < 0:
                self.spread_j = j


@cython.cfunc
@cython.inline
@cython.exceptval(check=False)
def _logdf(mk: Mkt, c: cython.int, tau: cython.double) -> cython.double:
    """log P(as_of, as_of + tau) on curve c: linear in log DF between grid times; the last
    segment's slope beyond the last node (QuantLib's flat-forward extrapolation)."""
    lo: cython.Py_ssize_t = 0
    hi: cython.Py_ssize_t = mk.nn - 1
    mid: cython.Py_ssize_t
    if tau >= mk.grid[hi]:
        lo = hi - 1
    else:
        while hi - lo > 1:
            mid = (lo + hi) >> 1
            if mk.grid[mid] <= tau:
                lo = mid
            else:
                hi = mid
    return mk.logdf[c, lo] + (tau - mk.grid[lo]) * mk.slope[c, lo]


@cython.ccall
def logdf(mk: Mkt, c: cython.int, tau: cython.double) -> cython.double:
    return _logdf(mk, c, tau)


@cython.cfunc
@cython.exceptval(check=False)
def _deltas(sh: Shocks, mk: Mkt, c: cython.int, tau: cython.double, credit: cython.bint,
            scr: cython.double[:, ::1], r: cython.int) -> cython.bint:
    """scr[r, j] = change of log DF at (curve c, tau) under shock j; returns True if any != 0."""
    j: cython.Py_ssize_t
    s: cython.Py_ssize_t
    t: cython.int
    k: cython.int
    nk: cython.Py_ssize_t = sh.nkey
    ka: cython.int = -1
    kb: cython.int = -1
    wa: cython.double = 0.0
    wb: cython.double = 0.0
    w: cython.double
    any_: cython.bint = False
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
    for j in range(sh.nj):
        t = sh.sh_type[j]
        scr[r, j] = 0.0
        if t == SH_KR:
            if sh.sh_ccy[j] < 0 or sh.sh_ccy[j] == mk.crv_ccy[c]:
                k = sh.sh_key[j]
                if k == ka:
                    w = wa
                elif k == kb:
                    w = wb
                else:
                    w = 0.0
                if w != 0.0:
                    scr[r, j] = -sh.sh_size[j] * w * tau
                    any_ = True
        elif t == SH_BASIS:
            if mk.crv_basis[c]:
                scr[r, j] = -sh.sh_size[j] * tau
                any_ = True
        elif t == SH_SPREAD:
            if credit:
                scr[r, j] = -sh.sh_size[j] * tau
                any_ = True
    return any_


@cython.ccall
def leg_value_risk_v1(bk: Book, mk: Mkt, sh: Shocks, l0: cython.Py_ssize_t, l1: cython.Py_ssize_t,
                      do_risk: cython.bint, out_v: cython.double[::1],
                      out_k: cython.double[:, ::1], scr: cython.double[:, ::1]) -> cython.int:
    """First version (kept as the reference for timings): per-point interpolation and exp,
    dense shock loops.  out_v[l] = value per unit of leg l (its currency) at mk.as_of; out_k[l, j] = value under
    shock j minus value (rate, basis, spread shocks; FX columns are left 0).  ``scr`` is a
    scratch array of shape (4, >= nj).  Returns an
    error code (ERR_FIXING if a fixing on or before as_of is missing)."""
    l: cython.Py_ssize_t
    q: cython.Py_ssize_t
    j: cython.Py_ssize_t
    nj: cython.Py_ssize_t = sh.nj
    c: cython.int
    p: cython.int
    ix: cython.int
    kind: cython.int
    credit: cython.bint
    as_of: cython.int = mk.as_of
    zs: cython.double
    tp: cython.double
    ts: cython.double
    te: cython.double
    Pp: cython.double
    R: cython.double
    F: cython.double
    amt: cython.double
    amtj: cython.double
    gna: cython.double
    v: cython.double
    x: cython.double
    fixed: cython.bint
    err: cython.int = ERR_OK
    anyp: cython.bint
    anys: cython.bint
    anye: cython.bint
    for l in range(l0, l1):
        c = bk.lg_disc[l]
        p = bk.lg_proj[l]
        ix = bk.lg_index[l]
        zs = bk.lg_zs[l]
        credit = bk.lg_credit[l] != 0
        v = 0.0
        if do_risk:
            for j in range(nj):
                scr[3, j] = 0.0
        for q in range(bk.lg_lo[l], bk.lg_lo[l + 1]):
            if bk.cf_pay[q] <= as_of:
                continue
            tp = (bk.cf_pay[q] - as_of) / 365.0
            Pp = exp(_logdf(mk, c, tp) - zs * tp)
            kind = bk.cf_kind[q]
            fixed = True
            R = 1.0
            if kind == FIXED:
                amt = bk.cf_amt[q]
            else:
                if bk.cf_fix[q] <= as_of:
                    F = mk.fix[ix, bk.cf_fix[q] - mk.fix_base]
                    if isnan(F):
                        err = ERR_FIXING
                        F = 0.0
                else:
                    fixed = False
                    ts = (bk.cf_fs[q] - as_of) / 365.0
                    te = (bk.cf_fe[q] - as_of) / 365.0
                    R = exp(_logdf(mk, p, ts)) / exp(_logdf(mk, p, te))
                    F = (R - 1.0) / bk.cf_ftau[q]
                amt = (bk.cf_gear[q] * F + bk.cf_spr[q]) * bk.cf_acc[q] * bk.cf_nom[q]
            v += amt * Pp
            if do_risk:
                anyp = _deltas(sh, mk, c, tp, credit, scr, 0)
                if fixed:
                    if anyp:
                        x = amt * Pp
                        for j in range(nj):
                            if scr[0, j] != 0.0:
                                scr[3, j] += x * expm1(scr[0, j])
                else:
                    anys = _deltas(sh, mk, p, ts, False, scr, 1)
                    anye = _deltas(sh, mk, p, te, False, scr, 2)
                    if anyp or anys or anye:
                        gna = bk.cf_gear[q] * bk.cf_nom[q] * bk.cf_acc[q] * R / bk.cf_ftau[q]
                        for j in range(nj):
                            x = scr[1, j] - scr[2, j]
                            if x != 0.0:
                                x = gna * expm1(x)
                                amtj = amt + x
                            else:
                                amtj = amt
                            if scr[0, j] != 0.0:
                                x += amtj * expm1(scr[0, j])
                            if x != 0.0:
                                scr[3, j] += Pp * x
        out_v[l] = v
        if do_risk:
            for j in range(nj):
                out_k[l, j] = scr[3, j]
    return err


@cython.cfunc
@cython.inline
@cython.exceptval(check=False)
def _df(mk: Mkt, c: cython.int, day: cython.int) -> cython.double:
    """P(as_of, as_of + day) on curve c, memoised per (curve, day)."""
    x: cython.double
    if day < mk.ndays:
        x = mk.dfm[c, day]
        if x != x:
            x = exp(_logdf(mk, c, day / 365.0))
            mk.dfm[c, day] = x
        return x
    return exp(_logdf(mk, c, day / 365.0))


@cython.cfunc
@cython.exceptval(check=False)
def _sparse(sh: Shocks, mk: Mkt, c: cython.int, tau: cython.double, credit: cython.bint,
            ij: cython.int[:, ::1], dv: cython.double[:, ::1], r: cython.int) -> cython.int:
    """Non-zero log-DF changes at (curve c, tau): ij[r, e] = shock, dv[r, e] = change; returns
    the count (<= 6: two key rates from an all-currency set, two from the curve's currency
    set, basis, spread)."""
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
    if credit and sh.spread_j >= 0:
        ij[r, n] = sh.spread_j
        dv[r, n] = -sh.sh_size[sh.spread_j] * tau
        n += 1
    return n


@cython.ccall
def leg_value_risk(bk: Book, mk: Mkt, sh: Shocks, l0: cython.Py_ssize_t, l1: cython.Py_ssize_t,
                   do_risk: cython.bint, out_v: cython.double[::1],
                   out_k: cython.double[:, ::1], scr: cython.double[:, ::1],
                   iscr: cython.int[:, ::1]) -> cython.int:
    """out_v[l] = value per unit of leg l (its currency) at mk.as_of; out_k[l, j] = value under
    shock j minus value (rate, basis, spread shocks; FX columns are left 0).

    Discount factors come from the market's per-day memo; a floating coupon not yet fixed is
    forecast as (P(start) / P(end) - 1) / tau on its projection curve; risk is accumulated
    only on the shocks that move a point (sparse), exactly: for shock j,
    dV_j = P_pay x [amt x expm1(dp_j) + (amt_j - amt) x (1 + expm1(dp_j))].
    Scratch: ``scr`` and ``iscr`` (6, >= max(nj, 8)) doubles and ints (rows 3-5 hold the
    sparse changes at the payment, index start and index end points).
    Returns ERR_FIXING if a fixing on or before as_of is missing."""
    l: cython.Py_ssize_t
    q: cython.Py_ssize_t
    j: cython.Py_ssize_t
    e: cython.Py_ssize_t
    nj: cython.Py_ssize_t = sh.nj
    c: cython.int
    p: cython.int
    ix: cython.int
    credit: cython.bint
    as_of: cython.int = mk.as_of
    day: cython.int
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
        credit = bk.lg_credit[l] != 0
        v = 0.0
        if do_risk:
            for j in range(nj):
                scr[2, j] = 0.0
        for q in range(bk.lg_lo[l], bk.lg_lo[l + 1]):
            day = bk.cf_pay[q] - as_of
            if day <= 0:
                continue
            tp = day / 365.0
            Pp = _df(mk, c, day)
            if zs != 0.0:
                Pp = Pp * exp(-zs * tp)
            if bk.cf_kind[q] == FIXED:
                amt = bk.cf_amt[q]
                v += amt * Pp
                if do_risk:
                    npt = _sparse(sh, mk, c, tp, credit, iscr, scr, 3)
                    x = amt * Pp
                    for e in range(npt):
                        scr[2, iscr[3, e]] += x * expm1(scr[3, e])
                continue
            if bk.cf_fix[q] <= as_of:
                F = mk.fix[ix, bk.cf_fix[q] - mk.fix_base]
                if F != F:
                    err = ERR_FIXING
                    F = 0.0
                amt = (bk.cf_gear[q] * F + bk.cf_spr[q]) * bk.cf_acc[q] * bk.cf_nom[q]
                v += amt * Pp
                if do_risk:
                    npt = _sparse(sh, mk, c, tp, credit, iscr, scr, 3)
                    x = amt * Pp
                    for e in range(npt):
                        scr[2, iscr[3, e]] += x * expm1(scr[3, e])
                continue
            R = _df(mk, p, bk.cf_fs[q] - as_of) / _df(mk, p, bk.cf_fe[q] - as_of)
            F = (R - 1.0) / bk.cf_ftau[q]
            amt = (bk.cf_gear[q] * F + bk.cf_spr[q]) * bk.cf_acc[q] * bk.cf_nom[q]
            v += amt * Pp
            if do_risk:
                npt = _sparse(sh, mk, c, tp, credit, iscr, scr, 3)
                nst = _sparse(sh, mk, p, (bk.cf_fs[q] - as_of) / 365.0, False, iscr, scr, 4)
                nen = _sparse(sh, mk, p, (bk.cf_fe[q] - as_of) / 365.0, False, iscr, scr, 5)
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
                gna = bk.cf_gear[q] * bk.cf_nom[q] * bk.cf_acc[q] * R / bk.cf_ftau[q]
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
    one path (``fix``: the path's history; every fixing a payment needs is dated before the
    payment).  Returns ERR_FIXING if a needed fixing is missing."""
    l: cython.Py_ssize_t
    q: cython.Py_ssize_t
    m: cython.int
    nm: cython.int = cython.cast(cython.int, out.shape[1])
    ix: cython.int
    F: cython.double
    err: cython.int = ERR_OK
    for l in range(l0, l1):
        ix = bk.lg_index[l]
        for q in range(bk.lg_lo[l], bk.lg_lo[l + 1]):
            m = bk.cf_month[q] - m0
            if m < 0 or m >= nm:
                continue
            if bk.cf_kind[q] == FIXED:
                out[l - l0, m] += bk.cf_amt[q]
            else:
                F = fix[ix, bk.cf_fix[q] - fix_base]
                if isnan(F):
                    err = ERR_FIXING
                    continue
                out[l - l0, m] += (bk.cf_gear[q] * F + bk.cf_spr[q]) * bk.cf_acc[q] * bk.cf_nom[q]
    return err


@cython.ccall
def pkg_value_risk(pk_lo: cython.longlong[::1], pk_leg: cython.longlong[::1],
                   pk_ratio: cython.double[::1], bk: Book, mk: Mkt, sh: Shocks,
                   leg_v: cython.double[::1], leg_k: cython.double[:, ::1],
                   p0: cython.Py_ssize_t, p1: cython.Py_ssize_t, do_risk: cython.bint,
                   out_v: cython.double[::1], out_k: cython.double[:, ::1],
                   scr: cython.double[:, ::1]) -> cython.void:
    """Package value and risk per unit of package in the reporting currency.

    A leg in the reporting currency adds ratio x value.  A foreign leg is converted as
    QuantLib's FX engines do: its value is carried to the FX spot date on its own discount
    curve, converted at the quoted spot (``mk.fx``, reporting units per unit, for the spot
    date) and discounted back on the reporting curve:
    ratio x v x S x P_rep(spot) / P_leg(spot).  Rate shocks move both spot-date discount
    factors; an FX shock is a relative bump of the quoted spot.  ``scr``: (4, >= nj)."""
    p: cython.Py_ssize_t
    e: cython.Py_ssize_t
    l: cython.Py_ssize_t
    j: cython.Py_ssize_t
    nj: cython.Py_ssize_t = sh.nj
    c: cython.int
    w: cython.double
    v: cython.double
    x: cython.double
    ts: cython.double = mk.spot_tau
    Lrep: cython.double = _logdf(mk, mk.rep_curve, ts)
    if do_risk:
        _deltas(sh, mk, mk.rep_curve, ts, False, scr, 0)
    for p in range(p0, p1):
        v = 0.0
        if do_risk:
            for j in range(nj):
                out_k[p, j] = 0.0
        for e in range(pk_lo[p], pk_lo[p + 1]):
            l = pk_leg[e]
            if bk.lg_ccy[l] == mk.rep_ccy:
                w = pk_ratio[e]
                v += w * leg_v[l]
                if do_risk:
                    for j in range(nj):
                        if sh.sh_type[j] != SH_FX:
                            out_k[p, j] += w * leg_k[l, j]
                continue
            c = bk.lg_disc[l]
            w = pk_ratio[e] * mk.fx[bk.lg_ccy[l]] * exp(Lrep - _logdf(mk, c, ts))
            v += w * leg_v[l]
            if do_risk:
                _deltas(sh, mk, c, ts, False, scr, 1)
                for j in range(nj):
                    if sh.sh_type[j] == SH_FX:
                        if sh.sh_ccy[j] == bk.lg_ccy[l]:
                            out_k[p, j] += w * leg_v[l] * sh.sh_size[j]
                    else:
                        x = scr[0, j] - scr[1, j]
                        if x != 0.0:
                            x = expm1(x)
                            out_k[p, j] += w * (leg_k[l, j] * (1.0 + x) + leg_v[l] * x)
                        else:
                            out_k[p, j] += w * leg_k[l, j]
        out_v[p] = v
