"""Waterfall: the deal in one market view, scalar Cells by month w and tranche j (A1, A2, M, B).

Base Space (X-ABS's rules; the residual tranche is not modelled). The deal terms are the
References of the Terms Space (T), inputs like the tape. A derived Space supplies
v0() (the start close), p(w, k) (pool row k in month w: 0 net interest, 1 principal, 2
recoveries, 3 balance, 4 losses), index(w) (the index observed at w), ldf(w) (ln of the
discount factor from v0 to w) and init(k, j) (the deal's state at v0): Path[s].Deal on the
path, Path[s].Date[d].View[x] in a view of a valuation date.
Order in a month: senior fee; interest A1, A2, M, B (shortfalls drawn from the reserve, unpaid
interest carried); reserve topped up to, or released down to, its target; principal
distribution amount (PDA) to the OC target, paid from principal collections then excess spread;
sequential, or pro rata by group (Terms.tr_group; sequential within a group) after step-down
while no trigger has failed; write-downs from the most junior tranche;
clean-up call below 10% of the cut-off pool; no principal paid in the revolving period.
"""


def v0():
    return 0


def P0():
    return Data.pool_bal0()


def p(w, k):
    """Pool row k in month w (supplied by the derived Space)."""
    return 0.0


def index(w):
    return 0.0


def ldf(w):
    return 0.0


def init(k, j):
    """State at v0: k = 0 bal_j, 1 unpaid_j, 2 reserve, 3 failed, 4 called, 5 cumloss (closing)."""
    if k == 0:
        return T.tr_share[j] * P0()
    if k == 2:
        return T.reserve_pct * P0()
    return 0.0


def active(w):
    return not called(w - 1)


def ntr():
    """Number of tranches (Terms: any number, most senior first)."""
    return len(T.tr_share)


def notes(w):
    x = 0.0
    for j in range(ntr()):
        x = x + bal(w, j)
    return x


def gbal(w, g):
    """Balance of the tranches of pro-rata group g (Terms.tr_group)."""
    x = 0.0
    for j in range(ntr()):
        if T.tr_group[j] == g:
            x = x + bal(w, j)
    return x


def call(w):
    return active(w) and notes(w - 1) > 0.0 and p(w - 1, 3) < T.call_pct * P0()


def called(w):
    if w == v0():
        return init(4, 0) != 0.0
    return called(w - 1) or call(w)


def fees(w):
    f = T.trustee_fee / 12.0 * p(w - 1, 3)
    return f if f < p(w, 0) else p(w, 0)


def cpn(w, j):
    if T.tr_float[j] == 1:
        return index(w - 1) + T.tr_coupon[j]
    return T.tr_coupon[j]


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
    t = T.reserve_pct * P0()
    n = notes(w - 1)
    return t if t < n else n


def topup(w):
    r = res_left(w, ntr() - 1) - draw(w, ntr() - 1)
    t = res_target(w)
    if r >= t:
        return 0.0
    a = avail(w, ntr() - 1) - pay(w, ntr() - 1)
    return t - r if t - r < a else a


def release(w):
    r = res_left(w, ntr() - 1) - draw(w, ntr() - 1)
    t = res_target(w)
    return r - t if r > t else 0.0


def excess(w):
    return avail(w, ntr() - 1) - pay(w, ntr() - 1) - topup(w)


def res(w):
    if w == v0():
        return init(2, 0)
    if not active(w):
        return res(w - 1)
    if call(w) or w == nw - 1:
        return 0.0
    return res_left(w, ntr() - 1) - draw(w, ntr() - 1) + topup(w) - release(w)


def pc(w):
    """Principal collections: scheduled + prepaid + recoveries (+ the pool sold at a call); none
    in the revolving period, when they buy new loans (Pool.purchase)."""
    if w <= Data.nrev():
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
        return T.cumloss_limit[0]
    if w < 120:
        return T.cumloss_limit[1]
    return T.cumloss_limit[2]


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
    return n > 0.0 and p(w - 1, 3) < T.oc_trigger * n


def stepped(w):
    return w > T.stepdown and not failed(w)


def pda(w):
    """Principal distribution amount: notes down to (pool - OC target), all of them at a call."""
    n = notes(w - 1)
    if w <= Data.nrev():
        return 0.0
    if call(w):
        return n
    if stepped(w):
        toc = T.oc_step_pct * p(w, 3)
        if toc < T.oc_floor_pct * P0():
            toc = T.oc_floor_pct * P0()
    else:
        toc = T.oc_target_pct * P0()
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
    """Principal paid to tranche j: sequential; or, pro rata, each group its share of the notes
    and sequential within the group."""
    if not active(w):
        return 0.0
    if prorata(w):
        g = T.tr_group[j]
        left = dist(w) * gbal(w - 1, g) / notes(w - 1)
        k = 0
        while k < j:
            if T.tr_group[k] == g:
                left = left - prin(w, k)
            k = k + 1
    else:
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
    x = -coll
    for j in range(ntr()):
        x = x + after(w, j)
    return x if x > 0.0 else 0.0


def wd(w, j):
    """Write-down of tranche j, from the bottom (most junior first)."""
    left = deficiency(w)
    k = ntr() - 1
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


def pv(j, bump):
    """Value at v0 of tranche j per unit of original face, discount spread + bump."""
    v = v0()
    s = T.tr_dspread[j] + bump
    total = 0.0
    w = v + 1
    while w <= nw - 1:
        c = cash(w, j)
        if c != 0.0:
            total = total + c * math.exp(ldf(w) - s * (w - v) / 12.0)
        w = w + 1
    return total / (T.tr_share[j] * P0())
