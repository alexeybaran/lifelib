"""M2: the 'next_decision' reinvestment target.  Per path and run: month by month liquidity,
floor, target buffer (next_decision) vs this month's buffer, reinvested value, cash share; at
each decision forced_need, sales, purchases, turnover; an independent recomputation of the
target from cf_extended / buffer_cf; the minimum reserve needed only to avoid forced sales at
the next decision (k = K term + floors), to measure over-reserving."""
import sys, json
sys.path.insert(0, '/home/user/alm_build/rev5-scratch')
from common5 import *
from model import helpers as mh
from almcore.portfoliolib import buffers as BF
paths = [int(x) for x in sys.argv[1].split(',')]
runs = [int(x) for x in sys.argv[2].split(',')]
out = open(sys.argv[3], 'a')
for s in paths:
    P = m.Path[s]
    for r in runs:
        R = P.Run[r]
        H = R.param('buffer_months'); mode, capg = R.param('buffer_mode'), R.param('buffer_cap_gains')
        rows = []
        for t in range(R.v0(), R.last() + 1):
            f = P.fxv(t)
            liq_pre = float(R.liquidity_pre(t))
            liq = float(mh.liquidity(R.cash(t), f, 0, R.param('fx_cost')))
            val = float(R.value(t))
            rec = dict(s=s, r=r, t=t, dec=bool(R.is_decision(t)), liq_pre=liq_pre, liq=liq, value=val,
                       floor=float(R.cash_floor(t)), buf_cur=float(R.buffer_on(t, False)))
            pl = R.plan(t)
            rec['method'] = pl.method
            if R.is_decision(t):
                dp = R.decision(t)['plan']
                tv = dp.diagnostics['turnover']
                rec.update(sales=tv['sales'], purchases=tv['purchases'], turnover=tv['turnover'],
                           forced_need=tv['forced_need'], forced=tv['forced_sales'], base=tv['base'],
                           buffer_after=float(dp.diagnostics.get('buffer_after', np.nan)),
                           floor_gap=float(R.floor_gap(t)), status=dp.status, dmethod=dp.method,
                           fund_sold=float(np.sum(np.asarray(pl.sell_units))) - float(np.sum(np.asarray(dp.sell_units))))
            elif R.param('between') == 'reinvest' and R.last_decision(t) >= 0:
                tb = float(R.target_buffer(t))
                rec.update(target_buffer=tb, cash_target=float(R.cash_target(t)))
                # independent recomputation of the target from the projected flows
                nd = R.run_spec().next_decision(t)
                if R.param('reinvest_target') == 'next_decision' and R.param('buffer_method') == 'cashflow':
                    K = max(0, min(nd - t, R.receipts_months() - H)) if nd >= 0 else 0
                    cf = np.asarray(R.cf_extended(t, H + K), float)
                    # (i) the first H months are the window's flows
                    rec['cf_vs_buffer_cf'] = float(np.max(np.abs(cf[:H] - np.asarray(R.buffer_cf(t, False)))))
                    sc = R.stressed_change(t, False)
                    worst = float(BF.value_change(sc, mode).min()) if np.size(sc) else 0.0
                    if capg: worst = min(worst, 0.0)
                    terms = [max(0.0, -(float(cf[k:k + H].sum()) + worst)) - float(cf[:k].sum()) for k in range(K + 1)]
                    rec['own_target'] = float(max(terms)) if terms else float(R.buffer_on(t, False))
                    rec['argmax_k'] = int(np.argmax(terms)) if terms else 0
                    rec['K'] = K; rec['nd'] = nd
                    # what avoiding a forced sale at nd needs: the decision's term (k = K) and,
                    # between, the floor alone (no buffer needed between decisions under 'cash')
                    min_res = max([terms[K]] + [-float(cf[:k].sum()) for k in range(1, K)] + [0.0])
                    rec['min_reserve_for_nd'] = float(min_res)
                    rec['terms'] = [round(x, 2) for x in terms]
                if pl.method == 'reinvest':
                    rec['reinvested'] = float(np.sum(np.asarray(pl.buy_units) * np.asarray(pl.buy_price) * f[np.asarray(pl.buy_ccy, int)]))
                    rec['n_buy'] = int(len(pl.buy_rows))
            elif pl.method != 'none':
                rec['fund_sold_units'] = float(np.sum(np.asarray(pl.sell_units)))
            out.write(json.dumps(rec, default=float) + '\n'); out.flush()
        print('done', s, r, flush=True)
