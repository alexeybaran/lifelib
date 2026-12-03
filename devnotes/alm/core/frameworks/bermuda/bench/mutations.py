"""Tests that can fail: apply each mutation to the source, run the tests that should catch it,
restore the file.  A mutation is 'caught' when the selected tests fail.  Writes
results/mutations.json.  usage: python bench/mutations.py [ID ...]"""
import json
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
CORE = HERE.parent.parent.parent
FW = CORE / 'frameworks'

MUTATIONS = [
    # id, file, old, new, tests (pytest node ids or -k expressions), what it breaks
    ('solve-monotone-check', FW / 'bermuda/solve.py',
     'if (b >= x and not s.feasible) or (b < lo_ and s.feasible):', 'if False:',
     ['frameworks/tests/test_bermuda_solve.py::test_non_monotone_hole_found_by_verify_below'],
     'the monotonicity check on the trials seen removed'),
    ('solve-no-cache', FW / 'bermuda/solve.py', '        s = cache.get(b)\n', '        s = None\n',
     ['frameworks/tests/test_bermuda_solve.py::test_each_b_once'],
     'the trial cache removed (a b run twice)'),
    ('solve-residual-answer', FW / 'bermuda/solve.py',
     'r = solverlib.least_feasible(lambda x: ev(x).feasible, lo_, hi_, xtol=xtol,',
     'r = solverlib.least_feasible(lambda x: ev(x).residual >= 0.0, lo_, hi_, xtol=xtol,',
     ['frameworks/tests/test_bermuda_solve.py::test_residual_root_offset'],
     "the residual's root taken as the answer instead of the predicate's"),
    ('predicate-no-shortfall', FW / 'bermuda/model.py',
     'if first_fail < 0 and sf > tol:', 'if False:',
     ['frameworks/tests/test_bermuda_solve.py::test_predicate_borrowing_mid_horizon'],
     'borrowing in a month no longer fails the trial'),
    ('predicate-no-terminal', FW / 'bermuda/model.py',
     "feasible = first_fail < 0 and (cfg.terminal == 'none' or end_value >= end_liab - tol)",
     'feasible = first_fail < 0',
     ['frameworks/tests/test_bermuda_solve.py::test_predicate_terminal_condition'],
     'the terminal condition dropped'),
    ('trial-not-released', FW / 'bermuda/model.py',
     '        del Trial[b, k]\n', '        pass\n',
     ['frameworks/tests/test_bermuda_model.py::test_trials_released'],
     'a finished trial kept (memory grows with the trials)'),
    ('state-leak', FW / 'bermuda/model.py',
     "    H = int(cfg.horizon or T)\n    if not b > 0:",
     "    H = int(cfg.horizon or T)\n    _LEAK[0] += 1\n    b = float(b) * (1.0 + 1e-12 * _LEAK[0])\n    if not b > 0:",
     ['frameworks/tests/test_bermuda_model.py::test_trial_order_independence'],
     'state carried from one trial to the next (a module counter in the opening amount)',
     "FIRST_ID = 2000\n", "FIRST_ID = 2000\n_LEAK = [0]\n"),
    ('dd-clock', FW / 'bermuda/assumptions.py',
     "return Haircuts(tuple(rules), clock='run')", "return Haircuts(tuple(rules))",
     ['frameworks/tests/test_bermuda_model.py::test_dd_haircuts_applied'],
     'D&D of initial assets read at the purchase clock (as held for ever)'),
    ('matched-terminal-tol', FW / 'bermuda/assumptions.py',
     '    cash_tol_rel: float = 1e-9\n', '    cash_tol_rel: float = 1e-4\n',
     ['frameworks/tests/test_bermuda_model.py::test_matched_book_bel_is_market_value'],
     'a borrowing tolerance large enough to hide part of the requirement'),
    ('prem-affine-unchecked', FW / 'pricing/model.py',
     'cfg.x1 * L0, check=True)', 'cfg.x1 * L0, check=False)',
     ['frameworks/tests/test_pricing.py::test_affine_only_where_affine'],
     "the affine shortcut's third-evaluation check off"),
    ('prem-premium-dropped', FW / 'pricing/model.py',
     '    amt = float(p) + float(K0)\n', '    amt = float(K0) + 0.0 * float(p)\n',
     ['frameworks/tests/test_pricing.py::test_root_hits_the_target'],
     'the premium not invested (the projection does not depend on it)'),
    ('prem-irr-annual', FW / 'pricing/targets.py',
     'return (S_T / K0) ** (12.0 / T) - 1.0', 'return (S_T / K0) - 1.0',
     ['frameworks/tests/test_pricing.py::test_irr_and_npv_same_root'],
     'IRR not annualised'),
    ('core-haircut-schedule', CORE / 'almcore/portfoliolib/haircuts.py',
     '            out = np.where(m, np.maximum(out, r.at(held, npkg)), out)',
     '            out = np.where(m, np.maximum(out, r.rate if not r.scheduled else r.rate[0]), out)',
     ['tests/test_almcore.py::test_haircut_schedule_by_holding_period'],
     'the haircut schedule read at its first period'),
    ('core-empty-book', CORE / 'model/cells_decision.py',
     '    return out if out is not None else dec.empty_held(cands())',
     '    return out',
     ['tests/test_live.py::test_decision_with_no_units_held'],
     'a decision on an empty book returns None again'),
]


def run(ids=None):
    results = []
    for mut in MUTATIONS:
        mid, path, old, new, tests, what = mut[:6]
        extra = mut[6:] if len(mut) > 6 else ()
        if ids and mid not in ids:
            continue
        src = path.read_text()
        assert src.count(old) == 1, (mid, 'pattern not found once')
        mutated = src.replace(old, new)
        if extra:
            assert mutated.count(extra[0]) == 1, (mid, 'extra pattern')
            mutated = mutated.replace(extra[0], extra[1])
        t0 = time.perf_counter()
        try:
            path.write_text(mutated)
            p = subprocess.run([sys.executable, '-m', 'pytest', '-q', '-x', '-p', 'no:cacheprovider']
                               + tests, cwd=CORE, capture_output=True, text=True)
        finally:
            path.write_text(src)
        tail = [ln for ln in p.stdout.splitlines() if ln.strip()][-1:] or ['']
        results.append(dict(id=mid, what=what, tests=tests, caught=p.returncode != 0,
                            pytest=tail[0], seconds=round(time.perf_counter() - t0, 1)))
        print(json.dumps(results[-1]), flush=True)
    return results


if __name__ == '__main__':
    res = run(sys.argv[1:] or None)
    out = HERE.parent / 'results' / 'mutations.json'
    out.parent.mkdir(exist_ok=True)
    if not sys.argv[1:]:
        out.write_text(json.dumps(res, indent=1))
    print('caught', sum(r['caught'] for r in res), 'of', len(res))
