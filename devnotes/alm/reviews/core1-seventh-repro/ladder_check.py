"""R: plan_swaps re-applies ladder_cap(i) -- measured on the real book B, not the simulated one --
in every pass, so a key's swap can be planned at up to 6x the ladder cap.  On the decisions
whose plan_swaps did not converge: units of each swap struck vs ladder_cap on the book before
the final overlay, and the ladder room (cash + receipts - need, min over buckets) after the plan."""
import sys, inspect
CORE = '/home/user/alm_build/review-core1-adv/devnotes/alm/core'
sys.path.insert(0, CORE); sys.path.insert(0, CORE + '/tests')
import almcore_path; almcore_path.setup()
import numpy as np
import model_fixture as F
from almcore.mandate import rules as RU
LOG = []
src = inspect.getsource(RU)
a = "    if p.allow_derivatives:\n        execute(plan_swaps(False))              # within the room: no sale after a purchase\n"
b = ("    if p.allow_derivatives:\n        _pl = plan_swaps(False)\n"
     "        _LOG.append(('final', [(k, int(i), float(u), float(ladder_cap(i)) if k == 'buy' else None) for k, i, u in _pl],"
     " float(np.min(np.repeat(B.cash, nb) + B.lad - need.ravel()))))\n"
     "        _b0 = dict(B.buys)\n"
     "        execute(_pl)\n"
     "        _LOG.append(('done', {int(i): float(B.buys.get(i, 0) - _b0.get(i, 0)) for i in B.buys}, float(np.min(np.repeat(B.cash, nb) + B.lad - need.ravel())),"
     " (np.repeat(B.cash, nb) + B.lad - need.ravel()).round(1).tolist()))\n")
assert src.count(a) == 1
src = src.replace(a, b)
RU.__dict__['_LOG'] = LOG
exec(compile(src, RU.__file__, 'exec'), RU.__dict__)
m = F.get()
for arg in sys.argv[1:]:
    s, r, t = (int(x) for x in arg.split(':'))
    R = m.Path[s].Run[r]
    LOG.clear()
    R.strategy().decide(R.Decision[t].inputs())
    for e in LOG:
        if e[0] == 'final':
            print(arg, 'final overlay plan (kind, i, units, ladder_cap on B):', [(k, i, round(u, 1), None if c is None else round(c, 1)) for k, i, u, c in e[1]], 'ladder room min before %.1f' % e[2])
        else:
            print(arg, '   struck', {i: round(u, 1) for i, u in e[1].items() if abs(u) > 1e-9}, 'ladder room min after %.1f' % e[2])
            print('      room by bucket after', e[3])
