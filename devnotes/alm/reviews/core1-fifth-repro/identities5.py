"""Value and cash identities month by month, and the numpy-only replay, on reviewer runs."""
import sys
sys.path.insert(0, '/home/user/alm_build/rev5-scratch')
from common5 import *
from model import replay
pairs = [tuple(int(y) for y in x.split(':')) for x in sys.argv[1].split(',')]
for s, r in pairs:
    R = m.Path[s].Run[r]
    ts = range(R.v0(), R.last() + 1)
    ic = max(float(np.max(np.abs(R.id_cash(t)))) for t in ts)
    iv = max((abs(float(R.id_value(t))) for t in ts if not np.isnan(R.id_value(t))), default=0.0)
    vmax = max(abs(float(R.value(t))) for t in ts)
    ent = sum(R.trades(t)['entry_cost'] for t in ts)
    out = replay.replay(replay.trade_log(R))
    keys = ('months_checked', 'monthly_cash_rel', 'monthly_units_abs', 'monthly_coll_rel', 'cash_rel',
            'coll_rel', 'open_rel', 'short_min', 'oversold_max')
    print(f's={s} r={r}: max|id_cash|/value={ic / vmax:.2e} max|id_value|/value={iv / vmax:.2e}; entry cost total {ent:,.2f}; replay',
          {k: (f'{out.get(k):.2e}' if isinstance(out.get(k), float) else out.get(k)) for k in keys}, flush=True)
