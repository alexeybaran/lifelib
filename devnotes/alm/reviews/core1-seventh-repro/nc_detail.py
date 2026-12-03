"""R: the plan_swaps calls that end with 'moved' after their 6th pass (rule_after.analysis): what
each pass does (act() calls by pass), and the gap beyond the band on the simulated book after
each pass -- converging slowly or cycling?  argv: s:r:t ..."""
import sys, json, inspect
CORE = '/home/user/alm_build/review-core1-adv/devnotes/alm/core'
sys.path.insert(0, CORE); sys.path.insert(0, CORE + '/tests')
import almcore_path; almcore_path.setup()
import numpy as np
import model_fixture as F
from almcore.mandate import rules as RU
LOG = []
src = inspect.getsource(RU)
reps = [
    ("        for _ in range(passes):\n            moved = False",
     "        _np = 0\n        for _ in range(passes):\n            _np += 1\n            moved = False"),
    ("            if not moved:\n                break\n        out = []",
     "            _LOG.append(('pass_end', over_only, _np, moved, float(np.maximum(np.abs(D.L_kr - sim_kr) - band, 0).sum())))\n"
     "            if not moved:\n                break\n        _LOG.append(('plan_end', over_only, _np, moved, {str(k): round(v, 3) for k, v in net.items() if abs(v) > 1e-9}))\n        out = []"),
    ("            nonlocal notional_left\n",
     "            nonlocal notional_left\n            _LOG.append(('act', _np, kind_, int(i), float(v), int(col), float(notional_left)))\n"),
]
for a, b in reps:
    assert src.count(a) == 1, a
    src = src.replace(a, b)
RU.__dict__['_LOG'] = LOG
exec(compile(src, RU.__file__, 'exec'), RU.__dict__)
m = F.get()
for arg in sys.argv[1:]:
    s, r, t = (int(x) for x in arg.split(':'))
    R = m.Path[s].Run[r]
    inp = R.Decision[t].inputs()
    LOG.clear()
    R.strategy().decide(inp)
    print('=== decision', s, r, t)
    calls, cur = [], []
    for e in LOG:
        cur.append(e)
        if e[0] == 'plan_end':
            calls.append(cur); cur = []
    for c in calls:
        if not c[-1][3]:
            continue
        print(' non-converged plan_swaps(over_only=%s):' % c[-1][1])
        for e in c:
            if e[0] == 'act':
                print('   pass %d %-6s %4d units %12.3f col %d notional_left %.0f' % e[1:])
            elif e[0] == 'pass_end':
                print('   -- end of pass %d moved=%s gap beyond band (sim) %.3f' % (e[2], e[3], e[4]))
            else:
                print('   net', e[4])
