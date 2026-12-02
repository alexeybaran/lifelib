"""Path[s].Date[d]: valuation at date d of path s (a child item of Path[s]).

The date owns its six market views (x = 0 base, 1..5 key rates; the discount-spread bump
reuses the base flows), the projection of the loans live at the date in those views (one
library call, loans -> views -> months), the waterfall of each view
(child View[x], released once valued) and the tranche values and risks vk().
It reads from the path only what is known at the close v: the loans' and purchases' states at
v (P.state(d), P.nstate(d)), the deal's state at v (P.Deal) and ln P(v, .) (no look-ahead).
"""


def v():
    return int(vdates[d])


def views():
    """[nv, 3, nw]: mortgage rate, index, ln P(v, w) of each view (observed up to v)."""
    return market.date_views(P.lnp(), v())


def mkt(x, j, w):
    return float(views()[x, j, w])


def mr_v():
    return np.ascontiguousarray(views()[:, 0])


def ix_v():
    return np.ascontiguousarray(views()[:, 1])


def lstate():
    """The hand-off: each loan's state on the path at v [n, 3 + lag]."""
    return P.state(d)


def nstate():
    return P.nstate(d)


def live():
    """Loans with a balance or a pending recovery at v (the collect domain of Loan)."""
    S = lstate()
    m = (S[:, 0] > 0.0) | (np.abs(S[:, 3:]).sum(axis=1) > 0.0)
    return tuple(int(i) for i in np.nonzero(m)[0])


def live_arr():
    return np.array(live(), dtype=np.int64)


def tape():
    return api.take(Data.tape(), live_arr())


def start():
    S = lstate()[live_arr()]
    return {'bal': np.ascontiguousarray(S[:, 0]), 'rate': np.ascontiguousarray(S[:, 1]),
            'cum': np.ascontiguousarray(S[:, 2]), 'pend': np.ascontiguousarray(S[:, 3:])}


# ------------------------------------------------------------------ the loans in the six views

def tables():
    """Rate inputs for the live loans in the six views: (smm, gp, offp, mdr, gd, offd, sev)."""
    T = tape()
    n = len(T['bal0'])
    gp = offp = gd = offd = None
    if B.prepay_model == 0:
        smm = api.prepay_table(T, v(), start(), mr_v(), ix_v(), B.prepay_coef(), lag)[0]
    elif B.prepay_model == 1:
        smm, gp, offp = B.by_age(0), np.zeros(n, dtype=np.int64), T['age0']
    else:
        smm = cells_rates()[0]
    if B.default_model == 0:
        mdr = api.default_table(T, v(), B.default_coef(), nw, threads=B.threads)
    elif B.default_model == 1:
        mdr, gd, offd = B.by_age(1), np.zeros(n, dtype=np.int64), T['age0']
    else:
        mdr = cells_rates()[1][:, None, :]
    return smm, gp, offp, mdr, gd, offd, api.severity(T, B.severity_coef())


def cells_rates():
    """Rate tables of the live loans from the per-loan rate Cells: smm [n, nv, nw], mdr [n, nw]."""
    R = Rates.collect().individual
    items = [R[i] for i in live()]
    return np.stack([r.smm for r in items]), np.stack([r.mdr for r in items])


def run():
    """[nv, 7, nw] rows of the live cut-off loans in each view."""
    if len(live()) == 0:
        return np.zeros((nv, 7, nw))
    kw = dict(chunk=B.chunk, threads=B.threads)
    if B.standard() == 1:
        f = (api.project_fused, api.project_split, api.project_chunked)[B.method]
        rows = f(tape(), v(), start(), mr_v(), ix_v(), B.prepay_coef(), B.default_coef(),
                 B.severity_coef(), lag, **kw)[0]
        return rows[:, 0]
    smm, gp, offp, mdr, gd, offd, sev = tables()
    rows = api.project_tables(tape(), v(), start(), ix_v(), smm, mdr, sev, lag, gp, offp, gd,
                              offd, **kw)[0]
    return rows[:, 0]


def loan_rows(i, x):
    """Inspection, not read by the valuation: [8, nw] rows of cut-off loan i in view x from its
    state at v (as Path.loan_rows; zero when the loan is not live at v)."""
    L = live()
    if i not in L:
        return np.zeros((8, nw))
    p = L.index(i)
    if B.standard() == 1:
        return api.loan_rows_fused(tape(), [p], v(), start(), mr_v(), ix_v(), B.prepay_coef(),
                                   B.default_coef(), B.severity_coef(), lag, view=x)[0]
    smm, gp, offp, mdr, gd, offd, sev = tables()
    return api.loan_rows_tables(tape(), [p], v(), start(), ix_v(), smm, mdr, sev, lag, gp, offp,
                                gd, offd, view=x)[0]


# ------------------------------------------------------------------ revolving purchases

def new_tape(x):
    """The purchases with their coupons on view x's market (observed for months <= v)."""
    T = dict(Data.new_tape())
    c = Data.starts()
    flt = np.minimum(np.maximum(views()[x, 1][c] + T['margin'], T['floor']), T['cap'])
    T['cpn0'] = np.ascontiguousarray(np.where(T['kind'] == 1, flt, views()[x, 0][c] + T['cpn0']))
    return T


def new_start(x):
    """Purchases after v start fresh at their month (coupon of view x); earlier ones restart
    from their unit state on the path."""
    T = new_tape(x)
    S = nstate()
    later = Data.starts() > v()
    return {'bal': np.ascontiguousarray(np.where(later, T['bal0'], S[:, 0])),
            'rate': np.ascontiguousarray(np.where(later, T['cpn0'], S[:, 1])),
            'cum': np.ascontiguousarray(np.where(later, 0.0, S[:, 2])),
            'pend': np.ascontiguousarray(np.where(later[:, None], 0.0, S[:, 3:]))}


def new_run(x):
    """[revolve, 7, nw] rows per unit bought in each month, in view x."""
    R = Data.nrev()
    T, st0 = new_tape(x), new_start(x)
    mr1, ix1 = views()[x:x + 1, 0], views()[x:x + 1, 1]
    kw = dict(start=Data.starts(), coh=Data.starts() - 1, ncoh=R, chunk=B.chunk,
              threads=B.threads)
    if B.standard() == 1:
        f = (api.project_fused, api.project_split, api.project_chunked)[B.method]
        return f(T, v(), st0, mr1, ix1, B.prepay_coef(), B.default_coef(), B.severity_coef(),
                 lag, **kw)[0][0]
    n = len(T['bal0'])
    gp = offp = gd = offd = None
    if B.prepay_model == 0:
        smm = api.prepay_table(T, v(), st0, mr1, ix1, B.prepay_coef(), lag,
                               start=Data.starts())[0]
    elif B.prepay_model == 1:
        smm, gp, offp = B.by_age(0), np.zeros(n, dtype=np.int64), T['age0']
    else:
        smm = new_cells_rates()[0][:, x:x + 1, :]
    if B.default_model == 0:
        mdr = api.default_table(T, v(), B.default_coef(), nw, Data.starts(),
                                threads=B.threads)
    elif B.default_model == 1:
        mdr, gd, offd = B.by_age(1), np.zeros(n, dtype=np.int64), T['age0']
    else:
        mdr = new_cells_rates()[1][:, None, :]
    smm = np.ascontiguousarray(smm)
    return api.project_tables(T, v(), st0, ix1, smm, mdr, api.severity(T, B.severity_coef()),
                              lag, gp, offp, gd, offd, **kw)[0][0]


def new_cells_rates():
    items = []
    for c in range(1, Data.nrev() + 1):
        R = Buy[c].Rates.collect().individual
        items += [R[t] for t in Data.bought(c)]
    return np.stack([r.smm for r in items]), np.stack([r.mdr for r in items])


def unit(x, c):
    return new_run(x)[c - 1]


def purchase(x, c):
    """Amount bought in month c in view x: the path's amount by the date, else the view's own
    principal collections (cut-off loans and earlier purchases)."""
    if c <= v():
        return P.purchase(c)
    r = run()
    a = float(r[x, 1, c]) + float(r[x, 2, c]) + float(r[x, 3, c])
    for k in range(1, c):
        u = unit(x, k)
        a = a + purchase(x, k) * (float(u[1, c]) + float(u[2, c]) + float(u[3, c]))
    return a


def rows(x):
    r = np.array(run()[x])
    for c in range(1, Data.nrev() + 1):
        r = r + purchase(x, c) * unit(x, c)
    return r


def wf_rows(x):
    r = rows(x)
    return np.ascontiguousarray(np.stack([r[0], r[1] + r[2], r[3], r[4], r[5]]))


# ------------------------------------------------------------------ value and risk

def dom():
    """Collect domain of Date in Path[s]: the dates before the clean-up call on this path."""
    return P.live_dates()


def same_wf(x):
    """View x's waterfall is the base view's: the same pool rows bit for bit (loans without a
    rate input are projected once) and no tranche coupon reading a different index."""
    if x == 0:
        return True
    if not np.array_equal(wf_rows(x), wf_rows(0)):
        return False
    if any(f == 1 for f in T.tr_float):
        return bool(np.array_equal(views()[x, 1], views()[0, 1]))
    return True


def cash0(j):
    """The base view's cash of tranche j by month (a list), re-discounted by the other views."""
    base = View[0]
    return [base.cash(w, j) for w in range(nw)]


def lnd(x):
    """ln P(v, w) of view x by month (a list)."""
    return [float(a) for a in views()[x, 2]]


def pv_x(x, j, bump):
    """Value of tranche j in view x from the base view's cash (when same_wf(x)): Waterfall.pv
    with view x's discount factors, the same operations in the same order."""
    v0 = v()
    c0 = cash0(j)
    ld = lnd(x)
    s = T.tr_dspread[j] + bump
    total = 0.0
    w = v0 + 1
    while w <= nw - 1:
        c = c0[w]
        if c != 0.0:
            total = total + c * math.exp(ld[w] - s * (w - v0) / 12.0)
        w = w + 1
    return total / (T.tr_share[j] * Data.pool_bal0())


def vk():
    """[ntr, 1 + n_shock]: value per unit of face, then risk to the five key rates (loans and
    waterfall re-run; a view whose waterfall is the base view's only re-discounts its cash) and
    to the discount spread (base flows reused). Each view's waterfall is released as soon as it
    is valued (the base view's last)."""
    ntr = len(T.tr_share)
    out = np.zeros((ntr, 1 + n_shock))
    for x in range(nv):
        shared = x > 0 and same_wf(x)
        for j in range(ntr):
            val = pv_x(x, j, 0.0) if shared else View[x].pv(j, 0.0)
            if x == 0:
                out[j, 0] = val
                out[j, n_shock] = View[0].pv(j, bp) - val
            else:
                out[j, x] = val - out[j, 0]
        if x > 0 and not shared:
            try:
                del View[x]
            except TypeError:      # a Direct item (inspection) keeps its views
                pass
    try:
        del View[0]
    except TypeError:
        pass
    return out
