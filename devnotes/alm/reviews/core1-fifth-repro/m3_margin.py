"""M3: why the rule sells 101k for the margin of 653k of swaps (path 0 run 0 month 23): log the
swap_overlay's sizing (room, targets with/without the margin buffer, the buffer before/after the
planned swaps, the ladder part) by wrapping rules._sell_for and reading the caller's frame."""
import sys, inspect
from common import *
from almcore.mandate import rules
from almcore.portfoliolib import StrategySpec, strategy as pfs
orig = rules._sell_for

def logged(B, idx, amount, sale_mode, hash_h):
    fr = inspect.currentframe().f_back
    L = fr.f_locals
    if fr.f_code.co_name == 'swap_overlay':
        fx = B.fx; rep = 0
        T_ = inspect.getclosurevars(L['room']).nonlocals['targets']; tv = T_(vm=False); tt = T_()
        print(f"swap_overlay sale: amount {amount * fx[rep]:,.0f} (short {L['short']:,.0f}); room {L['room']():,.0f}; "
              f"cash {np.round(B.cash)}; targets(vm=False) {np.round(tv)}; targets() {np.round(tt)}; "
              f"buffer now {B.margin.buffer():,.0f}; buffer with planned swaps {L['tmp'].buffer():,.0f}; "
              f"planned swaps {[(int(i), round(w)) for _, i, w in L['plan_']]}")
        # the ladder part of the target: what targets(vm=False) holds beyond the floor
        print(f"   ladder need part (targets(vm=False) at rep minus floor share): ladder-only target "
              f"{np.round(np.maximum(B.D.liab_lad.reshape(B.D.C, -1) - B.lad.reshape(B.D.C, -1), 0).max(1) * 1.001)}")
    return orig(B, idx, amount, sale_mode, hash_h)
rules._sell_for = logged
for s in (0, 9003):
    R = m.Path[s].Run[0]
    inp = R.Decision[23].inputs()
    keep = tuple((k, v) for k, v in R.strategy().params.items() if k in pfs.MANDATE_KEYS or k in ('sale_mode', 'rebalance'))
    pl = pfs.make(StrategySpec('rule', keep), m.Strategy.defaults).decide(inp)
    print(s, 'kr', {k: (round(v) if isinstance(v, float) else v) for k, v in pl.diagnostics['kr_rebalance'].items()})
    print('   same as model plan:', np.array_equal(pl.buy_units, R.decision(23)['plan'].buy_units))
