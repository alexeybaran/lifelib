"""F5: the reinvestment target variants month by month: target_buffer vs this month's buffer
(term 0, the owner's rolling window) and an own recomputation of the K term; months where the
target is below the rolling-window buffer; floor dips between decisions (liquidity before the
month's trades below the floor -> funding sales); totals per run: reinvested, cash share,
forced need / forced sales at decisions.  JSONL per month."""
import sys, json
sys.path.insert(0, '/home/user/alm_build/rev6-scratch')
from common6 import *
from almcore.portfoliolib import buffers as BF
paths = [int(x) for x in sys.argv[1].split(',')]
runs = [int(x) for x in sys.argv[2].split(',')]
out = open(sys.argv[3], 'w')
for s in paths:
    P = m.Path[s]
    for r in runs:
        R = P.Run[r]
        H = R.param('buffer_months'); mode, capg = R.param('buffer_mode'), R.param('buffer_cap_gains')
        how = R.param('reinvest_target')
        for t in range(R.v0(), R.last() + 1):
            f = P.fxv(t)
            rec = dict(s=s, r=r, how=how, t=t, dec=bool(R.is_decision(t)), liq_pre=float(R.liquidity_pre(t)),
                       floor=float(R.cash_floor(t)), cash=float(R.cash(t) @ f), value=float(R.value(t)))
            pl = R.plan(t)
            rec['method'] = pl.method
            if R.is_decision(t):
                tv = R.decision(t)['plan'].diagnostics['turnover']
                rec.update(forced_need=tv['forced_need'], forced=tv['forced_sales'], sales=tv['sales'], purchases=tv['purchases'])
            elif R.param('between') == 'reinvest' and R.last_decision(t) >= 0:
                tb = float(R.target_buffer(t)); b0 = float(R.buffer_on(t, False))
                rec.update(target=tb, term0=b0)
                nd = R.run_spec().next_decision(t)
                K = max(0, min(nd - t, R.receipts_months() - H)) if nd >= 0 else 0
                cf = np.asarray(R.cf_extended(t, H + K), float)
                sc = R.stressed_change(t, False)
                worst = float(BF.value_change(sc, mode).min()) if np.size(sc) else 0.0
                if capg: worst = min(worst, 0.0)
                terms = [max(0.0, -(float(cf[k:k + H].sum()) + worst)) - float(cf[:k].sum()) for k in range(K + 1)]
                floor_only = [-float(cf[:k].sum()) for k in range(1, K + 1)]
                rec.update(K=K, termK=terms[-1], own_next=max(terms), own_at=max(terms[-1], 0.0),
                           floor_only_max=max(floor_only) if floor_only else 0.0)
                if pl.method == 'reinvest' and len(pl.buy_units):
                    rec['reinvested'] = float(np.asarray(pl.buy_units, float) @ np.asarray(pl.buy_price, float))
            if not R.is_decision(t) and pl.method not in ('none', 'reinvest') and len(pl.sell_units):
                rec['between_sales_method'] = pl.method
                rec['between_sold_units'] = float(np.sum(np.abs(pl.sell_units)))
            out.write(json.dumps(rec, default=float) + '\n'); out.flush()
        print('done', s, r, flush=True)
