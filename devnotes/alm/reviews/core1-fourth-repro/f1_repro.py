from common import *
from model import helpers as mh
for s, r, t in [(9003, 36, 23), (9004, 36, 23)]:
    P = m.Path[s]; R = P.Run[r]
    pl = R.plan(t); f = np.asarray(P.fxv(t))
    liq = float(mh.liquidity(R.cash(t), f, 0, R.param('fx_cost')))
    print(s, r, t, pl.method, 'liq_after_dec', R.liquidity_after_decision(t), 'floor', R.cash_floor(t),
          'post', R.buffer_after(t), 'liq', liq, 'short', R.cash_floor(t)+R.buffer_after(t)-liq,
          'floor_gap', R.floor_gap(t), 'nsell', len(pl.sell_units), pl.diagnostics)
