"""R: why the f23970d overlay leaves the key-rate gap open at the first decision (month 11) of
runs 15 / 24 / 38 (gap left 58k -> 2.31M, 667k -> 3.40M, 159 -> 425k against a50f502, same
history): strike()'s 'fits' test (margin need vs 99% of the sellable reporting-currency cash
instruments), execute()'s caps per action, the margin-raise branch.  argv: s:r:t ..."""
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
    ("                execute(plan_all, fits=plan_margin(plan_all)[0] <= 0.99 * sellable)\n",
     "                _pm = plan_margin(plan_all)[0]\n"
     "                _LOG.append(('strike', over_only, len(plan_all), float(_pm), float(sellable), float(room()), float(B.margin.buffer()),"
     " float(sum(u * (c['notional'][i] if k in ('buy', 'unbuy') else h['notional'][i]) for k, i, u in plan_all))))\n"
     "                execute(plan_all, fits=_pm <= 0.99 * sellable)\n"),
    ("            u0 = u\n            u = u if fits else action_cap(kind_, i, u)\n",
     "            u0 = u\n            u = u if fits else action_cap(kind_, i, u)\n"
     "            _LOG.append(('exec', bool(fits), kind_, int(i), float(u0), float(u), col_of(kind_, i), col_of(kind_, i) in short_cols))\n"),
    ("        if plan_margin(plan_swaps(False))[0] > 0:\n",
     "        _pmf = plan_margin(plan_swaps(False))[0]\n        _LOG.append(('margin_branch', float(_pmf), float(room())))\n        if _pmf > 0:\n"),
    ("        s0 = B.sold.copy()\n        kr_sales()\n        _kr_sold(s0)\n        # the margin, once",
     "        s0 = B.sold.copy()\n        kr_sales()\n        _kr_sold(s0)\n        _LOG.append(('after kr_sales', float(np.maximum(np.abs(D.L_kr - B.kr) - band, 0).sum())))\n        # the margin, once"),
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
    pl = R.strategy().decide(inp)
    k = pl.diagnostics['kr_rebalance']
    print('=== decision', s, r, t, 'margin_sales %.1f swap_notional %.0f gap_left %s' % (k['margin_sales'], k['swap_notional'], {a: round(v) for a, v in k['gap_left'].items()}))
    print('   floor_gap %.2f' % pl.diagnostics.get('floor_gap', 0.0))
    for e in LOG:
        if e[0] == 'exec':
            if e[4] > 1e-9:
                print('   exec fits=%s %-6s %4d want %12.1f done %12.1f col %d blocked_by_short_cols=%s' % e[1:])
        elif e[0] == 'strike':
            print('   strike over_only=%s actions %d margin_need %.1f sellable %.1f room %.1f buffer %.1f notional %.0f' % e[1:])
        else:
            print('  ', e)
