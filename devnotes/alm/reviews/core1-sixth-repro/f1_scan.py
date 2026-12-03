"""F1: every rule decision on paths 0,1,9003,9004: post-trade liquidity vs independent floor+buffer,
margin sales, purchases, unreported shortfall, oversell, vm-stress reserve, notional use, gap_left.
Re-decides each decision with rules._plan wrapped to capture the book (B) and data (D)."""
import sys, json
sys.path.insert(0, '/home/user/alm_build/rev6-scratch')
from common6 import *
from almcore.mandate import rules
cap = {}
orig = rules._plan
def wrap(B, D, p, state, mkt, sale_mode):
    cap['B'], cap['D'], cap['p'] = B, D, p
    return orig(B, D, p, state, mkt, sale_mode)
rules._plan = wrap
paths = [int(x) for x in sys.argv[1].split(',')]
runs = [int(x) for x in sys.argv[2].split(',')] if len(sys.argv) > 2 and sys.argv[2] != 'all' else \
    [r for r, sp in sorted(F.specs().items()) if sp.strategy.kind == 'rule']
out = open(sys.argv[3], 'w')
for s in paths:
    for r in runs:
        R = m.Path[s].Run[r]
        for t in range(R.v0(), R.last() + 1):
            if not R.is_decision(t):
                continue
            inp = R.Decision[t].inputs()
            pl = R.decision(t)['plan']
            if pl.method != 'rule':
                continue
            cap.clear()
            pl2 = R.strategy().decide(inp)
            same = all(np.array_equal(np.asarray(getattr(pl, f)), np.asarray(getattr(pl2, f)))
                       for f in ('buy_rows', 'buy_units', 'sell_units', 'cash_delta'))
            x = post_req(inp, pl)
            tv = pl.diagnostics['turnover']
            k = pl.diagnostics.get('kr_rebalance', {})
            B, D, p = cap.get('B'), cap.get('D'), cap.get('p')
            rec = dict(s=s, r=r, t=t, same=same, liq=x['liq'], floor=x['floor'], buf=x['buf'],
                       excess=x['liq'] - x['floor'] - x['buf'], floor_gap=float(pl.diagnostics.get('floor_gap', 0.0)),
                       sales=tv['sales'], purchases=tv['purchases'], forced_need=tv['forced_need'],
                       forced_sales=tv['forced_sales'], turnover_share=tv['turnover_share'], base=tv['base'],
                       value=float(R.value(t)),
                       model_cash=float(R.cash(t) @ m.Path[s].fxv(t)), model_floor=float(R.cash_floor(t)),
                       model_buf_after=float(R.buffer_after(t)),
                       margin_sales=k.get('margin_sales', 0.0), swap_notional=k.get('swap_notional', 0.0),
                       swap_unwound=k.get('swap_unwound', 0.0), bond_sales=k.get('bond_sales', 0.0),
                       gap_left=k.get('gap_left', {}), mode=k.get('mode'))
            if B is not None:
                h, c = D.held, D.cand
                rec['vm_reserve'] = float(p.vm_stress_bp * np.abs(D.L_kr - B.kr).sum() / rules.KR_SCALE)
                rec['book_buf'] = float(B.margin.buffer())
                gross = (float(h['absq'] @ h['notional']) - float(B.sold @ h['notional'])
                         + sum(abs(u) * c['notional'][i] for i, u in B.buys.items()))
                rec['notional_used'] = gross; rec['notional_max'] = float(p.deriv_notional_max * D.base)
                band = p.kr_tol_rel * np.abs(D.L_kr) + p.kr_tol_abs
                rec['gap_beyond_total'] = float(np.maximum(np.abs(D.L_kr - B.kr) - band, 0).sum())
                rec['trace'] = [(n, float(np.asarray(a) @ D.fx), float(np.asarray(b) @ D.fx)) for n, a, b in B.trace]
            out.write(json.dumps(rec) + '\n'); out.flush()
            print(s, r, t, 'same' if same else 'DIFF', f"excess {rec['excess']:,.1f} margin {rec['margin_sales']:,.0f} "
                  f"pur {rec['purchases']:,.0f} sales {rec['sales']:,.0f} gap {rec['floor_gap']:,.1f}", flush=True)
