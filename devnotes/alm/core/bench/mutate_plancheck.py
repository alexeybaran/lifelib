"""Mutation test of the model's checks on a plan (ninth check M2, tenth check): each check of
``almcore/portfoliolib/plancheck.py`` (and ``OTHER``) disabled in turn (the file patched, the plan-check tests
run, the file restored); every mutation must make a test fail.
usage: python bench/mutate_plancheck.py > results/ninth_check/mutate_plancheck.txt"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
F = ROOT / 'almcore' / 'portfoliolib' / 'plancheck.py'
MUTS = {
    'not finite': ("        if bad.any():\n            i = int(np.nonzero(bad)[0][0])\n            raise PlanError(f'{where}: {n}[{i}]",
                   "        if False:\n            i = int(np.nonzero(bad)[0][0])\n            raise PlanError(f'{where}: {n}[{i}]"),
    'lengths differ': ("        if len({len(a) for a in arrs}) > 1:", "        if False:"),
    'not a vector': ("            if a.ndim != 1:", "            if False:"),
    'cost shape / finite': ("    if cost.shape != (C,) or not np.all(np.isfinite(cost)):", "    if False:"),
    'fx cost rate': ("    if not (np.isfinite(r) and 0.0 <= r < 1.0):", "    if False:"),
    'fx currencies': ("        if ((ff < 0) | (ff >= C) | (ft < 0) | (ft >= C) | (ff == ft)).any():", "        if False:"),
    'negative purchase': ("    if (bu < 0).any():", "    if False:"),
    'negative sale': ("    if (su < 0).any():", "    if False:"),
    'row bought twice': ("        if len(np.unique(rows)) != len(rows):", "        if False:"),
    'row not in pool': ("        if np.any(miss):", "        if False:"),
    'unit not held': ("        if miss.any():", "        if False:"),
    'sell_dq direction': ("        bad = np.abs(d - want) > TOL * np.maximum(1.0, np.abs(su))",
                          "        bad = np.abs(d - want) > np.inf"),
    'beyond free units': ("        bad = over > TOL * np.maximum(1.0, np.abs(h.free))", "        bad = over > np.inf"),
    'applied: oversell': ("        for name, m in (('sells more than held', flip), ", "        for name, m in (('sells more than held', flip & False), "),
    'applied: encumbered': ("('sells encumbered units', short),", "('sells encumbered units', short & False),"),
    'applied: cohort not held': ("        if a not in held:", "        if False:"),
    # 'applied: increases a holding' is no longer a mutation: since final review M-1 a sale
    # that would increase a holding is refused earlier by its direction (sell_units >= 0)
    'applied: new cohort units': ("        if not np.all(np.isfinite(u)) or (u < 0).any():", "        if False:"),
    # tenth check
    'fx rate': ("    bad = np.abs(got - want) > FX_RTOL * np.abs(want)", "    bad = np.abs(got - want) > np.inf"),
    'fx cost rate': ("    if abs(float(plan.fx_cost_rate) - float(fx_cost)) > FX_RTOL * max(abs(float(fx_cost)), 1e-300):",
                     "    if False:"),
    'fund / reinvest cost': ("    bad = np.abs(got - want) > tol", "    bad = np.abs(got - want) > np.inf"),
    'reinvest rows': ("        raise PlanError(f'{where}: row {int(rows[i])} ({plan.buy_units[i]} units) is not in the '\n                        f'pool of {n} rows')",
                      "        pass"),
    'sell_dq = -sign(q) sell_units (fund, applied)': (
        "        off = np.abs(sd[k] - want) > TOL * np.maximum(1.0, np.abs(su[k]))",
        "        off = np.abs(sd[k] - want) > np.inf"),
    'buffer_after the core\'s': ("    if sup is None or not (float(sup) == buf):", "    if False:"),
}
OTHER = {     # (file, old, new): the checks outside plancheck.py
    'plan_from_units: lengths': ('almcore/portfoliolib/decision.py',
                                 "    if bu.shape != (c.n,):", "    if False:"),
    'plan_from_units: finite': ('almcore/portfoliolib/decision.py',
                                "        if not np.all(np.isfinite(x)):", "        if False:"),
    'residual snapped': ('almcore/portfoliolib/__init__.py',
                         "                if snap.any():", "                if False:"),
}


TESTS = ('plan_check or plan_cost or market_rate or funding_plan_cost or reinvestment_plan '
         'or funding_plan_sales or plan_from_units_checks or post_plan_buffer or whole_holding or increase_and_new')


def main():
    for name, (f, a, b) in [(k, (F, a, b)) for k, (a, b) in MUTS.items()] + \
            [(k, (ROOT / f, a, b)) for k, (f, a, b) in OTHER.items()]:
        orig = f.read_text()
        try:
            assert orig.count(a) == 1, name
            f.write_text(orig.replace(a, b))
            r = subprocess.run([sys.executable, '-m', 'pytest', '-q', '-x', 'tests/test_model.py',
                                '-k', TESTS], cwd=ROOT, capture_output=True, text=True)
            print(f'{name:32s} {"caught" if r.returncode else "SURVIVED"}', flush=True)
        finally:
            f.write_text(orig)


if __name__ == '__main__':
    main()
