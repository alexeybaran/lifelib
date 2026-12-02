from common import *
R = m.Path[0].Run[0]; f = m.Path[0].fxv
for t in (11, 23):
    p = R.plan(t)
    print(t, p.method, p.status, 'buys', len(p.buy_rows), 'sells', len(p.sell_units),
          {k: v for k, v in p.diagnostics.items() if k not in ('timings',)})
    print('  liq_pre', R.liquidity_pre(t), 'cash after', float(R.cash(t) @ f(t)), 'asset value', R.asset_value(t, False), 'liab', m.Path[0].liab_value(t))
