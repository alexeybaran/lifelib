"""Mutation checks of the ninth-check tests.  usage: mutate9.py MODE
  none          control
  key_old       derivative key without the cohort offset (62db253) -> name test should FAIL
  elastic_old   relaxed phases capped by an objective row (62db253's _elastic/_keyed) -> noise test
  rtol_old      LEX_RTOL = 1e-6 (62db253's face) -> face test
  noretry       no retry after a rejection and the accept bound without the moved term
  cause_other   cause_now returns 'other' -> gap-cause test
  hb_cap2       hold_back's cap 2 rounds -> capped assertion
  nogiveback    give_back_purchases disabled (m-6 fix reverted) -> any test?
  sell_noladder held-swap 'sell' unwind not ladder-capped (m-5 fix reverted) -> any test?
  overlay1      the final overlay once (no repeat) -> any test?
  pfu_cost0     plan_from_units charges no bid-offer -> example strategy tests?
  pfu_nofree    plan_from_units does not check free units (and example sells 2x) -> tests?"""
import sys, inspect, traceback
CORE = '/home/user/alm_build/review-core1-adv/devnotes/alm/core'
OLD = '/home/user/alm_build/rev9-scratch/old/devnotes/alm/core'
sys.path.insert(0, CORE); sys.path.insert(0, CORE + '/tests'); sys.path.insert(0, CORE + '/bench')
import almcore_path; almcore_path.setup()
import numpy as np
from almcore.mandate import rules as RU, xmandate as XM, solve as SV
from almcore.portfoliolib import decision as DEC
import almcore.portfoliolib as PF
mode = sys.argv[1]


def patch_mod(mod, pairs):
    src = inspect.getsource(mod)
    for a, b in pairs:
        assert src.count(a) == 1, (mod.__name__, a)
        src = src.replace(a, b)
    exec(compile(src, mod.__file__, 'exec'), mod.__dict__)


if mode == 'key_old':
    XM.deriv_group_key = lambda oc, orow: XM.DERIV0 + (np.asarray(oc, np.int64) << 24) + np.asarray(orow, np.int64)
    XM.COH0 = 0
elif mode == 'elastic_old':
    import types
    old_src = open(OLD + '/almcore/mandate/solve.py').read()
    ns = dict(SV.__dict__)
    # take the old _elastic and _keyed only
    import ast
    tree = ast.parse(old_src)
    fns = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in ('_elastic', '_keyed')]
    code = compile(ast.Module(body=fns, type_ignores=[]), 'old_solve', 'exec')
    exec(code, SV.__dict__)
elif mode == 'rtol_old':
    SV.LEX_RTOL = 1e-6
elif mode == 'noretry':
    patch_mod(SV, [("    if dd.get('lex', {}).get('rejected'):", "    if False:"),
                   ("    ok = z2 - z <= LEX_ACCEPT * abs(z) + tol * moved + 1e-15 * gross", "    ok = z2 - z <= LEX_ACCEPT * abs(z) + 1e-15 * gross")])
elif mode == 'cause_other':
    patch_mod(RU, [("        return tight[0][1] if tight else 'other'", "        return 'other'")])
elif mode == 'hb_cap2':
    patch_mod(RU, [("        for rnd in range(40):", "        for rnd in range(2):"),
                   ("        krs['hold_back_rounds'] = 40", "        krs['hold_back_rounds'] = 2")])
elif mode == 'nogiveback':
    patch_mod(RU, [("            give_back_purchases()\n            plan_ = plan_swaps(False)", "            plan_ = plan_swaps(False)")])
elif mode == 'sell_noladder':
    patch_mod(RU, [("                            u = min(full, lad_cap(-h['sgn'][k] * h['lad'][k], sim_cash, sim_lad))",
                    "                            u = full")])
elif mode == 'overlay1':
    patch_mod(RU, [("        for _ in range(6):\n            hold_back()", "        for _ in range(1):\n            hold_back()")])
elif mode == 'pfu_cost0':
    patch_mod(DEC, [("    delta -= cost\n", "    delta -= cost\n    cost = cost * 0.0\n")])
    PF.plan_from_units = DEC.plan_from_units
elif mode == 'pfu_nofree':
    patch_mod(DEC, [("        raise ValueError('plan_from_units: a sale exceeds the free units')", "        pass")])
    PF.plan_from_units = DEC.plan_from_units
    import example_strategy as ES
    ES.plan_from_units = DEC.plan_from_units
    src = inspect.getsource(ES)
    src = src.replace("sell[ok] = min(1.0, -spare / raise_.sum()) * h.free[ok]", "sell[ok] = 2.0 * h.free[ok]")
    exec(compile(src, ES.__file__, 'exec'), ES.__dict__)
if mode == 'pfu_cost0':
    import example_strategy as ES
    ES.plan_from_units = DEC.plan_from_units

import model_fixture as F
m = F.get()
import test_model as TM
import test_mandate as TMD
tests = {
    'key_old': [('test_every_lp_name_resolves_with_opening_derivatives', ())],
    'elastic_old': [('test_lp_plan_independent_of_solver_noise', (s,)) for s in (0, 1, F.STRESS_DEC_ID, F.STRESS_MID_ID)],
    'rtol_old': [('T:test_tiebreak_face_independent_of_carry_and_background', (c0,)) for c0 in (1e-3, 1e-1, 10.0)],
    'noretry': [('T:test_tiebreak_face_independent_of_carry_and_background', (c0,)) for c0 in (1e-3, 1e-1, 10.0)]
               + [('test_lp_plan_independent_of_solver_noise', (0,))],
    'cause_other': [('test_rule_closes_key_rate_gaps_before_buying', ())],
    'hb_cap2': [('test_rule_closes_key_rate_gaps_before_buying', ())],
    'nogiveback': [('test_rule_closes_key_rate_gaps_before_buying', ()), ('test_rule_overlay_one_direction_per_key_and_margin_sized_on_the_plan', ()),
                   ('test_every_decision_holds_floor_and_post_buffer_or_reports_gap', (0,))],
    'sell_noladder': [('test_rule_closes_key_rate_gaps_before_buying', ()), ('test_rule_overlay_one_direction_per_key_and_margin_sized_on_the_plan', ())],
    'overlay1': [('test_rule_closes_key_rate_gaps_before_buying', ()), ('test_rule_overlay_one_direction_per_key_and_margin_sized_on_the_plan', ())],
    'pfu_cost0': [('test_strategy_written_outside_the_core', ()), ('test_identities', (68,)), ('test_replay_exact', (0, 68)), ('test_replay_exact', (9001, 68))],
    'pfu_nofree': [('test_strategy_written_outside_the_core', ()), ('test_identities', (68,)), ('test_replay_exact', (0, 68)), ('test_replay_exact', (9001, 68))],
    'none': [('test_every_lp_name_resolves_with_opening_derivatives', ()), ('test_strategy_written_outside_the_core', ())],
}[mode]
for name, args in tests:
    try:
        if name.startswith('T:'):
            getattr(TMD, name[2:])(*args)
        else:
            getattr(TM, name)(m, *args)
        print(mode, name, args, 'PASS', flush=True)
    except AssertionError as e:
        print(mode, name, args, 'FAIL', str(e)[:300].replace('\n', ' '), flush=True)
    except Exception as e:
        print(mode, name, args, 'ERROR', type(e).__name__, str(e)[:300].replace('\n', ' '), flush=True)
