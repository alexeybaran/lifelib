"""Mutation tests of the replaced assertions (m4/m7/m9) and the M1 test.  usage: mutate8.py MODE
MODE:
  none            the tree as is (control)
  target_current  'next_decision' / 'at_next_decision' targets behave as 'current' (the target no
                  longer holds the next decision's requirement)
  noreinvest      the reinvestment target is infinite (nothing reinvested)
  margin_x1.05    the rule's margin sale sized 5% over the plan's need (give_back intact)
  margin_x1.5_nogb  50% over, give_back disabled
  margin_x1.01_nogb 1% over, give_back disabled
  nohold          hold_back() not called (f23970d's behaviour)
Runs the three tests on the exported fixture; prints PASS / FAIL with the assertion."""
import sys, inspect, traceback
CORE = '/home/user/alm_build/review-core1-adv/devnotes/alm/core'
sys.path.insert(0, CORE); sys.path.insert(0, CORE + '/tests')
import almcore_path; almcore_path.setup()
from almcore.mandate import rules as RU
mode = sys.argv[1]
src = inspect.getsource(RU)


def patch(a, b):
    global src
    assert src.count(a) == 1, a
    src = src.replace(a, b)


if mode.startswith('margin_x'):
    f = float(mode.split('_')[1][1:])
    patch("            _sell_for(B, np.nonzero(cashinst & (h['ccy'] == rep))[0], (short + eps) / fx[rep],",
          f"            _sell_for(B, np.nonzero(cashinst & (h['ccy'] == rep))[0], {f} * (short + eps) / fx[rep],")
    if 'nogb' in mode:
        patch("            give_back()\n        target = targets()", "            pass\n        target = targets()")
    if mode.endswith('hide'):   # the rule's own margin_excess diagnostic reads 0: only the independent idle check is left
        patch("    krs['margin_excess'] = float(max(float(B.cash @ fx) - float(t_end @ fx), 0.0)) \\\n        if krs['margin_sales'] > 0 else 0.0",
              "    krs['margin_excess'] = 0.0")
if mode == 'nohold':
    patch("        hold_back()\n        execute(plan_swaps(False))", "        execute(plan_swaps(False))")
exec(compile(src, RU.__file__, 'exec'), RU.__dict__)

import model_fixture as F
m = F.get()
if mode in ('target_current', 'noreinvest'):
    import importlib
    cls = None
    for name, mod in list(sys.modules.items()):
        if name.endswith('_mx_classes') and hasattr(mod, '_c_Run'):
            cls = mod._c_Run
    assert cls is not None
    if mode == 'target_current':
        cls._f_target_buffer = lambda self, t: (self.held_buffer(t) if self.param('buffer_method') != 'cashflow'
                                               else self.buffer_on(t, False))
    else:
        orig = cls._f_target_buffer
        cls._f_target_buffer = lambda self, t: 1e12
import test_model as TM
for name in ('test_reinvestment_happens_and_is_not_force_sold',
             'test_rule_overlay_one_direction_per_key_and_margin_sized_on_the_plan',
             'test_rule_closes_key_rate_gaps_before_buying'):
    try:
        getattr(TM, name)(m)
        print(mode, name, 'PASS', flush=True)
    except AssertionError as e:
        print(mode, name, 'FAIL', str(e)[:400], flush=True)
    except Exception as e:
        print(mode, name, 'ERROR', type(e).__name__, str(e)[:300], flush=True)
