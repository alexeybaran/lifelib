"""Value, risk and receipts per unit of each tranche, and the FlowBook rows (hand-off)."""


def value(s, d, j):
    return WF[Views.of(s, d, -1)].pv(j, 0.0)


def risk(s, d, j, k):
    """value(shock k) - value(base): k < 5 key rate (loans and waterfall re-run), k = 5 spread."""
    if k < n_kr:
        return WF[Views.of(s, d, k)].pv(j, 0.0) - value(s, d, j)
    return WF[Views.of(s, d, -1)].pv(j, bp) - value(s, d, j)


def receipt(s, j, w):
    return WF[s * vpp].cash(w, j) / (tr_share[j] * pool_bal0)


def date_vk(s, d):
    """[n_tr, 1 + n_shock]: value and the six risk columns of every tranche at date d."""
    out = np.zeros((n_tr, 1 + n_shock))
    for j in range(n_tr):
        out[j, 0] = value(s, d, j)
        for k in range(n_shock):
            out[j, 1 + k] = risk(s, d, j, k)
    return out


def flowbook(s):
    """The deal's tranches as rows of a supplied-cashflow book on path s (all valuation dates)."""
    R = np.array([[receipt(s, j, w) for w in range(nw)] for j in range(n_tr)])
    VK = np.stack([date_vk(s, d) for d in range(len(vdate_arr))], axis=1)   # [n_tr, dates, 7]
    return flowbook_mod.FlowBook(labels=tr_names, ccy=np.zeros(n_tr, dtype=np.int64),
                                 R=R, V=np.ascontiguousarray(VK[:, :, 0]),
                                 K=np.ascontiguousarray(VK[:, :, 1:]), dates=vdate_arr)
