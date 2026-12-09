"""W6 form K+ under numerical contract (b): form K (``nform_kb``: the book in the kernel, Cells
per month calling it natively) plus per-instrument detail Cells with formulas and precedents
(``units``, ``trade``, ``value_d``, ``receipt``), evaluated only when asked, equal to the kernel
rows (``units_k`` reads the row).

The month layer and the kernel calls are ``nform_kb``'s text; ``units`` there (a kernel read) is
``units_k`` here.  References: form K's and nopen, ND, and the arrays wopen, dmon, dec, roff,
gcls, glp, gcash, gpk_lo, ge_ratio, ge_ccy, date (as form C); per item: bk, b.
"""


# ---- month layer (identical in nform_kb, nform_cb, nform_kpb)

def target():
    return b if b > 0 else ratio * liab0


def cash_open(k):
    s = 0.0
    for n in range(NS):
        if csa_ccy()[n] == k:
            s = s + coll_open(n)
    return (cash0 if k == REP else 0.0) + s


def cash_prev(k, t):
    return cash(k, t - 1) if t > 0 else cash_open(k)


def coll_prev(n, t):
    return coll(n, t - 1) if t > 0 else coll_open(n)


def cash_pre(k, t):
    return cash_prev(k, t) * acc()[t * C + k] + receipts(k, t) - pay()[t * C + k]


def coll_pre(n, t):
    return coll_prev(n, t) * acc()[t * C + csa_rate()[n]]


def vm_pre(n, t):
    return mtm_pre(n, t) / fxf()[(t + 1) * C + csa_ccy()[n]] - coll_pre(n, t)


def cash_call(k, t):
    s = 0.0
    for n in range(NS):
        if csa_ccy()[n] == k:
            s = s + vm_pre(n, t)
    return cash_pre(k, t) + s


def liq_pre(t):
    tot = cash_call(REP, t)
    for k in range(C):
        if k != REP:
            x = cash_call(k, t) * fxf()[(t + 1) * C + k]
            if x > 0:
                tot += x * (1.0 - fx_cost)
            else:
                tot += x * (1.0 + fx_cost)
    return tot


def cash_rep_pre(t):
    s = 0.0
    for k in range(C):
        s += cash_pre(k, t) * fxf()[(t + 1) * C + k]
    return s


def collf_pre(t):
    s = 0.0
    for n in range(NS):
        s += coll_pre(n, t) * fxf()[(t + 1) * C + csa_ccy()[n]]
    return s


def value_pre(t):
    return (cash_rep_pre(t) - collf_pre(t)) + vsum_pre(t)


def floor(t):
    x = operating_cash * value_pre(t)
    return x if x > min_cash else min_cash


def need(t):
    return floor(t) - liq_pre(t)


def coll(n, t):
    return mtm_post(n, t) / fxf()[(t + 1) * C + csa_ccy()[n]]


def vm(n, t):
    return coll(n, t) - coll_pre(n, t)


def pre_sweep(k, t):
    s = 0.0
    for n in range(NS):
        if csa_ccy()[n] == k:
            s = s + vm(n, t)
    return cash_pre(k, t) + tcash(k, t) + s


def sweep(k, t):
    if not sweep_on:
        return 0.0
    if k == REP:
        s = 0.0
        for j in range(C):
            if j != REP and pre_sweep(j, t) != 0.0:
                usd = pre_sweep(j, t) * fxf()[(t + 1) * C + j]
                s = s + (usd - (usd if usd >= 0.0 else -usd) * fx_cost)
        return s
    if pre_sweep(k, t) != 0.0:
        return -pre_sweep(k, t)
    return 0.0


def cash(k, t):
    return pre_sweep(k, t) + sweep(k, t)


def cash_rep(t):
    s = 0.0
    for k in range(C):
        s += cash(k, t) * fxf()[(t + 1) * C + k]
    return s


def collf(t):
    s = 0.0
    for n in range(NS):
        s += coll(n, t) * fxf()[(t + 1) * C + csa_ccy()[n]]
    return s


def value(t):
    return cash_rep(t) + mv(t) - collf(t)


# ---- instruments: one native call each into the kernel book

def opened():
    return nk.k_open(bk, b, target(), cash0)


def coll_open(n):
    opened()
    return nk.k_mtm_open(bk, b, n) / fxf()[csa_ccy()[n]]


def pre(t):
    if t > 0:
        closed(t - 1)
    else:
        opened()
    return nk.k_pre(bk, b, t)


def receipts(k, t):
    pre(t)
    return nk.k_rec(bk, b, t, k)


def mtm_pre(n, t):
    pre(t)
    return nk.k_mtm_pre(bk, b, t, n)


def vsum_pre(t):
    pre(t)
    return nk.k_vsum(bk, b, t)


def trades(t):
    if isdec()[t]:
        return nk.k_decide(bk, b, t, liq_pre(t), floor(t), fx_cost)
    return 0.0


def fund(t):
    if isdec()[t]:
        return 0.0
    if need(t) > 0:
        return nk.k_fund(bk, b, t, need(t), fx_cost)
    return 0.0


def closed(t):
    trades(t)
    fund(t)
    return nk.k_close(bk, b, t)


def tcash(k, t):
    trades(t)
    fund(t)
    return nk.k_tc(bk, b, t, k)


def mtm_post(n, t):
    closed(t)
    return nk.k_mtm_post(bk, b, t, n)


def mv(t):
    closed(t)
    return nk.k_mv(bk, b, t)


# ---- detail on request: reads of kernel rows (instrument i: opening rows, then new issues
# in purchase order)

def value_i(i, t):
    closed(t)
    return nk.k_value_i(bk, b, i, t)


def trade_i(i, t):
    trades(t)
    fund(t)
    return nk.k_trade_i(bk, b, i, t)


def class_value(g, t):
    closed(t)
    return nk.k_class_value(bk, b, g, t)


def sold(t):
    trades(t)
    fund(t)
    return nk.k_sold(bk, b, t)


def buy_x(g, t):
    trades(t)
    return nk.k_x(bk, b, t, g)


def cohorts(t):
    closed(t)
    return nk.k_ncoh(bk, b, t)


# ---- data arrays: a zero-argument Cell per array Reference (``<name>_a``)

def acc():
    return acc_a


def pay():
    return pay_a


def fxf():
    return fxf_a


def isdec():
    return isdec_a


def csa_ccy():
    return csa_ccy_a


def csa_rate():
    return csa_rate_a


def oal_lo():
    return oal_lo_a


def oal():
    return oal_a


# ---- form K+: per-instrument detail Cells with formulas and precedents, evaluated only when
# asked.  Each computes from the month's decision results (class factors, funding factor,
# purchases: native reads of the kernel book after the month's trade Cell) and its own earlier
# months, in the arithmetic of the kernel rows, which they equal (``units_k`` reads the row).
# Instrument i: the opening rows, then the new issues in purchase order.

def fctk(g, t):
    """Class factor of the decision of month t (1.0 if none)."""
    trades(t)
    return nk.k_f(bk, b, t, g)


def fsk(t):
    """Funding factor of month t (0.0 if none)."""
    fund(t)
    return nk.k_s(bk, b, t)


def xfk(g, t):
    """Purchase (+) or sale (-) of class g at the decision of month t."""
    trades(t)
    return nk.k_x(bk, b, t, g)


def nbuy(j):
    """New issues bought by decision j."""
    trades(dmon()[j])
    return nk.k_nbuy(bk, b, j)


def qlo(j):
    return 0 if j == 0 else qlo(j - 1) + nbuy(j - 1)


def nq(t):
    if t < 0:
        return 0
    if isdec()[t]:
        return nq(t - 1) + nbuy(dec()[t])
    return nq(t - 1)


def qdec(q):
    for j in range(ND):
        if q < qlo(j) + nbuy(j):
            return j
    return ND


def qcls(q):
    j = qdec(q)
    trades(dmon()[j])
    return nk.k_qcls(bk, b, j, q - qlo(j))


def qrow(q):
    j = qdec(q)
    trades(dmon()[j])
    return roff()[1 + j] + nk.k_qrow(bk, b, j, q - qlo(j))


def grow(i):
    return i if i < nopen else qrow(i - nopen)


def book(i):
    return 0 if i < nopen else 1 + qdec(i - nopen)


def prow(i):
    return i if i < nopen else qrow(i - nopen) - roff()[1 + qdec(i - nopen)]


def birth(i):
    return dmon()[qdec(i - nopen)]


def pv_u(i, t):
    return nk.t_pv(tb, book(i), prow(i), t)


def pvc_u(i, t):
    return nk.t_pvc(tb, book(i), prow(i), t)


def wpv():
    s = 0.0
    for i in range(nopen):
        s += wopen()[i] * pv_u(i, -1)
    return s


def scale():
    return (target() - cash0) / wpv()


def units0(i):
    return wopen()[i] * scale() if i < nopen else 0.0


def units(i, t):
    """Units after month t: before + trade; a sale of the whole holding within 1e-9 is 0;
    matured rows 0."""
    if t < 0:
        return units0(i)
    if i >= nopen:
        if t < birth(i):
            return 0.0
    if glp()[grow(i)] <= date()[t + 1]:
        return 0.0
    p0 = 0.0 if (i >= nopen and t == birth(i)) else units(i, t - 1)
    x = trade(i, t)
    u = p0 + x
    if p0 != 0.0 and ((x < 0 and p0 > 0) or (x > 0 and p0 < 0)):
        a = u if u >= 0.0 else -u
        c = p0 if p0 >= 0.0 else -p0
        if a <= 1e-9 * (c if c > 1.0 else 1.0):
            return 0.0
    return u


def trade(i, t):
    if isdec()[t]:
        if i >= nopen and birth(i) == t:
            return xfk(qcls(i - nopen), t) / pvc_u(i, t)
        u = units(i, t - 1)
        g = grow(i)
        if u > 0 and gcash()[g] and glp()[g] > date()[t + 1]:
            return u * (fctk(gcls()[g], t) - 1.0)
        return 0.0
    s = fsk(t)
    if s > 0:
        u = units(i, t - 1)
        g = grow(i)
        if u > 0 and glp()[g] > date()[t + 1] and pvc_u(i, t) > 0:
            return -(s if s <= 1.0 else 1.0) * u
    return 0.0


def value_d(i, t):
    """Value of instrument i after month t."""
    return units(i, t) * pv_u(i, t)


def receipt(i, k, t):
    """Receipts of instrument i in currency k in month t (on its units after t - 1)."""
    u = units(i, t - 1)
    s = 0.0
    if u != 0.0:
        g = grow(i)
        for e in range(gpk_lo()[g], gpk_lo()[g + 1]):
            if ge_ccy()[e] == k:
                s += (ge_ratio()[e] * u) * nk.t_R(tb, book(i), prow(i), e - gpk_lo()[g], t)
    return s


def units_k(i, t):
    """The kernel row (check)."""
    closed(t)
    return nk.k_units(bk, b, i, t)


def wopen():
    return wopen_a


def dmon():
    return dmon_a


def dec():
    return dec_a


def roff():
    return roff_a


def gcls():
    return gcls_a


def glp():
    return glp_a


def gcash():
    return gcash_a


def gpk_lo():
    return gpk_lo_a


def ge_ratio():
    return ge_ratio_a


def ge_ccy():
    return ge_ccy_a


def date():
    return date_a
