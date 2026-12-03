"""replay is NaN-aware now? inject NaN into a trade log (fixture run 0 path 0)."""
import sys, copy, math
CORE = '/home/user/alm_build/review-core1-adv/devnotes/alm/core'
sys.path.insert(0, CORE + '/tests'); sys.path.insert(0, CORE)
import almcore_path; almcore_path.setup()
import numpy as np
import model_fixture as F
from model import replay
m = F.get()
R = m.Path[0].Run[69]
log = replay.trade_log(R)
base = replay.replay(log)
print('base', {k: base[k] for k in ('cash_rel', 'monthly_cash_rel', 'units_abs', 'coll_rel', 'short_min', 'oversold_max')})
months = log['months'] if 'months' in log else None
print('log keys', sorted(log)[:20]); print(type(log['months']), list(log['months'])[:3] if isinstance(log['months'], dict) else type(log['months'][0]))
def show(tag, lg):
    try:
        o = replay.replay(lg)
        print(tag, {k: o[k] for k in ('cash_rel', 'monthly_cash_rel', 'units_abs', 'monthly_units_abs', 'coll_rel', 'short_min', 'oversold_max', 'open_rel')})
    except Exception as e:
        print(tag, 'error', type(e).__name__, str(e)[:200])
lg = copy.deepcopy(log); lg['closing']['cash'][0] = float('nan'); show('closing cash NaN', lg)
lg = copy.deepcopy(log)
ms = lg['months']; it = ms.items() if isinstance(ms, dict) else enumerate(ms); k = next(i for i, x in it if isinstance(x, dict) and x.get('state') is not None)
ms[k]['state']['cash'][0] = float('nan'); show('a month state cash NaN', lg)
lg = copy.deepcopy(log)
d = next(iter(lg['closing']['q'])); lg['closing']['q'][d][0] = float('nan'); show('closing units NaN', lg)
lg = copy.deepcopy(log)
it = lg['months'].items() if isinstance(lg['months'], dict) else enumerate(lg['months']); k = next(i for i, x in it if isinstance(x, dict) and x.get('cost') is not None)
lg['months'][k]['cost'][0] = float('nan'); show('a month cost NaN (replay side)', lg)
