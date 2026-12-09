"""W6 form C, timing build: ``nform_cb`` (the same Cells, the same text) plus the Cell
``tstage(t)``, which evaluates month t's Cells part by part in the order of their precedents,
reading a native clock (``nk.clock_ns``) between parts and adding each part's nanoseconds to a
native counter (``nk.cnt_add``).  Driven month by month (``tstage(t)`` for t = 0 .. 599); the
run's results are those of ``nform_cb``.  Parts (counter index):

0 valuation: per-unit values (``pv_u``, and ``pvd_u`` of rows with a netting set) of the
  instruments held before trades;
1 receipts and margin before trades: ``receipts``, ``mtm_pre``, ``vsum_pre``;
2 month layer before trades: ``need`` and its precedents (cash and collateral roll-forward,
  liquidity, value before trades, floor);
3 decision and funding: at a decision ``xf``, ``fct``, ``buy`` of every class and ``nq`` (with
  the class sums, candidates and the iteration; per-unit ``pvc_u`` read there); else ``fs``;
4 book update and trade cash: ``units(i, t)`` of the instruments that can be held after t (with
  ``trade``), ``cost``, ``tcash``;
5 receipts and margin after trades: ``mtm_post``, ``mv``;
6 month layer after trades: ``value`` and its precedents (collateral, margin, sweep, cash).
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


# ---- instruments: i < nopen the opening book's rows; i = nopen + q the q-th new issue, in
# purchase order (decision month ascending, class ascending within a decision)

def nbuy(j):
    """New issues bought by decision j (one per class bought)."""
    t = dmon()[j]
    n = 0
    for g in range(G):
        n += buy(g, t)
    return n


def qlo(j):
    """Purchase index q of decision j's first new issue."""
    return 0 if j == 0 else qlo(j - 1) + nbuy(j - 1)


def nq(t):
    """New issues bought by the end of month t."""
    if t < 0:
        return 0
    if isdec()[t]:
        return nq(t - 1) + nbuy(dec()[t])
    return nq(t - 1)


def qdec(q):
    """Decision that bought new issue q."""
    for j in range(ND):
        if q < qlo(j) + nbuy(j):
            return j
    return ND


def qcls(q):
    """Rating class of new issue q."""
    j = qdec(q)
    m = q - qlo(j)
    for g in range(G):
        if buy(g, dmon()[j]) == 1:
            if m == 0:
                return g
            m -= 1
    return G


def qrow(q):
    """Global row of new issue q (its row in decision qdec(q)'s pool)."""
    j = qdec(q)
    return roff()[1 + j] + cand()[cand_lo()[j] + newc(qcls(q), dmon()[j])]


def grow(i):
    return i if i < nopen else qrow(i - nopen)


def book(i):
    return 0 if i < nopen else 1 + qdec(i - nopen)


def prow(i):
    return i if i < nopen else qrow(i - nopen) - roff()[1 + qdec(i - nopen)]


def birth(i):
    """Decision month of a new issue."""
    return dmon()[qdec(i - nopen)]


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
            return xf(qcls(i - nopen), t) / pvc_u(i, t)
        u = units(i, t - 1)
        g = grow(i)
        if u > 0 and gcash()[g] and glp()[g] > date()[t + 1]:
            return u * (fct(gcls()[g], t) - 1.0)
        return 0.0
    s = fs(t)
    if s > 0:
        u = units(i, t - 1)
        g = grow(i)
        if u > 0 and glp()[g] > date()[t + 1] and pvc_u(i, t) > 0:
            return -(s if s <= 1.0 else 1.0) * u
    return 0.0


# ---- sums over the instruments held before month t's trades: the path's list of opening rows
# that can be held after t - 1 (oal), then the new issues bought by then, skipping those matured

def coll_open(n):
    s = 0.0
    for i in range(nopen):
        if gnet()[i] == n:
            s += units0(i) * pvd_u(i, -1)
    return s / fxf()[csa_ccy()[n]]


def receipts(k, t):
    s = 0.0
    lo = oal_lo()[t]
    no = oal_lo()[t + 1] - lo
    for m in range(no + nq(t - 1)):
        i = oal()[lo + m] if m < no else nopen + m - no
        g = grow(i)
        if i >= nopen and glp()[g] <= date()[t]:
            continue
        u = units(i, t - 1)
        if u != 0.0:
            for e in range(gpk_lo()[g], gpk_lo()[g + 1]):
                if ge_ccy()[e] == k:
                    s += (ge_ratio()[e] * u) * nk.t_R(tb, book(i), prow(i), e - gpk_lo()[g], t)
    return s


def mtm_pre(n, t):
    s = 0.0
    lo = oal_lo()[t]
    no = oal_lo()[t + 1] - lo
    for m in range(no + nq(t - 1)):
        i = oal()[lo + m] if m < no else nopen + m - no
        g = grow(i)
        if i >= nopen and glp()[g] <= date()[t]:
            continue
        u = units(i, t - 1)
        if u != 0.0 and gnet()[g] == n:
            s += u * pvd_u(i, t)
    return s


def vsum_pre(t):
    s = 0.0
    lo = oal_lo()[t]
    no = oal_lo()[t + 1] - lo
    for m in range(no + nq(t - 1)):
        i = oal()[lo + m] if m < no else nopen + m - no
        if i >= nopen and glp()[grow(i)] <= date()[t]:
            continue
        u = units(i, t - 1)
        if u != 0.0:
            s += u * pv_u(i, t)
    return s


# ---- the decision (fixed proportions): class sums over the rows that can trade (cash
# instruments held long, not maturing), index order

def hcls(g, t):
    s = 0.0
    lo = oal_lo()[t]
    no = oal_lo()[t + 1] - lo
    for m in range(no + nq(t - 1)):
        i = oal()[lo + m] if m < no else nopen + m - no
        r = grow(i)
        if i >= nopen and glp()[r] <= date()[t]:
            continue
        u = units(i, t - 1)
        if u > 0 and gcash()[r] and glp()[r] > date()[t + 1] and gcls()[r] == g:
            s += u * pvc_u(i, t)
    return s


def hsv(g, t):
    s = 0.0
    lo = oal_lo()[t]
    no = oal_lo()[t + 1] - lo
    for m in range(no + nq(t - 1)):
        i = oal()[lo + m] if m < no else nopen + m - no
        r = grow(i)
        if i >= nopen and glp()[r] <= date()[t]:
            continue
        u = units(i, t - 1)
        if u > 0 and gcash()[r] and glp()[r] > date()[t + 1] and gcls()[r] == g:
            s += (u * pvc_u(i, t)) * ghs()[r]
    return s


def lvs(g, t):
    s = 0.0
    lo = oal_lo()[t]
    no = oal_lo()[t + 1] - lo
    for m in range(no + nq(t - 1)):
        i = oal()[lo + m] if m < no else nopen + m - no
        r = grow(i)
        if i >= nopen and glp()[r] <= date()[t]:
            continue
        u = units(i, t - 1)
        if u > 0 and gcash()[r] and glp()[r] > date()[t + 1] and gcls()[r] == g:
            s += (u * pvc_u(i, t)) * ((glp()[r] - date()[t + 1]) / DPM)
    return s


def at(g, t):
    """1 if a row of class g that can trade has a life within tol of the class's tenor."""
    lo = oal_lo()[t]
    no = oal_lo()[t + 1] - lo
    for m in range(no + nq(t - 1)):
        i = oal()[lo + m] if m < no else nopen + m - no
        r = grow(i)
        if i >= nopen and glp()[r] <= date()[t]:
            continue
        u = units(i, t - 1)
        if u > 0 and gcash()[r] and glp()[r] > date()[t + 1] and gcls()[r] == g:
            v = u * pvc_u(i, t)
            d = (glp()[r] - date()[t + 1]) / DPM - tau(g)
            if (d if d >= 0.0 else -d) <= tol and v > 0:
                return 1
    return 0


def hsum(t):
    s = 0.0
    for g in range(G):
        s += hcls(g, t)
    return s


def w(g):
    return hcls(g, dmon()[0]) / hsum(dmon()[0])


def tau(g):
    h = hcls(g, dmon()[0])
    return lvs(g, dmon()[0]) / h if h > 0 else 0.0


def hsbar(g, t):
    h = hcls(g, t)
    return hsv(g, t) / h if h > 0 else 0.0


def newc(g, t):
    """The eligible candidate of class g whose life is nearest the class's tenor (its position
    in the decision's candidates; NONE if there is none)."""
    j = dec()[t]
    best = NONE
    dmin = 0.0
    for kk in range(cand_lo()[j], cand_lo()[j + 1]):
        r = roff()[1 + j] + cand()[kk]
        if gcls()[r] == g:
            d = (glp()[r] - date()[t + 1]) / DPM - tau(g)
            d = d if d >= 0.0 else -d
            if best == NONE or d < dmin:
                best = kk - cand_lo()[j]
                dmin = d
    return best


def xit(g, it, t):
    return w(g) * (hsum(t) + xx(it, t)) - hcls(g, t)


def buyit(g, it, t):
    return 1 if (xit(g, it, t) > 0 and at(g, t) == 0 and newc(g, t) != NONE) else 0


def hsk(g, it, t):
    if buyit(g, it, t) == 1:
        j = dec()[t]
        return ghs()[roff()[1 + j] + cand()[cand_lo()[j] + newc(g, t)]]
    return hsbar(g, t)


def xx(it, t):
    """The net purchase after costs, iterated (it = 0 .. 4)."""
    if it == 0:
        return liq_pre(t) - floor(t)
    s = 0.0
    for g in range(G):
        y = xit(g, it - 1, t)
        s += hsk(g, it - 1, t) * (y if y >= 0.0 else -y)
    z = xx(it - 1, t)
    return liq_pre(t) - floor(t) - s - fx_cost * (z if z >= 0.0 else -z)


def xf(g, t):
    x = xit(g, 4, t)
    cap = -hcls(g, t)
    return cap if x < cap else x


def buy(g, t):
    return 1 if (xf(g, t) > 0 and at(g, t) == 0 and newc(g, t) != NONE) else 0


def fct(g, t):
    h = hcls(g, t)
    if h > 0 and buy(g, t) == 0:
        return 1.0 + xf(g, t) / h
    return 1.0


# ---- funding (pro rata)

def fnet(t):
    s = 0.0
    lo = oal_lo()[t]
    no = oal_lo()[t + 1] - lo
    for m in range(no + nq(t - 1)):
        i = oal()[lo + m] if m < no else nopen + m - no
        r = grow(i)
        if i >= nopen and glp()[r] <= date()[t]:
            continue
        u = units(i, t - 1)
        if u > 0 and glp()[r] > date()[t + 1]:
            pc = pvc_u(i, t)
            if pc > 0:
                s += (u * pc) * (1.0 - ghs()[r])
    return s


def fs(t):
    if isdec()[t]:
        return 0.0
    nd = need(t)
    if nd > 0:
        nt = fnet(t)
        return nd * (1.0 + fx_cost) / nt if nt > 0 else 0.0
    return 0.0


# ---- trade cash and costs (instruments traded, index order), closing sums

def cost(t):
    lo = oal_lo()[t]
    no = oal_lo()[t + 1] - lo
    s = 0.0
    if isdec()[t]:
        for m in range(no + nq(t - 1)):
            i = oal()[lo + m] if m < no else nopen + m - no
            r = grow(i)
            if i >= nopen and glp()[r] <= date()[t]:
                continue
            u = units(i, t - 1)
            if u > 0 and gcash()[r] and glp()[r] > date()[t + 1]:
                y = (u * pvc_u(i, t)) * (fct(gcls()[r], t) - 1.0)
                s += (y if y >= 0.0 else -y) * ghs()[r]
        for q in range(nq(t - 1), nq(t)):
            x = xf(qcls(q), t)
            s += (x if x >= 0.0 else -x) * ghs()[qrow(q)]
        return s
    f = fs(t)
    if f <= 0:
        return 0.0
    ks = f if f <= 1.0 else 1.0
    for m in range(no + nq(t - 1)):
        i = oal()[lo + m] if m < no else nopen + m - no
        r = grow(i)
        if i >= nopen and glp()[r] <= date()[t]:
            continue
        u = units(i, t - 1)
        if u > 0 and glp()[r] > date()[t + 1]:
            pc = pvc_u(i, t)
            if pc > 0:
                s += (ks * (u * pc)) * ghs()[r]
    return s


def tcash(k, t):
    if not isdec()[t] and fs(t) <= 0:
        return 0.0
    s = 0.0
    lo = oal_lo()[t]
    no = oal_lo()[t + 1] - lo
    for m in range(no + nq(t)):
        i = oal()[lo + m] if m < no else nopen + m - no
        r = grow(i)
        if i >= nopen and glp()[r] <= date()[t]:
            continue
        x = trade(i, t)
        if x != 0.0:
            for e in range(gpk_lo()[r], gpk_lo()[r + 1]):
                if ge_der()[e]:
                    lc = ge_ccy()[e]
                    d = gdc()[r] if gdc()[r] >= 0 else lc
                    if d == k:
                        s -= x * ge_ratio()[e] * nk.t_lv(tb, book(i), prow(i), e - gpk_lo()[r], t) \
                            * fxf()[(t + 1) * C + lc] / fxf()[(t + 1) * C + d]
                elif ge_ccy()[e] == k:
                    s -= (ge_ratio()[e] * x) * nk.t_lv(tb, book(i), prow(i), e - gpk_lo()[r], t)
    if k == REP:
        s -= cost(t)
    return s


def mtm_post(n, t):
    s = 0.0
    lo = oal_lo()[t + 1]
    no = oal_lo()[t + 2] - lo
    for m in range(no + nq(t)):
        i = oal()[lo + m] if m < no else nopen + m - no
        g = grow(i)
        if i >= nopen and glp()[g] <= date()[t + 1]:
            continue
        u = units(i, t)
        if u != 0.0 and gnet()[g] == n:
            s += u * pvd_u(i, t)
    return s


def mv(t):
    s = 0.0
    lo = oal_lo()[t + 1]
    no = oal_lo()[t + 2] - lo
    for m in range(no + nq(t)):
        i = oal()[lo + m] if m < no else nopen + m - no
        if i >= nopen and glp()[grow(i)] <= date()[t + 1]:
            continue
        u = units(i, t)
        if u != 0.0:
            s += u * pv_u(i, t)
    return s


# ---- outputs read after a run (the same names as form K's detail Cells)

def value_i(i, t):
    return units(i, t) * pv_u(i, t) if units(i, t) != 0.0 else 0.0


def trade_i(i, t):
    return trade(i, t)


def class_value(g, t):
    s = 0.0
    lo = oal_lo()[t + 1]
    no = oal_lo()[t + 2] - lo
    for m in range(no + nq(t)):
        i = oal()[lo + m] if m < no else nopen + m - no
        r = grow(i)
        if i >= nopen and glp()[r] <= date()[t + 1]:
            continue
        u = units(i, t)
        if u != 0.0 and gcls()[r] == g:
            s += u * pv_u(i, t)
    return s


def sold(t):
    s = 0.0
    lo = oal_lo()[t]
    no = oal_lo()[t + 1] - lo
    for m in range(no + nq(t)):
        i = oal()[lo + m] if m < no else nopen + m - no
        if i >= nopen and glp()[grow(i)] <= date()[t]:
            continue
        x = trade(i, t)
        if x < 0:
            s -= x * pvc_u(i, t)
    return s


def buy_x(g, t):
    return xf(g, t) if isdec()[t] else 0.0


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


# ---- timing build: the month's parts in order, each timed by the native clock

def tstage(t):
    c0 = nk.clock_ns()
    s = 0.0
    lo = oal_lo()[t]
    no = oal_lo()[t + 1] - lo
    for m in range(no + nq(t - 1)):
        i = oal()[lo + m] if m < no else nopen + m - no
        g = grow(i)
        if i >= nopen and glp()[g] <= date()[t]:
            continue
        if units(i, t - 1) != 0.0:
            s += pv_u(i, t)
            if gnet()[g] != NONE:
                s += pvd_u(i, t)
    c1 = nk.clock_ns()
    nk.cnt_add(0, c1 - c0)
    for k in range(C):
        s += receipts(k, t)
    for n in range(NS):
        s += mtm_pre(n, t)
    s += vsum_pre(t)
    c2 = nk.clock_ns()
    nk.cnt_add(1, c2 - c1)
    s += need(t)
    c3 = nk.clock_ns()
    nk.cnt_add(2, c3 - c2)
    if isdec()[t]:
        for g in range(G):
            s += xf(g, t) + fct(g, t) + buy(g, t)
        s += nq(t)
    else:
        s += fs(t)
    c4 = nk.clock_ns()
    nk.cnt_add(3, c4 - c3)
    lo = oal_lo()[t + 1]
    no = oal_lo()[t + 2] - lo
    for m in range(no + nq(t)):
        i = oal()[lo + m] if m < no else nopen + m - no
        if i >= nopen and glp()[grow(i)] <= date()[t + 1]:
            continue
        s += units(i, t)
    s += cost(t)
    for k in range(C):
        s += tcash(k, t)
    c5 = nk.clock_ns()
    nk.cnt_add(4, c5 - c4)
    for n in range(NS):
        s += mtm_post(n, t)
    s += mv(t)
    c6 = nk.clock_ns()
    nk.cnt_add(5, c6 - c5)
    s += value(t)
    nk.cnt_add(6, nk.clock_ns() - c6)
    return s
