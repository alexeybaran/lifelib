"""W14: the month of a run as modelx Cells -- W0's ``w0form`` with a forward start: when the
path item says ``v0`` > 0 the run starts at month ``v0`` from the state of the outer run after
month v0 - 1 (``nk.k_open_from``: its units times ``lam``; cash and collateral ``st_cash`` /
``st_coll`` times ``lam``), and months before v0 are not the run's.  With ``v0`` = 0 every Cell
is W0's, the same arithmetic.

W0: the month of a run as modelx Cells -- the base asset model's run (``w0alm``); the book is
kernel-owned state (``nkern.kreal``, the real-state kernel).

Imported as a Space (``new_space_from_module``) of the ItemSpace ``Run[p, b]``: one item per run,
path p and opening amount b (b = 0: the path's own amount; a Bermuda trial is a new item); the
item formula gives it its own kernel book ``bk = WB(Path[p].tb, p, b)`` and copies the path
item's run values (read-only scalars and arrays, the liability link's payments and PV).  Every
kernel call passes the item's key (p, b): a book shared by two items raises.

W1's Cells (``nform_w1``: the step's month on its real state -- cash by currency, collateral by
netting set, receipts and their haircut, margin, liquidity, operating base, floor, funding need,
trade cash, FX conversions, sweep, value, the book's aggregates and per-instrument detail) with:
the decision made natively by the simple fixed-proportions policy when the path says so
(``pol`` = 1: ``nk.k_decide``, N1/N2's fixedprop2 on the real-state registry; its pro-rata
funding is the path table's fund mode) or replayed from W1's tape (``pol`` = 0: ``nk.k_plan``);
the liability payments read through the link (``liab(t)``, N3) in place of a captured array.

Sums follow Milestone I's order (``a @ f`` of currency vectors as ``nk.fma3`` chains, sums over
netting sets in order) or plain order after ``nk.set_plain(1)``.  C < 16 and NS < 8.

References: static -- nk, WB, C, NS, REP, Path (the path Space); per item (copied from the path
item ``Path[p]``) -- bk, pol, fx_cost, min_cash, operating_cash, ob_dec, margin, sweep_on,
cash0, has_coll0, target0, liab_pv0, and the arrays (``<name>_a``, read through the Cell
``<name>()``): acc()[t * C + k], fxf()[(t + 1) * C + k] (t = -1 .. T - 1), isdec()[t],
tpk()[t] (tape: 1 decision, 2 reinvestment, 3 funding), lastdec()[t], hb()[t] / hbd()[t],
csa_ccy()[n], csa_rate()[n], coll0()[n], lpay()[t].
"""


# ---- opening

def target():
    """The opening amount: the item's b, or (b = 0) the path's (ratio x the liability PV of the
    link, or the tape's target)."""
    return b if b > 0 else target0


def opened():
    if v0 > 0:
        return nk.k_open_from(bk, p, b, sbk, v0, lam)
    return nk.k_open(bk, p, b, target(), cash0)


def mtm_open(n):
    opened()
    return nk.k_mtm_open(bk, p, b, n)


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
    return nk.k_cash_open(bk, p, b, k) + s


def value_open():
    s = 0.0
    for k in range(C):
        s = nk.fma3(cash_open(k), fxf()[k], s)
    c = 0.0
    for n in range(NS):
        c += coll_open(n) * fxf()[csa_ccy()[n]]
    opened()
    return s + nk.k_mv_open(bk, p, b) - c


# ---- month t before trades

def pre(t):
    if t > v0:
        closed(t - 1)
    else:
        opened()
    return nk.k_pre(bk, p, b, t)


def receipts(k, t):
    pre(t)
    return nk.k_rec(bk, p, b, t, k)


def rec_lost(k, t):
    pre(t)
    return nk.k_lost(bk, p, b, t, k)


def mtm_pre(n, t):
    pre(t)
    return nk.k_mtm_pre(bk, p, b, t, n)


def cash_prev(k, t):
    if t > v0:
        return cash(k, t - 1)
    if v0 > 0:
        return st_cash()[k] * lam
    return cash_open(k)


def coll_prev(n, t):
    if t > v0:
        return coll(n, t - 1)
    if v0 > 0:
        return st_coll()[n] * lam
    return coll_open(n)


def cash_pre(k, t):
    return cash_prev(k, t) * acc()[t * C + k] + receipts(k, t) - (liab(t) if k == REP else 0.0)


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
    return nk.k_vpre(bk, p, b, t, cashf_pre(t) - collf_pre(t))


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
        if pol == 1:
            return nk.k_decide(bk, p, b, t, liq_pre(t), floor(t))
        return nk.k_plan(bk, p, b, t)
    if need(t) > 0:
        nk.k_fund(bk, p, b, t, need(t))
        return 3
    if tpk()[t] == 2:
        return nk.k_plan(bk, p, b, t)
    return nk.k_none(bk, p, b, t)


def closed(t):
    plan(t)
    return nk.k_close(bk, p, b, t)


def tcash(k, t):
    plan(t)
    return nk.k_tc(bk, p, b, t, k)


def conv(k, t):
    plan(t)
    return nk.k_conv(bk, p, b, t, k)


def sale_haircut(k, t):
    plan(t)
    return nk.k_hl(bk, p, b, t, k)


def kind(t):
    plan(t)
    return nk.k_kind(bk, p, b, t)


def fund_cost(t):
    plan(t)
    return nk.k_fcost(bk, p, b, t)


def fund_s(t):
    """The month's funding: the simple policy's pro-rata factor s, or the liquidity raised by
    Milestone I's sale."""
    plan(t)
    return nk.k_raised(bk, p, b, t)


def buy_x(g, t):
    """The simple policy's net purchase of rating class g at decision month t."""
    plan(t)
    return nk.k_x(bk, p, b, t, g)


# ---- after the trades

def mtm_post(n, t):
    closed(t)
    return nk.k_mtm_post(bk, p, b, t, n)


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
    return nk.k_mv(bk, p, b, t)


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
    return nk.k_class_value(bk, p, b, t, g)


def ccy_value(k, t):
    closed(t)
    return nk.k_ccy_value(bk, p, b, t, k)


def enc_value(t):
    closed(t)
    return nk.k_enc_value(bk, p, b, t)


def sold(t):
    closed(t)
    return nk.k_sold(bk, p, b, t)


def cohorts(t):
    closed(t)
    return nk.k_ncoh(bk, p, b, t)


def rows(t):
    closed(t)
    return nk.k_nrows(bk, p, b, t)


def held(t):
    closed(t)
    return nk.k_nheld(bk, p, b, t)


# ---- per-instrument detail on request

def coh_id(j, t):
    closed(t)
    return nk.k_coh_id(bk, p, b, t, j)


def coh_n(j, t):
    closed(t)
    return nk.k_coh_n(bk, p, b, t, j)


def units(j, r, t):
    closed(t)
    return nk.k_units(bk, p, b, t, j, r)


def value_i(j, r, t):
    closed(t)
    return nk.k_value_i(bk, p, b, t, j, r)


# ---- data arrays: a zero-argument Cell per array Reference (``<name>_a``)

def acc():
    return acc_a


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


def st_cash():
    """A forward start: cash by currency after the outer run's month v0 - 1 (unscaled)."""
    return st_cash_a


def st_coll():
    """A forward start: collateral by netting set after the outer run's month v0 - 1."""
    return st_coll_a


def lpay():
    """The path's liability payments by month (the link's array, read once per run)."""
    return lpay_a


# ---- the liability link (the path item's, read when the item is made)

def liab_pv():
    """The liability PV at the valuation date on this path."""
    return liab_pv0


def liab(t):
    """Liability payment of month t, in the reporting currency (cash paid > 0)."""
    return lpay()[t]
