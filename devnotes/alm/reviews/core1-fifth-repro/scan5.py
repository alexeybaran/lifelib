"""m1 scan (fifth review): every decision of every run on the given paths.  Liquidity after
month t against cash_floor(t) + buffer_after(t); the funding sales after the decision; oversold
(liquidity above the need when funding sold something); short (need above liquidity) with the
free units left that could still raise net liquidity."""
import sys, time, json
sys.path.insert(0, '/home/user/alm_build/rev5-scratch')
from common5 import *
from model import helpers as mh
from scan4helpers import relief_left
paths = [int(x) for x in sys.argv[1].split(',')]
runs = sorted(MF.specs().keys()) if sys.argv[2] == 'all' else [int(x) for x in sys.argv[2].split(',')]
out = open(sys.argv[3], 'a')
for s in paths:
    P = m.Path[s]
    for r in runs:
        t0 = time.time()
        try:
            R = P.Run[r]
            ts = [t for t in range(R.v0(), R.last() + 1) if R.is_decision(t)]
        except Exception as e:
            print('ERR', s, r, repr(e), flush=True); continue
        for t in ts:
            try:
                pl = R.plan(t)
                dp = R.decision(t)['plan']
                f = np.asarray(P.fxv(t), float)
                c = np.asarray(R.cash(t), float)
                liq = float(mh.liquidity(c, f, 0, R.param('fx_cost')))
                fl = float(R.cash_floor(t)); post = float(R.buffer_after(t)); need = fl + post
                nf = len(pl.sell_units) - len(dp.sell_units)
                fund_val = float(np.asarray(pl.sell_units) @ np.asarray(pl.sell_price) if len(pl.sell_units) else 0.0) \
                    - float(np.asarray(dp.sell_units) @ np.asarray(dp.sell_price) if len(dp.sell_units) else 0.0)
                liq_dec = float(R.liquidity_after_decision(t))
                need_dec = fl + float(dp.diagnostics.get('buffer_after', R.decision(t)['buffer']))
                rec = dict(s=s, r=r, t=t, method=pl.method, status=dp.status, liq=liq, need=need, short=need - liq,
                           liq_dec=liq_dec, need_dec=need_dec, fund_rows=nf, fund_val=fund_val,
                           model_gap=float(R.floor_gap(t)), bm=R.param('buffer_method'))
                if need - liq > 1e-6 * max(need, 1.0) and R.param('buffer_method') != 'none':
                    rec['relief_left'], rec['free_val_left'] = relief_left(R, P, t)
                out.write(json.dumps(rec, default=lambda x: float(x) if np.isscalar(x) else str(x)) + '\n'); out.flush()
            except Exception as e:
                import traceback; traceback.print_exc()
                print('ERR', s, r, t, repr(e), flush=True)
        print(s, r, f'{time.time()-t0:.1f}s', flush=True)
