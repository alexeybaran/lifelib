from common import *
import sys
for s, r, t in [(9003, 36, 23), (9004, 36, 23), (9004, 8, 23), (9003, 8, 23), (9004, 6, 23)]:
    P = m.Path[s]; R = P.Run[r]
    pl = R.plan(t)
    dp = R.decision(t)['plan']
    f = np.asarray(P.fxv(t))
    post_pre_fund = float(dp.diagnostics.get('buffer_after', R.decision(t)['buffer']))
    liq_ad = R.liquidity_after_decision(t)
    need0 = R.cash_floor(t) + post_pre_fund - liq_ad
    # free sellable value left after the month
    q = R.qty(t); en = R.enc(t)
    free_val = 0.0; free_wcf = 0.0
    for d, u in q.items():
        fr = np.maximum(np.asarray(u, float) - (en[d] if d in en else 0.0), 0)
        pvc = np.asarray(R.val(d, t).pvc)
        free_val += float(fr @ np.maximum(pvc, 0))
        if R.param('buffer_method') == 'cashflow':
            free_wcf += float(fr @ np.asarray(R.window_receipts(d, t)))
    sold_wcf = 0.0
    if R.param('buffer_method') == 'cashflow':
        for c, rr, dq in zip(pl.sell_cohort, pl.sell_row, pl.sell_dq):
            sold_wcf += -float(dq) * float(R.window_receipts(int(c), t)[int(rr)])
    print(f"s={s} r={r} t={t} {pl.method} method={R.param('buffer_method')}: liq_after_decision={liq_ad:,.0f} floor={R.cash_floor(t):,.0f} "
          f"post(dec)={post_pre_fund:,.0f} need0={need0:,.0f} | after: liq={float(np.asarray(R.cash(t))@f):,.0f} buffer_after={R.buffer_after(t):,.0f} "
          f"sold units={len(pl.sell_units)} sold window receipts={sold_wcf:,.0f}; free unencumbered pvc left={free_val:,.0f} (its window receipts {free_wcf:,.0f}); "
          f"funding diag={pl.diagnostics.get('funding')}")
