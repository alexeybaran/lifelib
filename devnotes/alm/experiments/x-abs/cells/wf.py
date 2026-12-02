"""Waterfall of the deal in one view, scalar Cells by month w and tranche j (A1, A2, M, B).

Months v0+1..360 from the deal's state at the close v0: the closing state on the path view,
the path's own waterfall state at the valuation date in a conditional view. Pool collections
come from Pool.rows(view) (any loan representation). Order in a month: senior fee; interest
A1, A2, M, B (shortfalls drawn from the reserve, unpaid interest carried); reserve topped up
to, or released down to, its target; principal distribution amount (PDA) to the OC target,
paid from principal collections then excess spread; sequential, or pro rata after step-down
while no trigger has failed; write-downs B, M, A2, A1; clean-up call below 10% of the pool.
"""


def v0():
    return Views.vdate(view)


def P0():
    return pool_bal0


def p(w, k):
    """Pool row k (0 ni, 1 pr, 2 rc, 3 bl, 4 ls) in month w."""
    return float(Pool.rows(view)[k, w])


def init(k, j):
    """State at v0: k = 0 bal_j, 1 unpaid_j, 2 reserve, 3 failed, 4 called, 5 cumloss."""
    if view % vpp == 0:
        if k == 0:
            return tr_share[j] * P0()
        if k == 2:
            return reserve_pct * P0()
        return 0.0
    a = WF[Views.actual(view)]
    v = v0()
    if k == 0:
        return a.bal(v, j)
    if k == 1:
        return a.unpaid(v, j)
    if k == 2:
        return a.res(v)
    if k == 3:
        return 1.0 if a.failed(v) else 0.0
    if k == 4:
        return 1.0 if a.called(v) else 0.0
    return a.cumloss(v)


def active(w):
    return not called(w - 1)


def notes(w):
    return bal(w, 0) + bal(w, 1) + bal(w, 2) + bal(w, 3)


def call(w):
    return active(w) and notes(w - 1) > 0.0 and p(w - 1, 3) < call_pct * P0()


def called(w):
    if w == v0():
        return init(4, 0) != 0.0
    return called(w - 1) or call(w)


def fees(w):
    f = trustee_fee / 12.0 * p(w - 1, 3)
    return f if f < p(w, 0) else p(w, 0)


def cpn(w, j):
    if tr_float[j] == 1:
        return Mkt.idx(view, w - 1) + tr_coupon[j]
    return tr_coupon[j]


def due(w, j):
    return bal(w - 1, j) * cpn(w, j) / 12.0 + unpaid(w - 1, j)


def avail(w, j):
    """Interest collections left before tranche j's interest is paid."""
    if j == 0:
        return p(w, 0) - fees(w)
    return avail(w, j - 1) - pay(w, j - 1)


def pay(w, j):
    d = due(w, j)
    a = avail(w, j)
    return d if d < a else a


def res_left(w, j):
    """Reserve left before tranche j's shortfall is drawn."""
    if j == 0:
        return res(w - 1)
    return res_left(w, j - 1) - draw(w, j - 1)


def draw(w, j):
    s = due(w, j) - pay(w, j)
    r = res_left(w, j)
    return s if s < r else r


def int_paid(w, j):
    if not active(w):
        return 0.0
    return pay(w, j) + draw(w, j)


def unpaid(w, j):
    if w == v0():
        return init(1, j)
    if not active(w):
        return unpaid(w - 1, j)
    return due(w, j) - pay(w, j) - draw(w, j)


def res_target(w):
    t = reserve_pct * P0()
    n = notes(w - 1)
    return t if t < n else n


def topup(w):
    r = res_left(w, 3) - draw(w, 3)
    t = res_target(w)
    if r >= t:
        return 0.0
    a = avail(w, 3) - pay(w, 3)
    return t - r if t - r < a else a


def release(w):
    r = res_left(w, 3) - draw(w, 3)
    t = res_target(w)
    return r - t if r > t else 0.0


def excess(w):
    return avail(w, 3) - pay(w, 3) - topup(w)


def res(w):
    if w == v0():
        return init(2, 0)
    if not active(w):
        return res(w - 1)
    if call(w) or w == nw - 1:
        return 0.0
    return res_left(w, 3) - draw(w, 3) + topup(w) - release(w)


def pc(w):
    """Principal collections: scheduled + prepaid + recoveries (+ the pool sold at a call); none
    in the revolving period, when they buy new loans (Pool.purchase)."""
    if w <= revolve:
        return 0.0
    x = p(w, 1) + p(w, 2)
    if call(w):
        x = x + p(w, 3)
        u = w + 1
        while u <= w + lag and u <= nw - 1:
            x = x + p(u, 2)
            u = u + 1
    return x


def cumloss(w):
    if w == v0():
        return init(5, 0)
    if not active(w):
        return cumloss(w - 1)
    return cumloss(w - 1) + p(w, 4)


def loss_limit(w):
    if w < 60:
        return cumloss_limit[0]
    if w < 120:
        return cumloss_limit[1]
    return cumloss_limit[2]


def failed(w):
    if w == v0():
        return init(3, 0) != 0.0
    if not active(w):
        return failed(w - 1)
    if failed(w - 1):
        return True
    if cumloss(w) > loss_limit(w) * P0():
        return True
    n = notes(w - 1)
    return n > 0.0 and p(w - 1, 3) < oc_trigger * n


def stepped(w):
    return w > stepdown and not failed(w)


def pda(w):
    """Principal distribution amount: notes down to (pool - OC target), all of them at a call."""
    n = notes(w - 1)
    if w <= revolve:
        return 0.0
    if call(w):
        return n
    if stepped(w):
        toc = oc_step_pct * p(w, 3)
        if toc < oc_floor_pct * P0():
            toc = oc_floor_pct * P0()
    else:
        toc = oc_target_pct * P0()
    x = n - (p(w, 3) - toc)
    if x < 0.0:
        return 0.0
    return n if x > n else x


def use_pc(w):
    a = pda(w)
    b = pc(w)
    return a if a < b else b


def use_ex(w):
    a = pda(w) - use_pc(w)
    b = excess(w)
    return a if a < b else b


def dist(w):
    return use_pc(w) + use_ex(w)


def prorata(w):
    return stepped(w) and not call(w) and notes(w - 1) > 0.0


def prin(w, j):
    if not active(w):
        return 0.0
    if prorata(w):
        n = notes(w - 1)
        if j <= 1:
            a_amt = dist(w) * (bal(w - 1, 0) + bal(w - 1, 1)) / n
            a1 = bal(w - 1, 0) if bal(w - 1, 0) < a_amt else a_amt
            return a1 if j == 0 else a_amt - a1
        return dist(w) * bal(w - 1, j) / n
    left = dist(w)
    k = 0
    while k < j:
        left = left - prin(w, k)
        k = k + 1
    b = bal(w - 1, j)
    return b if b < left else left


def after(w, j):
    return bal(w - 1, j) - prin(w, j)


def deficiency(w):
    coll = 0.0 if call(w) else p(w, 3)
    x = after(w, 0) + after(w, 1) + after(w, 2) + after(w, 3) - coll
    return x if x > 0.0 else 0.0


def wd(w, j):
    """Write-down of tranche j, from the bottom (B first)."""
    left = deficiency(w)
    k = n_tr - 1
    while k > j:
        left = left - wd(w, k)
        k = k - 1
    a = after(w, j)
    return a if a < left else left


def bal(w, j):
    if w == v0():
        return init(0, j)
    if not active(w):
        return bal(w - 1, j)
    return after(w, j) - wd(w, j)


def cash(w, j):
    """Cash paid to tranche j in month w."""
    if w <= v0() or not active(w):
        return 0.0
    return int_paid(w, j) + prin(w, j)


def residual(w):
    if w <= v0() or not active(w):
        return 0.0
    x = release(w) + (pc(w) - use_pc(w)) + (excess(w) - use_ex(w))
    if call(w) or w == nw - 1:
        x = x + res_left(w, 3) - draw(w, 3) + topup(w) - release(w)
    return x


def pv(j, bump):
    """Value at v0 of tranche j per unit of original face, discount spread + bump."""
    v = v0()
    s = tr_dspread[j] + bump
    total = 0.0
    w = v + 1
    while w <= nw - 1:
        c = cash(w, j)
        if c != 0.0:
            total = total + c * math.exp(Mkt.ldf(view, w) - s * (w - v) / 12.0)
        w = w + 1
    return total / (tr_share[j] * P0())
