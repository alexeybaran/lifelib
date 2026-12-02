"""NewVec[view, dummy] (derived from Vec): every loan the revolving pool can buy, all purchase
months flattened (a_start = month, a_coh = month - 1, unit balances); the note rate is set on
the view's market in the purchase month."""


def cpn0():
    t = Mkt.table(view // vpp)[view % vpp]
    flt = np.minimum(np.maximum(t[1][a_start] + a_margin, a_floor), a_cap)
    return np.where(a_kind == 1, flt, t[0][a_start] + a_add)
