"""Scan every decision of every run on the given paths: liquidity after month t (after the
decision, the funding rule, the post-trade margin call and the sweep) against the model's own
cash floor + buffer of the book held after month t (buffer_after)."""
import sys, time, json
from common import *
paths = [int(x) for x in sys.argv[1].split(',')]
runs = sorted(F.specs().keys()) if len(sys.argv) < 3 else [int(x) for x in sys.argv[2].split(',')]
out = open(sys.argv[3] if len(sys.argv) > 3 else 'scan_n1.jsonl', 'a')
for s in paths:
    P = m.Path[s]
    for r in runs:
        t0 = time.time()
        try:
            R = P.Run[r]
            ts = [t for t in range(R.v0(), R.last() + 1) if R.is_decision(t)]
        except Exception as e:
            print('ERR', s, r, repr(e)); continue
        for t in ts:
            try:
                pl = R.plan(t)
                dp = R.decision(t)['plan']
                f = P.fxv(t)
                c = np.asarray(R.cash(t), float)
                liq = float(c @ f)
                fl = float(R.cash_floor(t))
                post = float(R.buffer_after(t))
                pre = float(R.buffer(t))
                need = fl + post
                g = dp.diagnostics.get('floor_gap', None)
                ba = dp.diagnostics.get('buffer_after', None)
                rec = dict(s=s, r=r, t=t, method=pl.method, liq=liq, floor=fl, post=post, pre=pre,
                           need=need, short=need - liq, gap=None if g is None else float(g),
                           strat_post=None if ba is None else float(ba),
                           strat_liq=dp.diagnostics.get('liquidity_after'),
                           foreign=float(np.abs(np.delete(c * f, 0)).sum()),
                           shortfall=float(R.shortfall(t)), nsell=len(pl.sell_units))
                out.write(json.dumps(rec, default=float) + '\n'); out.flush()
            except Exception as e:
                print('ERR', s, r, t, repr(e))
        print(s, r, f'{time.time()-t0:.1f}s', flush=True)
