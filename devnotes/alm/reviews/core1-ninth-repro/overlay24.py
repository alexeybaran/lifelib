import sys, inspect
CORE = '/home/user/alm_build/review-core1-adv/devnotes/alm/core'
sys.path.insert(0, CORE); sys.path.insert(0, CORE + '/tests')
import almcore_path; almcore_path.setup()
import numpy as np
from almcore.mandate import rules as RU
src = inspect.getsource(RU)
a = "            if not plan_:\n                break\n            execute(plan_)\n"
b = ("            if not plan_:\n                break\n"
     "            _s0 = (B.sold.copy(), dict(B.buys), B.cash.copy())\n"
     "            execute(plan_)\n"
     "            _LOG.append((len(plan_), float(np.abs(B.sold - _s0[0]).sum()), float(sum(abs(B.buys.get(k, 0.0) - _s0[1].get(k, 0.0)) for k in set(B.buys) | set(_s0[1]))), float(np.abs(B.cash - _s0[2]).sum())))\n")
assert src.count(a) == 1
src = src.replace(a, b)
LOG = []
RU.__dict__['_LOG'] = LOG
exec(compile(src, RU.__file__, 'exec'), RU.__dict__)
import model_fixture as F
m = F.get()
for s in (0, F.STRESS_DEC_ID):
    R = m.Path[s].Run[24]
    inp = R.Decision[23].inputs()
    LOG.clear()
    pl = R.strategy().decide(inp)
    print(s, 'overlay rounds (n actions, |d sold|, |d buys|, |d cash|):', [(n, round(a, 6), round(b, 6), round(c, 6)) for n, a, b, c in LOG])
