"""D (cont.): why the sales at decision 23 -- forced vs discretionary (turnover_report), the
reinvestment's cash target in month 22 vs the decision's floor + buffer at 23, and for the
rule the trace of its steps."""
from common import *
from model import helpers as mh
for s in (0, 9003):
    P = m.Path[s]
    for r in (0, 1, 29, 30, 31, 32):
        R = P.Run[r]
        t = 23
        pl = R.decision(t)['plan']
        tv = pl.diagnostics['turnover']
        inp = R.Decision[t].inputs()
        liq0 = float(mh.liquidity(inp.cash, inp.fx, 0, R.param('fx_cost')))
        print(f's={s} r={r} t=23 {pl.method}: sales {tv["sales"]:,.0f} forced {tv["forced_sales"]:,.0f} '
              f'discretionary {tv["discretionary_sales"]:,.0f} purchases {tv["purchases"]:,.0f} forced_need {tv["forced_need"]:,.0f} | '
              f'floor {R.cash_floor(t):,.0f} pre-buffer {R.buffer(t):,.0f} post-buffer {R.buffer_after(t):,.0f} '
              f'liquidity pre {liq0:,.0f}')
        if R.param('between') == 'reinvest':
            for u in (20, 21, 22):
                print(f'      month {u}: cash target {R.cash_target(u):,.0f} (floor {R.cash_floor(u):,.0f}, target buffer {R.target_buffer(u):,.0f}) '
                      f'liquidity after {float(mh.liquidity(R.cash(u), P.fxv(u), 0, R.param("fx_cost"))):,.0f} buffer(u) {R.buffer(u):,.0f}')
        if pl.method == 'rule':
            for step in pl.diagnostics.get('trace', [])[:8]:
                nm, cash, tgt = step[0], step[1], step[2]
                print(f'      rule step {nm!r}: cash {np.round(np.asarray(cash, float))} target {np.round(np.asarray(tgt, float))}')
