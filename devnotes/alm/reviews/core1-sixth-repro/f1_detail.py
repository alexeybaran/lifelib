"""F1 detail: path s run r month t -- at each _sell_for call from swap_overlay and at the end:
cash, floor, buffer, ladder targets, room, the plan's margin; then post-trade decomposition."""
import sys, inspect
sys.path.insert(0, '/home/user/alm_build/rev6-scratch')
from common6 import *
from almcore.mandate import rules
orig = rules._sell_for
def logged(B, idx, amount, sale_mode, hash_h):
    fr = inspect.currentframe().f_back
    L = fr.f_locals
    D = B.D; C = D.C; nb = D.nb; fx = D.fx
    t0 = np.maximum(D.liab_lad.reshape(C, nb) - B.lad.reshape(C, nb), 0).max(1) * 1.001
    if fr.f_code.co_name == 'swap_overlay':
        room = L['room'] if 'room' in L else inspect.getclosurevars(fr.f_code).nonlocals
        rf = [v for k, v in fr.f_globals.items()][:0]
        cv = {}
        print(f"  swap_overlay sale {amount*fx[0]:,.1f}: short {L['short']:,.1f}; cash {B.cash@fx:,.1f} (rep {B.cash[0]:,.1f}); ladder t0 {t0@fx:,.1f} (rep {t0[0]:,.1f}); "
              f"buffer now {B.margin.buffer():,.1f}; plan {[(a, int(i), round(u, 2)) for a, i, u in L['plan_']]}")
    else:
        print(f"  {fr.f_code.co_name} sale {amount*fx[0]:,.1f}: cash {B.cash@fx:,.1f} ladder t0 {t0@fx:,.1f} buffer {B.margin.buffer():,.1f}")
    return orig(B, idx, amount, sale_mode, hash_h)
rules._sell_for = logged
cap = {}
origp = rules._plan
def wrap(B, D, p, state, mkt, sale_mode):
    cap['B'], cap['D'], cap['p'] = B, D, p
    return origp(B, D, p, state, mkt, sale_mode)
rules._plan = wrap
for arg in sys.argv[1:]:
    s, r, t = (int(x) for x in arg.split(':'))
    R = m.Path[s].Run[r]
    inp = R.Decision[t].inputs()
    print(f'== path {s} run {r} month {t}: floor {inp.floor:,.1f}')
    pl = R.strategy().decide(inp)
    B, D = cap['B'], cap['D']
    C, nb, fx = D.C, D.nb, D.fx
    t0 = np.maximum(D.liab_lad.reshape(C, nb) - B.lad.reshape(C, nb), 0).max(1) * 1.001
    x = post_req(inp, pl)
    print(f"  post: cash {B.cash@fx:,.1f} by ccy {np.round(B.cash,1)}; ladder t0 {np.round(t0,1)} (total {t0@fx:,.1f}); floor+buf {x['floor']+x['buf']:,.1f} "
          f"(buf {x['buf']:,.1f}, book {B.margin.buffer():,.1f}); excess vs floor+buf {x['liq']-x['floor']-x['buf']:,.1f}; vs max(ladder, floor+buf) {B.cash@fx - max(t0@fx, x['floor']+x['buf']):,.1f}")
    print('  kr', {k: (round(v, 1) if isinstance(v, float) else v) for k, v in pl.diagnostics['kr_rebalance'].items() if k != 'by_key'})
    for n, a, b in pl.diagnostics.get('trace', B.trace):
        print(f'   trace {n}: cash {np.asarray(a)@fx:,.1f} target {np.asarray(b)@fx:,.1f}')
