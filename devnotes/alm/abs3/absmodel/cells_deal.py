"""Cells of ``Path[s].Supplier.Deal[i]``: one deal on the path (a collect item of the supplier).

The deal's pool is projected once on the realised path (``run``: the loans' states at every
month are kept for the nodes), its waterfall on the path is the child ``Wf`` (realised
receipts R), and each node a (core node N0 + a) is an item ``Node[a]`` collected over the
deal's nodes (``node_dom``): expected receipts, value and risk as of the node.

References: ``S`` (the enclosing Supplier), ``Node`` (child), ``Wf`` (child), as Supplier's.
"""


def dom():
    return S.deal_dom()


def spec():
    return deals[i]


def N0():
    """Cut-off node: the deal's month w ends at core node N0 + w."""
    return int(spec()['N0'])


def a_end():
    """Last month of the deal that is a node of the model."""
    return min(nw - 1, n_nodes - 1 - N0())


def obs_rows():
    """[2, nw]: (mr, idx) observed on the path at the deal's months."""
    out = np.zeros((2, nw))
    for w in range(nw):
        out[0, w], out[1, w] = S.obs(N0() + w)
    return out


def tape():
    """The pool at its cut-off: floating coupons from the index at N0; a new issue's fixed
    coupons from the mortgage rate at N0 (both read from the core's market)."""
    sp = spec()
    mr0, idx0 = S.obs(N0())
    if sp.get('tape') is not None:
        return sp['tape']
    return apool.make_pool(int(sp['n']), int(sp['seed']), idx0, mr0, new_issue=sp['kind'] == 'new')


def P0():
    return float(tape()['bal0'].sum())


def coupon(j):
    """Tranche j's fixed rate or floating margin: the terms for an opening deal; for a new
    issue the fixed tranches pay the 5-year zero rate of the index role at issue plus the
    margin (1/8 % grid)."""
    if spec()['kind'] != 'new' or T.tr_float[j] == 1:
        return float(T.tr_coupon[j])
    c = Market[N0(), -1].context()
    z5 = -math.log(c.df_month(S.roles()[0], 60)) / 5.0
    return round((z5 + absp['new_fixed_margin'][j]) / 0.00125) * 0.00125


def run():
    """(rows [7, nw], est [n, months, 2 + lag], bst [n, months]): the pool on the realised path
    from its cut-off, with the loans' states saved at every month 0..a_end."""
    T_ = tape()
    o = obs_rows()
    cp, cd, cs = absp['coefs']
    rows, est, bst = api.project_fused(T_, 0, api.fresh_state(T_, lag), o[0:1].copy(),
                                       o[1:2].copy(), cp, cd, cs, lag,
                                       save_v=np.arange(a_end() + 1, dtype=np.int64),
                                       threads=absp['threads'])
    return rows[0, 0], est, bst


def wf_rows():
    """[5, nw]: net interest, principal (scheduled + unscheduled), recoveries, balance, losses."""
    r = run()[0]
    return np.ascontiguousarray(np.stack([r[0], r[1] + r[2], r[3], r[4], r[5]]))


def state(a):
    """The loans' state at month a: (bal, rate, cum, pend) arrays."""
    _, est, bst = run()
    return (np.ascontiguousarray(est[:, a, 0]), np.ascontiguousarray(est[:, a, 1]),
            np.ascontiguousarray(bst[:, a]), np.ascontiguousarray(est[:, a, 2:]))


def alive(a):
    """Notes are outstanding after month a on the path (and the deal not called)."""
    return (not Wf.called(a)) and Wf.notes(a) > 0.0


def node_dom():
    """Months a at which the deal is valued: from the cut-off while notes are outstanding."""
    out = []
    for a in range(a_end() + 1):
        if not alive(a):
            break
        out.append(a)
    return tuple(out)


def risk(a):
    """Node a carries risk (K): the cut-off, and the nodes of the risk grid."""
    v = N0() + a
    return a == 0 or v in absp['risk_nodes']


def price():
    return np.asarray(spec()['price'], float)


def zs():
    """Z-spreads [ntr]: deal data where the spec states them (an opening deal: calibrated once
    on the base path's market at node 0, ``build.calibrate_opening``, and carried to every
    path); else (a new issue, priced on the path at its issue) calibrated at the cut-off: the
    leg kernel values the base view's expected flows at the price (then held)."""
    if spec().get('zs') is not None:
        return np.asarray(spec()['zs'], float)
    N = Node[0]
    ci, cp_ = N.cash(0)
    return atr.calibrate(N.cons(), conv, S.info(), N0(), 0, ci, cp_, N.disc(), N.ctx(0),
                         price())


def R():
    """[ntr, horizon]: realised receipts per unit of original face, by core month."""
    ntr = len(T.tr_share)
    out = np.zeros((ntr, horizon))
    for w in range(1, nw):
        m = N0() + w - 1
        if m >= horizon:
            break
        for j in range(ntr):
            out[j, m] = Wf.cash(w, j) / (T.tr_share[j] * P0())
        if Wf.called(w):
            break
    return out


def tables():
    """V [ntr, n_nodes], E [ntr, n_nodes, horizon], K [ntr, n_nodes, nk], L [ntr, n_nodes]
    (last expected receipt month; NaN before the cut-off) from the nodes."""
    ntr = len(T.tr_share)
    nk = len(S.k_labels())
    V = np.full((ntr, n_nodes), np.nan)
    E = np.full((ntr, n_nodes, horizon), np.nan)
    K = np.full((ntr, n_nodes, nk), np.nan)
    L = np.full((ntr, n_nodes), np.nan)
    res = Node.collect().individual
    end = N0()
    for a in node_dom():
        o = res[a]
        v = N0() + a
        V[:, v] = o.V
        E[:, v, :] = o.E
        L[:, v] = o.L
        if o.K.shape[1]:
            K[:, v, :] = o.K
        end = v + 1
    V[:, end:] = 0.0                        # after the deal: no value, no flows, no risk
    E[:, end:, :] = 0.0
    K[:, end:, :] = 0.0
    L[:, end:] = np.arange(end, n_nodes) - 1.0     # nothing more expected
    return V, E, K, L


def coupons():
    return np.array([coupon(j) for j in range(len(T.tr_share))])
