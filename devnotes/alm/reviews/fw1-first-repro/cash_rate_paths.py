"""Is the cash (accumulation) rate shifted on the nine SBA paths?  Compares, per path, the
monthly cash accumulation acc(t), the 1y zero rate on USD.OIS, and the liability value at
closes 11 and 23, on the small 'short' fixture (T = 108).
usage: ALMCORE_PURE=1 python cash_rate_paths.py CORE_DIR"""
import sys
sys.path.insert(0, sys.argv[1] + '/frameworks/tests')
import fw1_fixture as F  # noqa
import numpy as np
m = F.build('short', model_name='CRP')
try:
    c = m.Scenarios.set_info().role_index['USD.OIS']
    print('path  t   acc-1 (x1e4)   cash rate   1y zero USD.OIS   10y zero   liab_value(23)')
    for s in (0, 2000, 2001, 2002, 2004):
        P = m.Path[s]
        for t in (0, 11, 23, 59):
            ctx = P.Market[t, -1].context()
            print(s, t, f'{(float(P.acc(t)[0]) - 1) * 1e4:.6f}', f'{float(np.asarray(ctx.cash)[0]):.6f}',
                  f'{ctx.zero_rate(c, 1.0):.6f}', f'{ctx.zero_rate(c, 10.0):.6f}',
                  f'{float(P.liab_value(23)):.4f}' if t == 23 else '')
finally:
    m.close()
