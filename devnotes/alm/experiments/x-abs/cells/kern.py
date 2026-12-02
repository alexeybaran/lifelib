"""Representation (c): the batch kernel, one call per view (rep. c); prm holds its constants."""


def run(view):
    """(rows [6, 361], states [n, ndates, nstate] on the path view else None)."""
    v = Views.vdate(view)
    if view % vpp == 0:
        rows, states = kerndrv.run(loankernel, pool(), 0, kerndrv.initial_state(pool()),
                                   Mkt.table(view // vpp)[0, 0], Mkt.table(view // vpp)[0, 1],
                                   save_v=vdate_arr, prm=prm)
        return rows, states
    st = kerndrv.state_at(run((view // vpp) * vpp)[1], Views.date(view))
    t = Mkt.table(view // vpp)[view % vpp]
    rows, _ = kerndrv.run(loankernel, pool(), v, st, t[0], t[1], prm=prm)
    return rows, None


def run_date(s, d):
    """[6, 6, 361]: the six views of date d (base, key rates) in one loans -> views pass."""
    t = Mkt.table(s)
    loc = [1 + d * 6 + x for x in range(6)]
    st = kerndrv.state_at(run(s * vpp)[1], d)
    return kerndrv.run_views(loankernel, pool(), int(vdate_arr[d]), st,
                             np.ascontiguousarray(t[loc, 0]), np.ascontiguousarray(t[loc, 1]), prm)


def run_new(view):
    """Unit rows [revolve, 6, 361] of the loans bought in each month; states on the path view."""
    t = Mkt.table(view // vpp)[view % vpp]
    nl = dict(newpool())
    nl['cpn0'] = pool_mod.new_coupons(nl, t[0], t[1])
    fresh = kerndrv.initial_state(nl)
    v = Views.vdate(view)
    if view % vpp == 0:
        return kerndrv.run(loankernel, nl, 0, fresh, t[0], t[1], save_v=vdate_arr,
                           start=nl['start'], coh=nl['coh'], ncoh=revolve, prm=prm)
    hist = kerndrv.state_at(run_new((view // vpp) * vpp)[1], Views.date(view))
    later = nl['start'] > v
    st = tuple(np.where(later[:, None] if f.ndim == 2 else later, a, b)
               for f, a, b in zip(fresh, fresh, hist))
    rows, _ = kerndrv.run(loankernel, nl, v, st, t[0], t[1], start=nl['start'], coh=nl['coh'],
                          ncoh=revolve, prm=prm)
    return rows, None


def newpool():
    return {'kind': n_kind, 'cpn0': n_cpn0, 'margin': n_margin, 'rfreq': n_rfreq, 'floor': n_floor,
            'cap': n_cap, 'term': n_term, 'age0': n_age0, 'io': n_io, 'fico': n_fico,
            'ltv': n_ltv, 'sfee': n_sfee, 'bal0': n_bal0, 'start': n_start, 'coh': n_coh,
            'add': n_add}


def pool():
    return {'kind': a_kind, 'cpn0': a_cpn0, 'margin': a_margin, 'rfreq': a_rfreq, 'floor': a_floor,
            'cap': a_cap, 'term': a_term, 'age0': a_age0, 'io': a_io, 'fico': a_fico,
            'ltv': a_ltv, 'sfee': a_sfee, 'bal0': a_bal0}
