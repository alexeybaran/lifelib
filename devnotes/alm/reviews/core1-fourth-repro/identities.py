"""B: value and cash identities month by month, and the numpy-only replay, on the runs whose
derivative trades bo_check.py follows."""
from common import *
from model import replay
for s, r in ((0, 1), (0, 37), (0, 40), (0, 25), (9003, 30), (9003, 1)):
    R = m.Path[s].Run[r]
    ic = max(float(np.max(np.abs(R.id_cash(t)))) for t in range(R.v0(), R.last() + 1))
    iv = max(abs(float(R.id_value(t))) for t in range(R.v0(), R.last() + 1))
    vmax = max(abs(float(R.value(t))) for t in range(R.v0(), R.last() + 1))
    ent = {t: R.trades(t)['entry_cost'] for t in range(R.v0(), R.last() + 1) if R.trades(t)['entry_cost']}
    out = replay.replay(replay.trade_log(R))
    keys = ('months_checked', 'monthly_cash_rel', 'monthly_units_abs', 'monthly_coll_rel', 'cash_rel',
            'coll_rel', 'open_rel', 'short_min', 'oversold_max')
    print(f's={s} r={r}: max|id_cash|={ic:.3e} max|id_value|={iv:.3e} (value up to {vmax:,.0f}); entry costs {ent}; replay',
          {k: out.get(k) for k in keys}, flush=True)
