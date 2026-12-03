"""M3 / M4 on the fixture (current tree).
M3: for every non-decision month after the first decision of the reinvestment runs, the three
targets computed from the SAME month's data (cf_extended, stressed_change): current = br(0),
at_next = max(br(0), br(K), -sum cf[:k] 0<k<K, 0), next = max_k br(k) (and 0); the code's
target_buffer(t) checked against the formula of its own setting; months where next != at_next,
and where all three differ.
M4: Run.reinvest_sold on every decision of reinvestment runs incl. 'current' runs 46/48/63,
and run 1 (no reinvestment): the test's assertions evaluated."""
import sys, json
CORE = '/home/user/alm_build/review-core1-adv/devnotes/alm/core'
sys.path.insert(0, CORE); sys.path.insert(0, CORE + '/tests')
import almcore_path; almcore_path.setup()
import numpy as np
import model_fixture as F
from almcore.portfoliolib import buffers as bf
m = F.get()
out = open('/home/user/alm_build/rev7-scratch/m3_targets.jsonl', 'w')
for s in (0, 1, F.STRESS_DEC_ID, F.STRESS_MID_ID):
    for r in (29, 30, 47, 49, 62, 64, 46, 48, 63, 31, 38, 41, 43, 67):
        R = m.Path[s].Run[r]
        how = R.param('reinvest_target')
        H = R.param('buffer_months')
        for t in range(R.v0(), R.last() + 1):
            if R.is_decision(t) or R.last_decision(t) < 0:
                continue
            nd = R.run_spec().next_decision(t)
            K = max(0, min(nd - t, R.receipts_months() - H)) if nd >= 0 else 0
            tb = float(R.target_buffer(t))
            rec = dict(s=s, r=r, t=t, how=how, K=K, code=tb, buffer_on=float(R.buffer_on(t, False)),
                       liq_pre=float(R.liquidity_pre(t)), cash_target=float(R.cash_target(t)),
                       floor=float(R.cash_floor(t)))
            pl = R.plan(t)
            rec['reinvested'] = float(pl.diagnostics.get('spent', 0.0)) if pl.method == 'reinvest' else 0.0
            rec['plan_method'] = pl.method
            if K and how != 'current':
                cf = R.cf_extended(t, H + K)
                sc = R.stressed_change(t, False)
                br = [bf.bracket(cf[k:k + H], sc, R.param('buffer_mode'), R.param('buffer_cap_gains'))
                      - float(cf[:k].sum()) for k in range(K + 1)]
                fl = [-float(cf[:k].sum()) for k in range(1, K)]
                cur = max(br[0], 0.0)
                atn = max(max([br[0], br[K]] + fl), 0.0)
                nxt = max(max(br), 0.0)
                mine = nxt if how == 'next_decision' else atn
                rec.update(current=cur, at_next=atn, next=nxt, mine=mine, argmax_next=int(np.argmax(br)),
                           diff_code=tb - mine)
            out.write(json.dumps(rec) + '\n')
        # M4
        for t in range(R.v0(), R.last() + 1):
            if not R.is_decision(t):
                continue
            x = R.reinvest_sold(t)
            tv = R.decision(t)['plan'].diagnostics['turnover']
            out.write(json.dumps(dict(m4=1, s=s, r=r, t=t, how=how, **x, sales=tv['sales'],
                                      forced_sales=tv['forced_sales'], base=tv['base'])) + '\n')
    R = m.Path[s].Run[1]
    sp = sum(R.reinvest_sold(t)['reinvested'] for t in range(R.v0(), R.last() + 1) if R.is_decision(t))
    out.write(json.dumps(dict(m4_run1=1, s=s, spent=sp)) + '\n')
    out.flush()
print('done')
