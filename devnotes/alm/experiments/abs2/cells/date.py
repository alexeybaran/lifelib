"""Path[s].Date[d]: valuation at date d of path s (a child item of Path[s]).

The date owns its six market views (x = 0 base, 1..5 key rates; the discount-spread bump
reuses the base flows), the projection of the loans live at the date in those views (one
library call, loans -> views -> months, or the reference Cells), the waterfall of each view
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
    grouped = B.method == 3
    gp = offp = gd = offd = None
    if grouped:
        rep_p, gp_all, rep_d, gd_all = Data.groups()
        G = P.gstate(d)
        smm_g, mdr_g, _ = api.grouped_tables(rep_p, rep_d, v(), G[:, 0], G[:, 1], mr_v(), ix_v(),
                                             B.prepay_coef(), B.default_coef(), lag)
    if B.prepay_model == 0 and grouped:
        smm, gp = smm_g, gp_all[live_arr()]
    elif B.prepay_model == 0:
        smm = api.prepay_table(T, v(), start(), mr_v(), ix_v(), B.prepay_coef(), lag)[0]
    elif B.prepay_model == 1:
        smm, gp, offp = B.by_age(0), np.zeros(n, dtype=np.int64), T['age0']
    else:
        smm = cells_rates()[0]
    if B.default_model == 0 and grouped:
        mdr, gd = mdr_g, gd_all[live_arr()]
    elif B.default_model == 0:
        mdr = api.default_table(T, v(), B.default_coef(), nw)
    elif B.default_model == 1:
        mdr, gd, offd = B.by_age(1), np.zeros(n, dtype=np.int64), T['age0']
    else:
        mdr = cells_rates()[1][:, None, :]
    return smm, gp, offp, mdr, gd, offd, api.severity(T, B.severity_coef())


def cells_rates():
    """Rate tables of the live loans from the per-loan Cells: smm [n, nv, nw], mdr [n, nw]."""
    R = Loan.collect(1).individual
    items = [R[i] for i in live()]
    return np.stack([r.smm for r in items]), np.stack([r.mdr for r in items])


def run():
    """[nv, 7, nw] rows of the live cut-off loans in each view."""
    if len(live()) == 0:
        return np.zeros((nv, 7, nw))
    if B.reference == 1:
        return ref_run()
    kw = dict(chunk=B.chunk, threads=B.threads)
    if B.standard() == 1 and B.method < 3:
        f = (api.project_fused, api.project_split, api.project_chunked)[B.method]
        rows = f(tape(), v(), start(), mr_v(), ix_v(), B.prepay_coef(), B.default_coef(),
                 B.severity_coef(), lag, **kw)[0]
        return rows[:, 0]
    smm, gp, offp, mdr, gd, offd, sev = tables()
    rows = api.project_tables(tape(), v(), start(), ix_v(), smm, mdr, sev, lag, gp, offp, gd,
                              offd, **kw)[0]
    return rows[:, 0]


def ref_run():
    """The same from the reference Cells: Loan.collect(0) over the live loans."""
    r = Loan.collect(0).sum
    out = np.zeros((nv * nw, 7))
    for k, nm in enumerate(rows_names):
        keys = np.fromiter(getattr(r, nm).keys(), np.int64)
        out[keys, k] = np.fromiter(getattr(r, nm).values(), np.float64, len(keys))
    return np.ascontiguousarray(out.reshape(nv, nw, 7).transpose(0, 2, 1))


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
    if B.reference == 1:
        return np.stack([Buy[c].unit()[x] for c in range(1, R + 1)])
    T, st0 = new_tape(x), new_start(x)
    mr1, ix1 = views()[x:x + 1, 0], views()[x:x + 1, 1]
    kw = dict(start=Data.starts(), coh=Data.starts() - 1, ncoh=R, chunk=B.chunk,
              threads=B.threads)
    if B.standard() == 1:
        f = (api.project_fused, api.project_split, api.project_chunked)[B.method if B.method < 3 else 1]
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
        mdr = api.default_table(T, v(), B.default_coef(), nw, Data.starts())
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
        R = Buy[c].Loan.collect(1).individual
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


def vk():
    """[ntr, 1 + n_shock]: value per unit of face, then risk to the five key rates (loans and
    waterfall re-run) and to the discount spread (base flows reused). Each view's waterfall is
    released as soon as it is valued."""
    ntr = len(T.tr_share)
    out = np.zeros((ntr, 1 + n_shock))
    for x in range(nv):
        for j in range(ntr):
            val = View[x].pv(j, 0.0)
            if x == 0:
                out[j, 0] = val
                out[j, n_shock] = View[0].pv(j, bp) - val
            else:
                out[j, x] = val - out[j, 0]
        try:
            del View[x]
        except TypeError:          # a Direct item (inspection) keeps its views
            pass
    return out
