"""Identities (NaN-aware) and the independent replay on every rule run and run 68, 4 paths."""
import sys, math, json
CORE = '/home/user/alm_build/review-core1-adv/devnotes/alm/core'
sys.path.insert(0, CORE); sys.path.insert(0, CORE + '/tests')
import almcore_path; almcore_path.setup()
import numpy as np
import model_fixture as F
from model import replay
m = F.get(); specs = F.specs()
runs = [r for r, sp in sorted(specs.items()) if sp.strategy.kind == 'rule'] + [68]
worst = dict(ic=0.0, iv=0.0, iu=0.0, nan=0, cash=0.0, units=0.0, coll=0.0, open=0.0, short=0.0, over=0.0)
n = 0
for s in (0, 1, F.STRESS_DEC_ID, F.STRESS_MID_ID):
    for r in runs:
        R = m.Path[s].Run[r]
        ts = range(R.v0(), R.last() + 1)
        vmax = max(abs(float(R.value(t))) for t in ts)
        ic = max(float(np.max(np.abs(R.id_cash(t)))) for t in ts) / vmax
        ivs = [float(R.id_value(t)) for t in ts]
        nan = sum(math.isnan(x) for x in ivs) + sum(bool(np.isnan(R.id_cash(t)).any()) for t in ts)
        iv = max((abs(x) for x in ivs if not math.isnan(x)), default=0.0) / vmax
        iu = max(float(R.id_units(t)) for t in ts)
        out = replay.replay(replay.trade_log(R))
        n += 1
        for k, v in (('ic', ic), ('iv', iv), ('iu', iu), ('cash', out['monthly_cash_rel']), ('units', out['monthly_units_abs']),
                     ('coll', out['monthly_coll_rel']), ('open', out['open_rel']), ('over', out['oversold_max'])):
            worst[k] = max(worst[k], v)
        worst['short'] = min(worst['short'], out['short_min']); worst['nan'] += nan
        print(s, r, f'id_cash {ic:.1e} id_value {iv:.1e} id_units {iu:.1e} nan {nan} replay cash {out["monthly_cash_rel"]:.1e} units {out["monthly_units_abs"]:.1e} coll {out["monthly_coll_rel"]:.1e} open {out["open_rel"]:.1e} short {out["short_min"]:.1e} over {out["oversold_max"]:.1e}', flush=True)
print('run/path pairs', n, 'worst', worst)
