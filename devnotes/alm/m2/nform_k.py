"""N1 form K: the simple policy's month as modelx Cells; the book is kernel-owned state.

Imported as a Space (``new_space_from_module``) of an ItemSpace ``Run[r]``: one item per run
(trial r), whose formula gives it its own kernel book ``bk = KB(tb)`` and its opening amount.
Every scalar of the month (cash and collateral by currency and netting set, liquidity, floor,
funding need, values) is a Cell here; each Cell that needs the book makes one native call into
``nkern.kbook`` (``nk``), which holds the instruments' units by month and loops over rows.
Per-instrument figures are read from the kernel through detail Cells (``units``, ``value_i``,
``trade_i``, ``class_value``).

References (set by ``nalm.build_k``): nk, tb, C, NS, REP, fx_cost, min_cash, operating_cash,
sweep_on, ratio, liab0, cash0, amounts, acc()[t * C + k], pay()[t * C + k], fxf()[(t + 1) * C + k]
(t = -1 .. T - 1), isdec()[t], csa_ccy()[n], csa_rate()[n]; per item: bk, r.
C = 2 currencies (``dot2``: NumPy's ``a @ b`` of 2-vectors).
"""


def target():
    return amounts[r] if amounts[r] > 0 else ratio * liab0


def opened():
    return nk.k_open(bk, target(), cash0)


def coll_open(n):
    opened()
    return nk.k_mtm_open(bk, n) / fxf()[csa_ccy()[n]]


def cash_open(k):
    s = 0.0
    for n in range(NS):
        if csa_ccy()[n] == k:
            s = s + coll_open(n)
    return (cash0 if k == REP else 0.0) + s


def pre(t):
    if t > 0:
        closed(t - 1)
    else:
        opened()
    return nk.k_pre(bk, t)


def receipts(k, t):
    pre(t)
    return nk.k_rec(bk, t, k)


def mtm_pre(n, t):
    pre(t)
    return nk.k_mtm_pre(bk, t, n)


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


def collf_pre(t):
    s = 0.0
    for n in range(NS):
        s += coll_pre(n, t) * fxf()[(t + 1) * C + csa_ccy()[n]]
    return s


def value_pre(t):
    pre(t)
    return nk.k_vpre(bk, t, nk.dot2(cash_pre(0, t), cash_pre(1, t), fxf()[(t + 1) * C],
                                    fxf()[(t + 1) * C + 1]) - collf_pre(t))


def floor(t):
    x = operating_cash * value_pre(t)
    return x if x > min_cash else min_cash


def need(t):
    return floor(t) - liq_pre(t)


def trades(t):
    if isdec()[t]:
        return nk.k_decide(bk, t, liq_pre(t), floor(t), fx_cost)
    return 0.0


def fund(t):
    if isdec()[t]:
        return 0.0
    if need(t) > 0:
        return nk.k_fund(bk, t, need(t), fx_cost)
    return 0.0


def closed(t):
    trades(t)
    fund(t)
    return nk.k_close(bk, t)


def tcash(k, t):
    trades(t)
    fund(t)
    return nk.k_tc(bk, t, k)


def mtm_post(n, t):
    closed(t)
    return nk.k_mtm_post(bk, t, n)


def coll(n, t):
    return mtm_post(n, t) / fxf()[(t + 1) * C + csa_ccy()[n]]


def vm(n, t):
    return coll(n, t) - coll_pre(n, t)


def pre_sweep(k, t):
    s = 0.0
    for n in range(NS):
        if csa_ccy()[n] == k:
            s = s + vm(n, t)
    return cash_pre(k, t) + (tcash(k, t) + 0.0) + s


def sweep(k, t):
    if not sweep_on:
        return 0.0
    if k == REP:
        s = 0.0
        for j in range(C):
            if j != REP and pre_sweep(j, t) != 0.0:
                usd = pre_sweep(j, t) * fxf()[(t + 1) * C + j]
                s = s + (usd - abs(usd) * fx_cost)
        return s
    if pre_sweep(k, t) != 0.0:
        return 0.0 + (-pre_sweep(k, t))
    return 0.0


def cash(k, t):
    return pre_sweep(k, t) + sweep(k, t)


def mv(t):
    closed(t)
    return nk.k_mv(bk, t)


def collf(t):
    s = 0.0
    for n in range(NS):
        s += coll(n, t) * fxf()[(t + 1) * C + csa_ccy()[n]]
    return s


def cash_rep(t):
    return nk.dot2(cash(0, t), cash(1, t), fxf()[(t + 1) * C], fxf()[(t + 1) * C + 1])


def value(t):
    return cash_rep(t) + mv(t) - collf(t)


# ---- detail on request: reads of kernel rows through Cells

def units(i, t):
    closed(t)
    return nk.k_units(bk, i, t)


def value_i(i, t):
    closed(t)
    return nk.k_value_i(bk, i, t)


def trade_i(i, t):
    trades(t)
    fund(t)
    return nk.k_trade_i(bk, i, t)


def class_value(g, t):
    closed(t)
    return nk.k_class_value(bk, g, t)


def sold(t):
    fund(t)
    return nk.k_sold(bk, t)


def buy_x(g, t):
    trades(t)
    return nk.k_x(bk, t, g)


def cohorts(t):
    closed(t)
    return nk.k_ncoh(bk, t)

# ---- data arrays: a zero-argument Cell per array Reference (``<name>_a``).  The compiled model
# holds the array per item as a typed memoryview and reads elements natively; a subscripted
# array Reference would be a Python subscript returning a numpy scalar.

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
