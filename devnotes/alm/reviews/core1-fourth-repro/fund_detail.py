from common import *
from model import helpers as mh
for s, r, t in [(1, 6, 11), (9003, 36, 23), (1, 36, 11), (9004, 36, 23)]:
    P = m.Path[s]; R = P.Run[r]
    pl = R.plan(t); dp = R.decision(t)['plan']
    print(f'--- s={s} r={r} t={t} method={R.param("buffer_method")} pre-buffer(decision)={R.decision(t)["buffer"]:,.0f} buffer_after={R.buffer_after(t):,.0f} floor={R.cash_floor(t):,.0f}')
    print('   liq_after_decision', round(R.liquidity_after_decision(t)), 'liq after', round(float(mh.liquidity(R.cash(t), P.fxv(t), 0, R.param('fx_cost')))))
    for c, rr, dq in zip(pl.sell_cohort, pl.sell_row, pl.sell_dq):
        b = R.cohort(int(c)); v = R.val(int(c), t)
        wr = R.window_receipts(int(c), t)[int(rr)] if R.param('buffer_method') == 'cashflow' else 0
        print('   sold', b.pk_family[int(rr)], b.contracts[int(rr)].get('label'), round(float(dq), 2), 'pvc/u', round(float(v.pvc[int(rr)]), 4),
              'pvd/u', round(float(v.pv[int(rr)] - v.pvc[int(rr)]), 4), 'window rec/u', round(float(wr), 4))
    if R.param('buffer_method') == 'cashflow':
        print('   cf window pre (after decision trades, before funding)?', 'buffer_cf after sum', round(float(R.buffer_cf(t, True).sum())), 'stress', np.round(R.stressed_change(t, True).sum(axis=1)))
