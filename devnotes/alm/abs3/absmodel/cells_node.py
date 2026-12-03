"""Cells of ``Path[s].Supplier.Deal[i].Node[a]``: the deal as of its month a (core node
v = N0 + a), a collect item of the deal released once its outputs are out.

It reads from the path only what is known at v: the loans' states at a (``D.state(a)``), the
deal's state at a (``D.Wf``), the rates observed at nodes before v and the market at v
(``Market[v, shock]``, the base and, at a risk node, each rate shock): no look-ahead.  Its
views (x = 0 base, then one per rate shock) re-project the live loans (prepayment reacts to
rates) and run the waterfall ``View[x]``, released once its flows are read; the flows are
valued by the core's leg kernel (``abslib.tranches``).

References: ``D`` (the enclosing Deal), ``S`` (the Supplier), ``View`` (child), as Supplier's.
"""


def dom():
    return D.node_dom()


def month():
    return a


def v():
    """The core node of this deal month."""
    return D.N0() + a


def shocks():
    """Shock of each view: -1 (base), then the rate shocks at a risk node."""
    return (-1,) + (S.rate_shocks() if D.risk(a) else ())


def ctx(x):
    return Market[v(), shocks()[x]].context()


def views():
    """[nv, 2, nw]: (mr, idx) of each view: observed before a, the view's context from a."""
    o = D.obs_rows()
    ki, km = S.roles()
    out = np.zeros((len(shocks()), 2, nw))
    for x in range(len(shocks())):
        out[x, 0], out[x, 1] = amk.view(o[0], o[1], a, ctx(x), ki, km, absp['market'])
    return out


def live():
    """Loans with a balance or a pending recovery at a."""
    b, _, _, pend = D.state(a)
    return np.nonzero((b > 0.0) | (np.abs(pend).sum(axis=1) > 0.0))[0]


def run():
    """[nv, 7, nw]: pool rows of the live loans in each view, from their states at a."""
    L = live()
    nv = len(shocks())
    if len(L) == 0:
        return np.zeros((nv, 7, nw))
    b, r, c, p = D.state(a)
    st = {'bal': np.ascontiguousarray(b[L]), 'rate': np.ascontiguousarray(r[L]),
          'cum': np.ascontiguousarray(c[L]), 'pend': np.ascontiguousarray(p[L])}
    cp, cd, cs = absp['coefs']
    V = views()
    rows = api.project_fused(api.take(D.tape(), L), a, st, np.ascontiguousarray(V[:, 0]),
                             np.ascontiguousarray(V[:, 1]), cp, cd, cs, lag,
                             threads=absp['threads'])[0]
    return rows[:, 0]


def wf_rows(x):
    r = run()[x]
    return np.ascontiguousarray(np.stack([r[0], r[1] + r[2], r[3], r[4], r[5]]))


def cash(x):
    """(interest [ntr, nw], principal [ntr, nw]) per unit of original face in view x, months
    after a; the view's waterfall is released once read."""
    ntr = len(T.tr_share)
    ci = np.zeros((ntr, nw))
    cp_ = np.zeros((ntr, nw))
    W = View[x]
    for w in range(a + 1, nw):
        for j in range(ntr):
            ci[j, w] = W.int_paid(w, j)
            cp_[j, w] = W.prin(w, j)
        if W.called(w):        # the call pays every tranche off: nothing after it
            break
    for j in range(ntr):
        f = T.tr_share[j] * D.P0()
        ci[j] = ci[j] / f
        cp_[j] = cp_[j] / f
    try:
        del View[x]
    except TypeError:          # a Direct item (inspection) keeps its views
        pass
    return ci, cp_


def cons():
    return atr.contracts(i, T.tr_names, absp['tranche']['rating'], absp['tranche'])


def disc():
    return atr.disc_roles(absp['tranche']['rating'], absp['tranche'], absp['spread_mode'])


def book(x):
    """The tranches' expected flows in view x as a leg book (interest and principal legs)."""
    ci, cp_ = cash(x)
    return atr.book(cons(), conv, S.info(), D.N0(), a, ci, cp_, disc(), D.zs())


def value(x):
    """Value per unit of original face of each tranche in view x (the leg kernel)."""
    return atr.value(book(x), S.info(), ctx(x))


def expected():
    """[ntr, horizon]: the base view's receipts per unit by core month (0 before the node)."""
    ci, cp_ = cash(0)
    ntr = len(T.tr_share)
    out = np.zeros((ntr, horizon))
    for w in range(a + 1, nw):
        m = D.N0() + w - 1
        if m >= horizon:
            break
        out[:, m] = ci[:, w] + cp_[:, w]
    return out


def last():
    """[ntr] model month of each tranche's last expected receipt as of this node, from the base
    view's projection to the deal's end (not cut at the model's horizon); v - 1 where nothing
    more is expected (the core's L, read by decisions as the row's tenor)."""
    ci, cp_ = cash(0)
    f = ci + cp_
    tol = 1e-12 * np.maximum(np.abs(f).sum(axis=1), 1e-300)
    out = np.full(len(T.tr_share), float(v() - 1))
    for j in range(len(out)):
        w = np.nonzero(np.abs(f[j]) > tol[j])[0]
        if len(w):
            out[j] = float(D.N0() + int(w[-1]) - 1)
    return out


def risk():
    """[ntr, nk] at a risk node (else [ntr, 0]): the rate columns re-project the flows on the
    shocked market and value them on it; the spread columns hold the flows (kernel)."""
    if not D.risk(a):
        return np.zeros((len(T.tr_share), 0))
    V0 = value(0)
    cols = [value(x) - V0 for x in range(1, len(shocks()))]
    att = assetlib.attach(book(0), S.info())
    pk = np.asarray(assetlib.value_risk(att, ctx(0), S.spread_plan()).lk, float)
    cols += [pk[:, k].reshape(-1, 2).sum(axis=1) for k in range(pk.shape[1])]
    return np.column_stack(cols)


def out():
    return {'V': value(0), 'E': expected(), 'K': risk(), 'L': last()}
