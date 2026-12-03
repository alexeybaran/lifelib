from common import *
P = m.Path[0]
for t in range(12, 36):
    a = P.Run[29].plan(t); b = P.Run[32].plan(t)
    if a.method == 'reinvest' or b.method == 'reinvest':
        print(t, a.method, b.method, list(a.buy_rows) == list(b.buy_rows), np.allclose(a.buy_units, b.buy_units) if len(a.buy_units) == len(b.buy_units) else 'len differs', len(a.buy_rows))
print('reinvest_mode', P.Run[32].param('reinvest_mode'), 'per_bucket', P.Run[32].param('reinvest_pool_per_bucket'), 'issuers', P.Run[32].param('reinvest_issuers'))
