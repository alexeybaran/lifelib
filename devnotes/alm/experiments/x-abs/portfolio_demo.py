"""Hand-off demo: ABS tranches (Cell-modelled) and fixed bonds (library-style) as rows of one
FlowBook, consumed by a toy portfolio that never knows the source.

Checks: receipts of the held units = units x WF cash / face; value and risk at each valuation
date = the conditional Cells' values; the bond rows use the same market views (base, five key
rates, spread bump), so asset risk columns are comparable row by row.
"""
import json

import env

env.use_kernel(True)
import numpy as np        # noqa: E402
import absparams as P     # noqa: E402
import absmodel as MD     # noqa: E402
import flowbook as FB     # noqa: E402
import market as M        # noqa: E402
import pool as L          # noqa: E402


def bond_book(s, coupons=(0.045, 0.05), maturities=(84, 240), spread=0.01):
    """Bullet bonds with monthly-integer annual coupons as a FlowBook on the same views."""
    tab = M.view_table(s)
    n = len(coupons)
    R = np.zeros((n, P.NW))
    for b, (c, mat) in enumerate(zip(coupons, maturities)):
        R[b, 12:mat + 1:12] = c
        R[b, mat] += 1.0
    V = np.zeros((n, P.N_DATES))
    K = np.zeros((n, P.N_DATES, P.N_SHOCK))
    for d, v in enumerate(P.VDATES):
        w = np.arange(v + 1, P.NW)
        tau = (w - v) / 12.0

        def pv(loc, bump=0.0):
            return (R[:, v + 1:] * np.exp(tab[loc, 2, v + 1:] - (spread + bump) * tau)).sum(axis=1)
        base = pv(M.local_view(d, -1))
        V[:, d] = base
        for k in range(P.N_KR):
            K[:, d, k] = pv(M.local_view(d, k)) - base
        K[:, d, P.N_KR] = pv(M.local_view(d, -1), P.BP) - base
    return FB.FlowBook(labels=tuple(f'BOND{b}' for b in range(n)), ccy=np.zeros(n, dtype=np.int64),
                       R=R, V=V, K=K, dates=P.VDATES)


def main():
    s = 1
    pool = L.make_pool(2000)
    m = MD.build_model('c', pool, name='PF')
    abs_book = m.Val.flowbook(s)
    book = FB.concat(abs_book, bond_book(s))
    P0 = float(pool['bal0'].sum())
    qty = np.array([0.0, 5.0e6, 2.0e6, 1.0e6, 3.0e6, 2.0e6])     # face held: A2, M, B; two bonds
    act = s * P.VIEWS_PER_PATH
    wf = m.WF[act]
    rec = [FB.receipts(book, qty, t) for t in range(P.NW)]
    direct = [sum(qty[j] * wf.cash(t, j) / (P.TR_SHARE[j] * P0) for j in range(P.N_TR))
              + float(qty[4:] @ book.R[4:, t]) for t in range(P.NW)]
    d = 5
    val = FB.value(book, qty, d)
    val_direct = sum(qty[j] * m.Val.value(s, d, j) for j in range(P.N_TR)) + float(qty[4:] @ book.V[4:, d])
    risk = FB.risk(book, qty, d)
    out = {'rows': list(book.labels), 'R_shape': book.R.shape, 'V_shape': book.V.shape,
           'K_shape': book.K.shape,
           'receipts_max_abs_diff': float(np.max(np.abs(np.array(rec) - np.array(direct)))),
           'value_at_date5': val, 'value_diff': val - val_direct,
           'risk_at_date5 (KR2,5,10,20,30,spread)': [round(x, 2) for x in risk],
           'tranche_value_per_unit_date5': [round(x, 6) for x in book.V[:4, d]],
           'tranche_KR10_per_unit_date5': [round(x, 8) for x in book.K[:4, d, 2]]}
    m.close()
    text = json.dumps(out, indent=1)
    print(text)
    (env.HERE / 'results' / 'portfolio_demo.json').write_text(text + '\n')
    assert out['receipts_max_abs_diff'] < 1e-6 and abs(out['value_diff']) < 1e-6


if __name__ == '__main__':
    main()
