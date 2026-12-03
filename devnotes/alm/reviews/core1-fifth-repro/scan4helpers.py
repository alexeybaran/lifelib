import numpy as np


def relief_left(R, P, t):
    """free units after month t whose sale would raise positive net liquidity (proceeds less
    half-spread, haircut, sweep, window receipts given up) -- as funding_sale would rank them."""
    q = R.qty(t); en = R.enc(t)
    st = R.strategy()
    f = np.asarray(P.fxv(t), float)
    bk = {d: R.cohort(d) for d in q}
    vals = {d: R.val(d, t) for d in q}
    hs = st.half_spreads(bk, q, vals, f, t)
    tot = 0.0; totv = 0.0
    for d, u in q.items():
        fr = np.maximum(np.asarray(u, float) - (np.asarray(en[d]) if d in en else 0.0), 0)
        pvc = np.asarray(vals[d].pvc, float)
        h = np.asarray(R.haircut_rates(d, t, 'sales'), float)
        lq = pvc * (1 - hs[d] - h)
        lq = np.where(np.asarray(bk[d].pk_ccy) != 0, lq - pvc * R.param('fx_cost'), lq)
        if R.param('buffer_method') == 'cashflow':
            lq = lq - np.asarray(R.window_receipts(d, t), float)
        ok = (fr > 1e-15) & (pvc > 0) & (lq > 0)
        tot += float(fr[ok] @ lq[ok]); totv += float(fr[ok] @ pvc[ok])
    return tot, totv
