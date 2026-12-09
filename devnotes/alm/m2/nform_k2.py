"""N2 form K: the simple policy's month as modelx Cells; the book is kernel-owned state.

N1's ``nform_k`` with three changes: the item's parameter is the opening amount ``b`` (``Run[b]``,
b = 0: ratio x liabilities), a trial of the Bermuda solve being one item; the book is made with
the item's key and every kernel call passes it (``nk.k_*(bk, b, ...)``), so that a book shared
by two items, or a missing book (path table not attached), raises a Python error instead of
computing wrong months or reading freed memory; ``sweep`` writes the
absolute value as a comparison (``abs`` of a C double made its sum a Python object).

Imported as a Space (``new_space_from_module``) of an ItemSpace ``Run[b]``: one item per run,
whose formula gives it its own kernel book ``bk = KB(tb, b)``.
Every scalar of the month (cash and collateral by currency and netting set, liquidity, floor,
funding need, values) is a Cell here; each Cell that needs the book makes one native call into
``nkern.kbook`` (``nk``), which holds the instruments' units by month and loops over rows.
Per-instrument figures are read from the kernel through detail Cells (``units``, ``value_i``,
``trade_i``, ``class_value``).

References (set by ``nalm2.build``): nk, tb, C, NS, REP, fx_cost, min_cash, operating_cash,
sweep_on, ratio, liab0, cash0, acc()[t * C + k], pay()[t * C + k], fxf()[(t + 1) * C + k]
(t = -1 .. T - 1), isdec()[t], csa_ccy()[n], csa_rate()[n]; per item: bk, b.
C = 2 currencies (``dot2``: NumPy's ``a @ b`` of 2-vectors).
"""


def target():
    return b if b > 0 else ratio * liab0


def opened():
    return nk.k_open(bk, b, target(), cash0)


def coll_open(n):
    opened()
    return nk.k_mtm_open(bk, b, n) / fxf()[csa_ccy()[n]]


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
    return nk.k_pre(bk, b, t)


def receipts(k, t):
    pre(t)
    return nk.k_rec(bk, b, t, k)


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


def collf_pre(t):
    s = 0.0
    for n in range(NS):
        s += coll_pre(n, t) * fxf()[(t + 1) * C + csa_ccy()[n]]
    return s


def value_pre(t):
    pre(t)
    return nk.k_vpre(bk, b, t, nk.dot2(cash_pre(0, t), cash_pre(1, t), fxf()[(t + 1) * C],
                                    fxf()[(t + 1) * C + 1]) - collf_pre(t))


def floor(t):
    x = operating_cash * value_pre(t)
    return x if x > min_cash else min_cash


def need(t):
    return floor(t) - liq_pre(t)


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
    return nk.dot2(cash(0, t), cash(1, t), fxf()[(t + 1) * C], fxf()[(t + 1) * C + 1])


def value(t):
    return cash_rep(t) + mv(t) - collf(t)


# ---- detail on request: reads of kernel rows through Cells

def units(i, t):
    closed(t)
    return nk.k_units(bk, b, i, t)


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
    fund(t)
    return nk.k_sold(bk, b, t)


def buy_x(g, t):
    trades(t)
    return nk.k_x(bk, b, t, g)


def cohorts(t):
    closed(t)
    return nk.k_ncoh(bk, b, t)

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
