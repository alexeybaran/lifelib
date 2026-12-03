"""Mutation test of the model's checks on a plan (ninth check M2): each check of
``almcore/portfoliolib/plancheck.py`` disabled in turn (the file patched, the plan-check tests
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
    'unit not held': ("            if i is None:\n                raise PlanError(f'{where}: sale of (cohort {int(a)}, row {int(b)}), {u} units: '",
                      "            if i is None and False:\n                raise PlanError(f'{where}: sale of (cohort {int(a)}, row {int(b)}), {u} units: '"),
    'sell_dq direction': ("            if abs(float(d) - want) > TOL * max(1.0, abs(u)):", "            if False:"),
    'beyond free units': ("        bad = over > TOL * np.maximum(1.0, np.abs(h.free))", "        bad = over > np.inf"),
    'applied: oversell': ("        for name, m in (('sells more than held', flip), ", "        for name, m in (('sells more than held', flip & False), "),
    'applied: encumbered': ("('sells encumbered units', short),", "('sells encumbered units', short & False),"),
    'applied: cohort not held': ("        if a not in held:", "        if False:"),
}


def main():
    orig = F.read_text()
    try:
        for name, (a, b) in MUTS.items():
            assert orig.count(a) == 1, name
            F.write_text(orig.replace(a, b))
            r = subprocess.run([sys.executable, '-m', 'pytest', '-q', '-x', 'tests/test_model.py',
                                '-k', 'plan_check or plan_cost'], cwd=ROOT, capture_output=True,
                               text=True)
            print(f'{name:28s} {"caught" if r.returncode else "SURVIVED"}', flush=True)
    finally:
        F.write_text(orig)


if __name__ == '__main__':
    main()
