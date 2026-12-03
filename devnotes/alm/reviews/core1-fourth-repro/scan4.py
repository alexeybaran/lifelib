"""F1 scan (fourth review): every decision of every run on the given paths.  Liquidity after
month t (mh.liquidity, the model's measure, and at spot) against cash_floor(t) +
buffer_after(t); the model's floor_gap(t); the strategy's diagnostics; and for any shortfall,
the free unencumbered units left that would still raise net relief."""
import sys, time, json
from common import *
from model import helpers as mh
paths = [int(x) for x in sys.argv[1].split(',')]
runs = sorted(F.specs().keys()) if len(sys.argv) < 3 or sys.argv[2] == 'all' else [int(x) for x in sys.argv[2].split(',')]
out = open(sys.argv[3] if len(sys.argv) > 3 else 'scan4.jsonl', 'a')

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
                f = np.asarray(P.fxv(t), float)
                c = np.asarray(R.cash(t), float)
                liq_spot = float(c @ f)
                liq = float(mh.liquidity(c, f, 0, R.param('fx_cost')))
                fl = float(R.cash_floor(t))
                post = float(R.buffer_after(t))
                need = fl + post
                g = dp.diagnostics.get('floor_gap', None)
                rec = dict(s=s, r=r, t=t, method=pl.method, status=pl.status, liq=liq, liq_spot=liq_spot,
                           floor=fl, post=post, need=need, short=need - liq,
                           model_gap=float(R.floor_gap(t)),
                           dec_gap=None if g is None else float(g),
                           dec_post=dp.diagnostics.get('buffer_after'),
                           fund=pl.diagnostics.get('funding'),
                           nsell=len(pl.sell_units), shortfall=float(R.shortfall(t)))
                if need - liq > 1e-6 * max(need, 1.0) and R.param('buffer_method') != 'none':
                    rec['relief_left'], rec['free_val_left'] = relief_left(R, P, t)
                out.write(json.dumps(rec, default=lambda x: float(x) if np.isscalar(x) else str(x)) + '\n'); out.flush()
            except Exception as e:
                import traceback; traceback.print_exc()
                print('ERR', s, r, t, repr(e))
        print(s, r, f'{time.time()-t0:.1f}s', flush=True)
