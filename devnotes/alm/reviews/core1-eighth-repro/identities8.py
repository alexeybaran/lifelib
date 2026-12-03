"""Value and cash identities month by month, the numpy-only replay, and the unwind bid-offer
accounting (plan diagnostics vs per-unit cost_deriv of the unwound and bought swaps) on run/path pairs."""
import sys
sys.path.insert(0, '/home/user/alm_build/rev6-scratch')
from common6 import *
from model import replay
pairs = [tuple(int(y) for y in x.split(':')) for x in sys.argv[1].split(',')]
for s, r in pairs:
    R = m.Path[s].Run[r]
    ts = range(R.v0(), R.last() + 1)
    ic = max(float(np.max(np.abs(R.id_cash(t)))) for t in ts)
    iv = max((abs(float(R.id_value(t))) for t in ts if not np.isnan(R.id_value(t))), default=0.0)
    vmax = max(abs(float(R.value(t))) for t in ts)
    out = replay.replay(replay.trade_log(R))
    keys = ('months_checked', 'monthly_cash_rel', 'monthly_units_abs', 'monthly_coll_rel', 'cash_rel',
            'coll_rel', 'open_rel', 'short_min', 'oversold_max')
    bo = []
    for t in ts:
        if not R.is_decision(t):
            continue
        inp = R.Decision[t].inputs(); pl = R.decision(t)['plan']; h, c = inp.held, inp.cand
        tv = pl.diagnostics['turnover']
        mine = 0.0; unw = 0.0
        if h is not None and h.n:
            key = {(int(a), int(b)): i for i, (a, b) in enumerate(zip(h.cohort, h.row))}
            for a, b, d in zip(pl.sell_cohort, pl.sell_row, pl.sell_dq):
                i = key[(int(a), int(b))]
                if h.deriv[i]:
                    mine += abs(d) * h.cost_deriv[i]; unw += abs(d) * h.cost_deriv[i]
        for row, u in zip(pl.buy_rows, pl.buy_units):
            ci = int(np.searchsorted(c.row, row))
            if c.deriv[ci]:
                mine += abs(u) * c.cost_deriv[ci]
        bo.append((t, tv['bidoffer_derivs'], mine, unw))
    bmax = max((abs(a - b) / max(abs(a), 1e-9) for _, a, b, _ in bo), default=0.0)
    print(f's={s} r={r}: max|id_cash|/value={ic / vmax:.2e} max|id_value|/value={iv / vmax:.2e}; replay',
          {k: (f'{out.get(k):.2e}' if isinstance(out.get(k), float) else out.get(k)) for k in keys},
          f'deriv bid-offer diag vs per-unit max rel diff {bmax:.1e}; unwinds bid-offer',
          [(t, round(u, 2)) for t, _, _, u in bo if u > 0], flush=True)
