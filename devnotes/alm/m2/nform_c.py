"""N1 form C: the simple policy's month as modelx Cells with per-instrument state as Cells (the
DV01 SEC pattern applied to instruments).

Imported as a Space (``new_space_from_module``) of an ItemSpace ``Run[r]`` (one item per run).
Instruments have a fixed index i over the path's universe: the opening book's rows
0 .. nopen - 1, then one slot per decision j and rating class g at nopen + j * G + g, the new
issue that decision buys in that class (zero units before the decision, and always if it buys
none).  Per instrument and month: ``units(i, t)`` (after month t), ``trade(i, t)``,
``pv_u / pvc_u / pvd_u(i, t)`` (per-unit values: one native call into ``nkern.kbook``, which
values the instrument's cash flows once per path and month and keeps the result in the path's
table).  Receipts per unit of a leg and leg values are read from the kernel (``t_R``,
``t_lv``).  Everything else -- receipts, margin, values, the decision's class sums and factors,
the new-issue choice, the funding factor, trade cash -- is in these formulas, as loops over i.

References (``nalm.build_c``): those of form K's month layer, and nopen, NU, G, wopen, dmon,
cand_lo, cand, roff, gcls, ghs, glp, gcash, gnet, gdc (by global row = roff[book] + row),
gpk_lo (global row -> first global leg), ge_ratio, ge_ccy, ge_der (by global leg), date
[(t + 1)], tol, DPM; per item: r.  Each array is the Reference ``<name>_a``, read through
the zero-argument Cell ``<name>()`` (end of the module).
"""


def target():
    return amounts[r] if amounts[r] > 0 else ratio * liab0


# ---- instruments

def book(i):
    return 0 if i < nopen else 1 + (i - nopen) // G


def birth(i):
    return -1 if i < nopen else dmon()[(i - nopen) // G]


def grow(i):
    """Global row of instrument i (-1: a slot whose decision bought nothing in its class)."""
    if i < nopen:
        return i
    j = (i - nopen) // G
    c = newsel((i - nopen) % G, dmon()[j])
    if c < 0:
        return -1
    return roff()[1 + j] + cand()[cand_lo()[j] + c]


def prow(i):
    return grow(i) - roff()[book(i)]


def pv_u(i, t):
    return nk.t_pv(tb, book(i), prow(i), t)


def pvc_u(i, t):
    return nk.t_pvc(tb, book(i), prow(i), t)


def pvd_u(i, t):
    return nk.t_pvd(tb, book(i), prow(i), t)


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
        if grow(i) < 0:
            return 0.0
    if glp()[grow(i)] <= date()[t + 1]:
        return 0.0
    p0 = units(i, t - 1)
    x = trade(i, t)
    u = p0 + x
    if p0 != 0.0 and ((x < 0 and p0 > 0) or (x > 0 and p0 < 0)):
        if abs(u) <= 1e-9 * (abs(p0) if abs(p0) > 1.0 else 1.0):
            return 0.0
    return u


def trade(i, t):
    if isdec()[t]:
        if i >= nopen and birth(i) == t:
            if grow(i) < 0:
                return 0.0
            g = (i - nopen) % G
            return xf(g, t) / pvc_u(i, t)
        if units(i, t - 1) > 0 and gcash()[grow(i)] and glp()[grow(i)] > date()[t + 1]:
            return units(i, t - 1) * (fct(gcls()[grow(i)], t) - 1.0)
        return 0.0
    s = fs(t)
    if s > 0:
        u = units(i, t - 1)
        if u > 0 and glp()[grow(i)] > date()[t + 1] and pvc_u(i, t) > 0:
            return -(s if s <= 1.0 else 1.0) * u
    return 0.0


# ---- the month before trades (loops over instruments)

def receipts(k, t):
    s = 0.0
    for i in range(NU):
        u = units(i, t - 1)
        if u != 0.0:
            g = grow(i)
            for e in range(gpk_lo()[g], gpk_lo()[g + 1]):
                if ge_ccy()[e] == k:
                    s += (ge_ratio()[e] * u) * nk.t_R(tb, book(i), prow(i), e - gpk_lo()[g], t)
    return s


def mtm_pre(n, t):
    s = 0.0
    for i in range(NU):
        u = units(i, t - 1)
        if u != 0.0 and gnet()[grow(i)] == n:
            s += u * pvd_u(i, t)
    return s


def vsum_pre(t):
    s = 0.0
    for i in range(NU):
        u = units(i, t - 1)
        if u != 0.0:
            s += u * pv_u(i, t)
    return s


def coll_open(n):
    s = 0.0
    for i in range(nopen):
        if gnet()[i] == n:
            s += units0(i) * nk.t_pvd(tb, 0, i, -1)
    return s / fxf()[csa_ccy()[n]]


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


def value_pre(t):
    s = 0.0
    for k in range(C):
        s += cash_pre(k, t) * fxf()[(t + 1) * C + k]
    for n in range(NS):
        s -= coll_pre(n, t) * fxf()[(t + 1) * C + csa_ccy()[n]]
    return s + vsum_pre(t)


def floor(t):
    x = operating_cash * value_pre(t)
    return x if x > min_cash else min_cash


def need(t):
    return floor(t) - liq_pre(t)


# ---- the decision (fixed proportions; fixedprop2.rebalance)

def hcls(g, t):
    """Value held of class g that can trade (cash instruments held long, not matured)."""
    s = 0.0
    for i in range(NU):
        if units(i, t - 1) > 0 and gcash()[grow(i)] and glp()[grow(i)] > date()[t + 1] \
                and gcls()[grow(i)] == g:
            s += units(i, t - 1) * pvc_u(i, t)
    return s


def hsv(g, t):
    s = 0.0
    for i in range(NU):
        if units(i, t - 1) > 0 and gcash()[grow(i)] and glp()[grow(i)] > date()[t + 1] \
                and gcls()[grow(i)] == g:
            s += units(i, t - 1) * pvc_u(i, t) * ghs()[grow(i)]
    return s


def lvs(g, t):
    s = 0.0
    for i in range(NU):
        if units(i, t - 1) > 0 and gcash()[grow(i)] and glp()[grow(i)] > date()[t + 1] \
                and gcls()[grow(i)] == g:
            s += units(i, t - 1) * pvc_u(i, t) * ((glp()[grow(i)] - date()[t + 1]) / DPM)
    return s


def at(g, t):
    for i in range(NU):
        if units(i, t - 1) > 0 and gcash()[grow(i)] and glp()[grow(i)] > date()[t + 1] \
                and gcls()[grow(i)] == g:
            v = units(i, t - 1) * pvc_u(i, t)
            if abs((glp()[grow(i)] - date()[t + 1]) / DPM - tau(g)) <= tol and v > 0:
                return 1
    return 0


def hsum(t):
    return ((hcls(0, t) + hcls(1, t)) + (hcls(2, t) + hcls(3, t))) + \
        ((hcls(4, t) + hcls(5, t)) + (hcls(6, t) + hcls(7, t))) + hcls(8, t)


def w(g):
    return hcls(g, dmon()[0]) / hsum(dmon()[0])


def tau(g):
    h = hcls(g, dmon()[0])
    return lvs(g, dmon()[0]) / h if h > 0 else 0.0


def hsbar(g, t):
    h = hcls(g, t)
    return hsv(g, t) / h if h > 0 else 0.0


def newc(g, t):
    """The eligible candidate of class g whose life is nearest the class's wanted tenor."""
    j = dec()[t]
    best = -1
    dmin = 0.0
    for kk in range(cand_lo()[j], cand_lo()[j + 1]):
        gr = roff()[1 + j] + cand()[kk]
        if gcls()[gr] == g:
            d = abs((glp()[gr] - date()[t + 1]) / DPM - tau(g))
            if best < 0 or d < dmin:
                best = kk - cand_lo()[j]
                dmin = d
    return best


def xit(g, it, t):
    return w(g) * (hsum(t) + xx(it, t)) - hcls(g, t)


def buyit(g, it, t):
    return xit(g, it, t) > 0 and not at(g, t) and newc(g, t) >= 0


def hsk(g, it, t):
    if buyit(g, it, t):
        j = dec()[t]
        return ghs()[roff()[1 + j] + cand()[cand_lo()[j] + newc(g, t)]]
    return hsbar(g, t)


def xx(it, t):
    """The net purchase after costs, iterated (it = 0 .. 4)."""
    if it == 0:
        return liq_pre(t) - floor(t)
    s = 0.0
    for g in range(G):
        s += hsk(g, it - 1, t) * abs(xit(g, it - 1, t))
    return liq_pre(t) - floor(t) - s - fx_cost * abs(xx(it - 1, t))


def xf(g, t):
    x = xit(g, 4, t)
    cap = -hcls(g, t)
    return cap if x < cap else x


def buy(g, t):
    return xf(g, t) > 0 and not at(g, t) and newc(g, t) >= 0


def newsel(g, t):
    return newc(g, t) if buy(g, t) else -1


def fct(g, t):
    h = hcls(g, t)
    if h > 0 and not buy(g, t):
        return 1.0 + xf(g, t) / h
    return 1.0


# ---- funding (pro rata)

def fnet(t):
    s = 0.0
    for i in range(NU):
        u = units(i, t - 1)
        if u > 0 and glp()[grow(i)] > date()[t + 1] and pvc_u(i, t) > 0:
            s += u * pvc_u(i, t) * (1.0 - ghs()[grow(i)])
    return s


def fs(t):
    if isdec()[t]:
        return 0.0
    nd = need(t)
    if nd > 0:
        nt = fnet(t)
        return nd * (1.0 + fx_cost) / nt if nt > 0 else 0.0
    return 0.0


# ---- trade cash and closing

def cost(t):
    if not isdec()[t] and fs(t) <= 0:
        return 0.0
    s = 0.0
    for i in range(NU):
        x = trade(i, t)
        if x != 0.0:
            s += abs(x * pvc_u(i, t)) * ghs()[grow(i)]
    return s


def tcash(k, t):
    if not isdec()[t] and fs(t) <= 0:
        return 0.0
    s = 0.0
    for i in range(NU):
        x = trade(i, t)
        if x != 0.0:
            g = grow(i)
            for e in range(gpk_lo()[g], gpk_lo()[g + 1]):
                if ge_der()[e]:
                    lc = ge_ccy()[e]
                    d = gdc()[g] if gdc()[g] >= 0 else lc
                    if d == k:
                        s -= x * ge_ratio()[e] * nk.t_lv(tb, book(i), prow(i), e - gpk_lo()[g], t) \
                            * fxf()[(t + 1) * C + lc] / fxf()[(t + 1) * C + d]
                elif ge_ccy()[e] == k:
                    s -= (ge_ratio()[e] * x) * nk.t_lv(tb, book(i), prow(i), e - gpk_lo()[g], t)
    if k == REP:
        s -= cost(t)
    return s


def mtm_post(n, t):
    s = 0.0
    for i in range(NU):
        u = units(i, t)
        if u != 0.0 and gnet()[grow(i)] == n:
            s += u * pvd_u(i, t)
    return s


def mv(t):
    s = 0.0
    for i in range(NU):
        u = units(i, t)
        if u != 0.0:
            s += u * pv_u(i, t)
    return s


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
                s = s + (usd - abs(usd) * fx_cost)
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


# ---- outputs read after a run (same names as form K's detail Cells)

def value_i(i, t):
    return units(i, t) * pv_u(i, t) if units(i, t) != 0.0 else 0.0


def trade_i(i, t):
    return trade(i, t)


def class_value(g, t):
    s = 0.0
    for i in range(NU):
        u = units(i, t)
        if u != 0.0 and gcls()[grow(i)] == g:
            s += u * pv_u(i, t)
    return s


def sold(t):
    s = 0.0
    for i in range(NU):
        x = trade(i, t)
        if x < 0:
            s -= x * pvc_u(i, t)
    return s


def buy_x(g, t):
    return xf(g, t)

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


def wopen():
    return wopen_a


def dmon():
    return dmon_a


def dec():
    return dec_a


def cand_lo():
    return cand_lo_a


def cand():
    return cand_a


def roff():
    return roff_a


def gcls():
    return gcls_a


def ghs():
    return ghs_a


def glp():
    return glp_a


def gcash():
    return gcash_a


def gdc():
    return gdc_a


def gnet():
    return gnet_a


def gpk_lo():
    return gpk_lo_a


def ge_ratio():
    return ge_ratio_a


def ge_ccy():
    return ge_ccy_a


def ge_der():
    return ge_der_a


def date():
    return date_a
