"""room() == 0 cases at plan_margin / swap_overlay: which cause (rep-ladder guard vs no cash above
the floor), what the alternative continuous room would be, and the margin short computed."""
import sys
sys.path.insert(0, '/home/user/alm_build/rev6-scratch')
from common6 import *
def prof(frame, event, arg):
    co = frame.f_code
    if event == 'return' and co.co_name == 'room' and co.co_filename.endswith('rules.py') and arg == 0.0 \
            and frame.f_back.f_code.co_name in ('plan_margin', 'swap_overlay'):
        L = frame.f_locals
        B, fx, rep, floor, t0, C = L['B'], L['fx'], L['rep'], L['floor'], L['t0'], L['C']
        others = float(np.delete(t0 * fx, rep).sum()) if C > 1 else 0.0
        alt = max(B.cash[rep] * fx[rep] + others - floor * 1.0001, 0.0) / 1.0001
        guard = B.cash[rep] < t0[rep]
        print(f"  {cur} caller {frame.f_back.f_code.co_name}: guard={guard} cash_rep {B.cash[rep]:,.0f} t0_rep {t0[rep]:,.0f} total cash {B.cash@fx:,.0f} floor {floor:,.0f} "
              f"room without guard {alt:,.0f} buffer {B.margin.buffer():,.0f}", flush=True)
for (s, r, t) in [(0, 31, 23), (9003, 3, 23), (0, 13, 11), (0, 46, 23)]:
    R = m.Path[s].Run[r]; cur = (s, r, t)
    inp = R.Decision[t].inputs()
    sys.setprofile(prof)
    try:
        pl = R.strategy().decide(inp)
    finally:
        sys.setprofile(None)
    k = pl.diagnostics['kr_rebalance']; x = post_req(inp, pl)
    print(cur, 'margin_sales', round(k['margin_sales']), 'post excess', round(x['liq'] - x['floor'] - x['buf']), 'floor_gap', pl.diagnostics.get('floor_gap'))
