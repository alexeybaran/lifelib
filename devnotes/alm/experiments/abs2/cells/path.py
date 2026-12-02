"""Path[s]: the pool and the deal on market path s (the path view: observed market only).

Calculations shared by every valuation date of the path live here: the loan projection with
the loans' states at the valuation dates (the hand-off), the revolving purchases, the pool
rows, the deal's waterfall on the path (child Deal) and the receipts. Each valuation date is a
child item Date[d], collected over the dates before the clean-up call (book()).

How the loans are projected follows Behaviour (method, prepay_model, default_model,
reference); every way gives the same rows (to 1e-13) when the models are the same.
"""


def lnp():
    """ln P(t, t + tau) on the path, t = 0..360 (the scenario)."""
    return Mkt.lnp(s)


def mr_row():
    return np.ascontiguousarray(market.observed(lnp())[0])


def ix_row():
    return np.ascontiguousarray(market.observed(lnp())[1])


def mr_w(w):
    return float(mr_row()[w])


def ix_w(w):
    return float(ix_row()[w])


# ------------------------------------------------------------------ rate inputs and the engine

def tape(part):
    """The cut-off pool (part 0) or the purchases with their coupons on the path's market (1)."""
    return Data.tape() if part == 0 else new_tape()


def gtables():
    """Rate tables by behavioural bucket on the path (method 3): (smm, mdr, bucket burnout)."""
    rep_p, gp, rep_d, gd = Data.groups()
    return api.grouped_tables(rep_p, rep_d, 0, rep_p['cpn0'], np.zeros(len(rep_p['bal0'])),
                              mr_row()[None, :], ix_row()[None, :], B.prepay_coef(),
                              B.default_coef(), lag, vdates)


def tables(part):
    """Rate inputs of the engine for tape(part) by the chosen models:
    (smm, gp, offp, mdr, gd, offd, sev, bst)."""
    T = tape(part)
    n = len(T['bal0'])
    start = None if part == 0 else Data.starts()
    grouped = B.method == 3 and part == 0
    gp = offp = gd = offd = None
    if B.prepay_model == 0 and grouped:
        smm, bst, gp = gtables()[0], gtables()[2], Data.groups()[1]
    elif B.prepay_model == 0:
        smm, bst = api.prepay_table(T, 0, api.fresh_state(T, lag), mr_row()[None, :],
                                    ix_row()[None, :], B.prepay_coef(), lag, vdates, start)
    elif B.prepay_model == 1:
        smm, gp, offp = B.by_age(0), np.zeros(n, dtype=np.int64), T['age0']
        bst = np.zeros((n, len(vdates)))
    else:
        smm, bst = cells_rates(part)[0][:, None, :], cells_rates(part)[2]
    if B.default_model == 0 and grouped:
        mdr, gd = gtables()[1], Data.groups()[3]
    elif B.default_model == 0:
        mdr = api.default_table(T, 0, B.default_coef(), nw, start)
    elif B.default_model == 1:
        mdr, gd, offd = B.by_age(1), np.zeros(n, dtype=np.int64), T['age0']
    else:
        mdr = cells_rates(part)[1][:, None, :]
    return smm, gp, offp, mdr, gd, offd, api.severity(T, B.severity_coef()), bst


def cells_rates(part):
    """Rate tables computed by the per-loan Cells (Loan[i, 1] / Buy[c].Loan[t, 1]): smm [n, nw],
    mdr [n, nw], burnout states [n, ndates]."""
    if part == 0:
        R = Loan.collect(1).individual
        items = [R[i] for i in Data.ids()]
    else:
        items = []
        for c in range(1, Data.nrev() + 1):
            R = Buy[c].Loan.collect(1).individual
            items += [R[t] for t in Data.bought(c)]
    return (np.stack([r.smm for r in items]), np.stack([r.mdr for r in items]),
            np.stack([r.cum for r in items]))


def project(part):
    """(rows [ncoh, 7, nw], est [n, ndates, 2+lag], bst) of tape(part) on the path."""
    T = tape(part)
    st = api.fresh_state(T, lag)
    mr1, ix1 = mr_row()[None, :], ix_row()[None, :]
    if part == 0:
        kw = dict(save_v=vdates, chunk=B.chunk, threads=B.threads)
    else:
        kw = dict(save_v=vdates, start=Data.starts(), coh=Data.starts() - 1, ncoh=Data.nrev(),
                  chunk=B.chunk, threads=B.threads)
    if B.standard() == 1 and (B.method < 3 or part == 1):
        f = (api.project_fused, api.project_split, api.project_chunked)[B.method if B.method < 3 else 1]
        rows, est, bst = f(T, 0, st, mr1, ix1, B.prepay_coef(), B.default_coef(),
                           B.severity_coef(), lag, **kw)
        return rows[0], est, bst
    smm, gp, offp, mdr, gd, offd, sev, bst = tables(part)
    rows, est = api.project_tables(T, 0, st, ix1, smm, mdr, sev, lag, gp, offp, gd, offd, **kw)
    return rows[0], est, bst


def run():
    """The cut-off pool on the path: (rows [7, nw], est, bst)."""
    if B.reference == 1:
        return ref_run()
    r, est, bst = project(0)
    return r[0], est, bst


def ref_run():
    """The same from the scalar per-loan reference Cells: Loan.collect(0) over every loan."""
    res = Loan.collect(0)
    rows = np.zeros((7, nw))
    for k, nm in enumerate(api.ROWS):
        rows[k] = np.fromiter(getattr(res.sum, nm).values(), np.float64, nw)
    S = np.stack([np.fromiter(res.individual[i].st.values(), np.float64)
                  for i in Data.ids()]).reshape(Data.n(), len(vdates), nst)
    est = np.ascontiguousarray(np.concatenate([S[:, :, :2], S[:, :, 3:]], axis=2))
    return rows, est, np.ascontiguousarray(S[:, :, 2])


def new_tape():
    """The purchases with their coupons on the path's market."""
    T = dict(Data.new_tape())
    c = Data.starts()
    flt = np.minimum(np.maximum(ix_row()[c] + T['margin'], T['floor']), T['cap'])
    T['cpn0'] = np.ascontiguousarray(np.where(T['kind'] == 1, flt, mr_row()[c] + T['cpn0']))
    return T


def new_run():
    """Unit cohorts of the revolving pool: (rows [revolve, 7, nw], est, bst) per purchase."""
    if B.reference == 1:
        rows = np.stack([Buy[c].unit() for c in range(1, Data.nrev() + 1)])
        S = [Buy[c].states() for c in range(1, Data.nrev() + 1)]
        S = np.concatenate(S).reshape(-1, len(vdates), nst)
        est = np.ascontiguousarray(np.concatenate([S[:, :, :2], S[:, :, 3:]], axis=2))
        return rows, est, np.ascontiguousarray(S[:, :, 2])
    return project(1)


def orig():
    return run()[0]


def unit(c):
    """Rows per unit bought in month c."""
    return new_run()[0][c - 1]


def purchase(c):
    """Amount bought in month c: all principal collections of the month (a recursion)."""
    r = orig()
    x = float(r[1, c]) + float(r[2, c]) + float(r[3, c])     # scheduled + prepaid + recovered
    for k in range(1, c):
        u = unit(k)
        x = x + purchase(k) * (float(u[1, c]) + float(u[2, c]) + float(u[3, c]))
    return x


def rows():
    """Pool rows [7, nw]: ni, sp, up, rc, bl, ls, df."""
    r = np.array(orig())
    for c in range(1, Data.nrev() + 1):
        r = r + purchase(c) * unit(c)
    return r


def wf_rows():
    """[5, nw] what the waterfall reads: ni, principal (sp + up), rc, bl, ls."""
    r = rows()
    return np.ascontiguousarray(np.stack([r[0], r[1] + r[2], r[3], r[4], r[5]]))


# ------------------------------------------------------------------ hand-off to the dates

def state(d):
    """Loan states at valuation date d, [n, 3 + lag]: balance, rate, burnout, pending defaults."""
    est, bst = run()[1], run()[2]
    cum = bst[:, d:d + 1] if bst.shape[0] == est.shape[0] else np.zeros((est.shape[0], 1))
    return np.ascontiguousarray(np.concatenate([est[:, d, :2], cum, est[:, d, 2:]], axis=1))


def gstate(d):
    """Behavioural buckets at date d (method 3): [Gp, 2] note rate of the live members, burnout."""
    rep_p, gp, rep_d, gd = Data.groups()
    est, bst = run()[1], run()[2]
    G = len(rep_p['bal0'])
    rate = api.bucket_rate(gp, G, est[:, d, 0], est[:, d, 1])
    return np.ascontiguousarray(np.stack([rate, bst[:, d]], axis=1))


def nstate(d):
    """States of the purchases at date d, [npurchases, 3 + lag] (unit cohorts)."""
    est, bst = new_run()[1], new_run()[2]
    return np.ascontiguousarray(np.concatenate([est[:, d, :2], bst[:, d:d + 1], est[:, d, 2:]],
                                               axis=1))


def live_dates():
    """Valuation dates with notes outstanding before the clean-up call (later dates have no
    tranche flows: never evaluated)."""
    return tuple(d for d in range(len(vdates))
                 if not Deal.called(int(vdates[d])) and Deal.notes(int(vdates[d])) > 0.0
                 and (len(date_filter) == 0 or d in date_filter))


def receipt(j, w):
    return Deal.cash(w, j) / (T.tr_share[j] * Data.pool_bal0())


def book():
    """The deal's tranches as rows of the common receipts / value / risk tables (FlowBook)."""
    R = np.array([[receipt(j, w) for w in range(nw)] for j in range(len(T.tr_share))])
    V = np.zeros((len(T.tr_share), len(vdates)))
    K = np.zeros((len(T.tr_share), len(vdates), n_shock))
    res = Date.collect().individual
    for d in res:
        vk = res[d].vk
        V[:, d] = vk[:, 0]
        K[:, d, :] = vk[:, 1:]
    return flowbook.FlowBook(labels=tuple(T.tr_names), ccy=np.zeros(len(T.tr_share), dtype=np.int64),
                             R=R, V=V, K=K, dates=vdates)
