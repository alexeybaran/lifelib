"""W1: the month of the step on its real state as modelx Cells; the book is kernel-owned state.

Imported as a Space (``new_space_from_module``) of an ItemSpace ``Run[b]`` (``nalm_w1.build``):
one item per run, whose formula gives it its own kernel book ``bk = WB(tb, b)``; every kernel
call passes the item's key ``b`` (a book shared by two items raises).

Every figure of the month is a Cell: cash by currency, collateral by netting set, receipts and
their haircut, margin, liquidity, operating base, floor, funding need, trade cash, FX
conversions, sweep, value; the month's aggregates of the book are Cells too (value by rating
class and by currency, encumbered value, cohorts, rows, rows held, units sold); per-instrument
detail is read through Cells on request (``coh_id``, ``units``, ``value_i``).  A Cell that needs
the book makes one native call into ``nkern.kreal`` (``nk``), which holds the cohort registry,
units, encumbrance and the month's trades and loops over rows.

Sums follow the step's order: ``a @ f`` of currency vectors as an FMA chain (``nk.fma3``,
OpenBLAS ddot below 16 terms), sums over netting sets in order (NumPy sums below 8 terms).
So C < 16 and NS < 8.

References (``nalm_w1.path_tab``): nk, tb, C, NS, REP, fx_cost, min_cash, operating_cash,
ob_dec (operating base at the last decision), margin (buffer use 'margin'), sweep_on, target0,
cash0, has_coll0; arrays through Cells: acc()[t * C + k], pay()[t * C + k],
fxf()[(t + 1) * C + k] (t = -1 .. T - 1), isdec()[t], tpk()[t] (tape: 1 decision,
2 reinvestment, 3 funding), lastdec()[t], hb()[t] / hbd()[t] (buffer held before / after a
decision), csa_ccy()[n], csa_rate()[n], coll0()[n]; per item: bk, b.
"""


# ---- opening

def opened():
    return nk.k_open(bk, b, target0, cash0)


def mtm_open(n):
    opened()
    return nk.k_mtm_open(bk, b, n)


def coll_open(n):
    if has_coll0:
        return coll0()[n]
    return mtm_open(n) / fxf()[csa_ccy()[n]]


def cash_open(k):
    opened()
    s = 0.0
    for n in range(NS):
        if csa_ccy()[n] == k:
            s = s + coll_open(n)
    return nk.k_cash_open(bk, b, k) + s


def value_open():
    s = 0.0
    for k in range(C):
        s = nk.fma3(cash_open(k), fxf()[k], s)
    c = 0.0
    for n in range(NS):
        c += coll_open(n) * fxf()[csa_ccy()[n]]
    opened()
    return s + nk.k_mv_open(bk, b) - c


# ---- month t before trades

def pre(t):
    if t > 0:
        closed(t - 1)
    else:
        opened()
    return nk.k_pre(bk, b, t)


def receipts(k, t):
    pre(t)
    return nk.k_rec(bk, b, t, k)


def rec_lost(k, t):
    pre(t)
    return nk.k_lost(bk, b, t, k)


def mtm_pre(n, t):
    pre(t)
    return nk.k_mtm_pre(bk, b, t, n)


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


def liq_before(t):
    tot = cash_pre(REP, t)
    for k in range(C):
        if k != REP:
            x = cash_pre(k, t) * fxf()[(t + 1) * C + k]
            if x > 0:
                tot += x * (1.0 - fx_cost)
            else:
                tot += x * (1.0 + fx_cost)
    return tot


def collf_pre(t):
    s = 0.0
    for n in range(NS):
        s += coll_pre(n, t) * fxf()[(t + 1) * C + csa_ccy()[n]]
    return s


def cashf_pre(t):
    s = 0.0
    for k in range(C):
        s = nk.fma3(cash_pre(k, t), fxf()[(t + 1) * C + k], s)
    return s


def value_pre(t):
    pre(t)
    return nk.k_vpre(bk, b, t, cashf_pre(t) - collf_pre(t))


def op_base(t):
    if ob_dec and not isdec()[t]:
        if lastdec()[t] >= 0:
            return value(lastdec()[t])
        return value_open()
    return value_pre(t)


def floor(t):
    x = operating_cash * op_base(t)
    return x if x > min_cash else min_cash


def need(t):
    if margin:
        x = floor(t) + hb()[t] - liq_before(t)
        y = floor(t) - liq_pre(t)
        return y if y > x else x
    return floor(t) - liq_pre(t)


def need_reported(t):
    """The step's reported need: in a decision month under buffer use 'margin', with the
    buffer held after the decision."""
    if margin and isdec()[t]:
        x = floor(t) + hbd()[t] - liq_before(t)
        y = floor(t) - liq_pre(t)
        return y if y > x else x
    return need(t)


# ---- the month's plan and its application

def plan(t):
    pre(t)
    if isdec()[t]:
        return nk.k_plan(bk, b, t)
    if need(t) > 0:
        nk.k_fund(bk, b, t, need(t))
        return 3
    if tpk()[t] == 2:
        return nk.k_plan(bk, b, t)
    return nk.k_none(bk, b, t)


def closed(t):
    plan(t)
    return nk.k_close(bk, b, t)


def tcash(k, t):
    plan(t)
    return nk.k_tc(bk, b, t, k)


def conv(k, t):
    plan(t)
    return nk.k_conv(bk, b, t, k)


def sale_haircut(k, t):
    plan(t)
    return nk.k_hl(bk, b, t, k)


def kind(t):
    plan(t)
    return nk.k_kind(bk, b, t)


def fund_cost(t):
    plan(t)
    return nk.k_fcost(bk, b, t)


# ---- after the trades

def mtm_post(n, t):
    closed(t)
    return nk.k_mtm_post(bk, b, t, n)


def coll(n, t):
    return mtm_post(n, t) / fxf()[(t + 1) * C + csa_ccy()[n]]


def vm(n, t):
    return coll(n, t) - coll_pre(n, t)


def pre_sweep(k, t):
    s = 0.0
    for n in range(NS):
        if csa_ccy()[n] == k:
            s = s + vm(n, t)
    return cash_pre(k, t) + (tcash(k, t) + conv(k, t)) + s


def sweep(k, t):
    if not sweep_on:
        return 0.0
    if k == REP:
        s = 0.0
        for j in range(C):
            if j != REP and pre_sweep(j, t) != 0.0:
                usd = pre_sweep(j, t) * fxf()[(t + 1) * C + j]
                s = s + (usd - (usd if usd > 0 else -usd) * fx_cost)
        return s
    if pre_sweep(k, t) != 0.0:
        return 0.0 + (-pre_sweep(k, t))
    return 0.0


def cash(k, t):
    return pre_sweep(k, t) + sweep(k, t)


def mv(t):
    closed(t)
    return nk.k_mv(bk, b, t)


def collf(t):
    s = 0.0
    for n in range(NS):
        s += coll(n, t) * fxf()[(t + 1) * C + csa_ccy()[n]]
    return s


def cash_rep(t):
    s = 0.0
    for k in range(C):
        s = nk.fma3(cash(k, t), fxf()[(t + 1) * C + k], s)
    return s


def value(t):
    return cash_rep(t) + mv(t) - collf(t)


# ---- the book's monthly aggregates

def class_value(g, t):
    closed(t)
    return nk.k_class_value(bk, b, t, g)


def ccy_value(k, t):
    closed(t)
    return nk.k_ccy_value(bk, b, t, k)


def enc_value(t):
    closed(t)
    return nk.k_enc_value(bk, b, t)


def sold(t):
    closed(t)
    return nk.k_sold(bk, b, t)


def cohorts(t):
    closed(t)
    return nk.k_ncoh(bk, b, t)


def rows(t):
    closed(t)
    return nk.k_nrows(bk, b, t)


def held(t):
    closed(t)
    return nk.k_nheld(bk, b, t)


# ---- per-instrument detail on request

def coh_id(j, t):
    closed(t)
    return nk.k_coh_id(bk, b, t, j)


def coh_n(j, t):
    closed(t)
    return nk.k_coh_n(bk, b, t, j)


def units(j, r, t):
    closed(t)
    return nk.k_units(bk, b, t, j, r)


def value_i(j, r, t):
    closed(t)
    return nk.k_value_i(bk, b, t, j, r)


# ---- data arrays: a zero-argument Cell per array Reference (``<name>_a``)

def acc():
    return acc_a


def pay():
    return pay_a


def fxf():
    return fxf_a


def isdec():
    return isdec_a


def tpk():
    return tpk_a


def lastdec():
    return lastdec_a


def hb():
    return hb_a


def hbd():
    return hbd_a


def csa_ccy():
    return csa_ccy_a


def csa_rate():
    return csa_rate_a


def coll0():
    return coll0_a
