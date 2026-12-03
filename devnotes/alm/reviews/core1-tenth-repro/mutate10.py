"""Reviewer's mutations (tenth check) on a copy of the core (corecopy/); the exported fixture is
reused (the mutated files are library code read at run time) with its stamp re-forged.
usage: python mutate10.py NAME ..."""
import hashlib, os, subprocess, sys
from pathlib import Path

CP = Path('/home/user/alm_build/rev10-scratch/corecopy')
STAMP = Path('/home/user/alm_build/rev10-scratch/build_copy/test36/tag.txt')
MUTS = {
    # check_applied's 'increases a holding' check (not in the author's harness)
    'applied: grow off': ('almcore/portfoliolib/plancheck.py',
                          "('increases a holding', grow)", "('increases a holding', grow & False)"),
    # check_applied's new-cohort check (not in the author's harness)
    'applied: new cohort off': ('almcore/portfoliolib/plancheck.py',
                                "        if not np.all(np.isfinite(u)) or (u < 0).any():",
                                "        if False:"),
    # overlay_capped never reported
    'overlay_capped never set': ('almcore/mandate/rules.py',
                                 "            krs['overlay_capped'] = bool(rounds)",
                                 "            krs['overlay_capped'] = False"),
    # overlay stop threshold 1e5 times coarser
    'overlay stop 1e-3 x base': ('almcore/mandate/rules.py',
                                 "            if traded[0] - n0 <= 1e-8 * base:",
                                 "            if traded[0] - n0 <= 1e-3 * base:"),
    # the decision plan not taken through take_plan (the model uses the strategy's plan)
    'model bypasses take_plan': ('model/cells_decision.py',
                                 "    return pf.take_plan(inputs(), pl, f'strategy",
                                 "    return pl if True else pf.take_plan(inputs(), pl, f'strategy"),
    # plan_from_units back to the whole cost (M1 reverted)
    'M1 reverted': ('almcore/portfoliolib/decision.py',
                    "    np.add.at(cost, c.ccy[bi], bu[bi] * c.cost_cash[bi] / fx[c.ccy[bi]])\n    np.add.at(delta, c.ccy[bi], -bu[bi] * (c.vcash[bi] + c.cost_deriv[bi] / fx[c.ccy[bi]]))",
                    "    np.add.at(cost, c.ccy[bi], bu[bi] * c.cost[bi] / fx[c.ccy[bi]])\n    np.add.at(delta, c.ccy[bi], -bu[bi] * c.vcash[bi])"),
}
MUTS['author: give-back off'] = ('almcore/mandate/rules.py',
    "        for _ in range(3):\n            if not unbought:", "        for _ in range(0):\n            if not unbought:")
MUTS['author: closed-by-cut off'] = ('almcore/mandate/rules.py',
    "            if why == 'other' and room_cut and plan_kr[0] is not None \\",
    "            if False and why == 'other' and room_cut and plan_kr[0] is not None \\")
TESTS = {
    'author: give-back off': ['tests/test_model.py', '-k', 'rule_new_paths'],
    'author: closed-by-cut off': ['tests/test_model.py', '-k', 'rule_new_paths'],
    'applied: grow off': ['tests/test_model.py'],
    'applied: new cohort off': ['tests/test_model.py'],
    'overlay_capped never set': ['tests/test_model.py', 'tests/test_mandate.py'],
    'overlay stop 1e-3 x base': ['tests/test_model.py', '-k', 'rule'],
    'model bypasses take_plan': ['tests/test_model.py', '-k', 'plan or strategy or identities or replay'],
    'M1 reverted': ['tests/test_model.py', '-k', 'strategy or plan or identities or replay or bid_offer'],
}


def tag():
    h = hashlib.sha1()
    for f in (sorted((CP / 'model').glob('*.py')) + sorted((CP / 'almcore').rglob('*.py'))
              + sorted((CP / 'frameworks').glob('*.py'))
              + [CP / 'tests' / 'model_fixture.py', CP / 'tests' / 'example_strategy.py']):
        h.update(f.read_bytes())
    return h.hexdigest()[:10]


def main():
    env = dict(os.environ, ALM_BUILD='/home/user/alm_build/rev10-scratch/build_copy',
               PYTHONDONTWRITEBYTECODE='1', HOME='/root')
    STAMP.write_text(tag())
    for name in sys.argv[1:]:
        f, a, b = MUTS[name]
        p = CP / f
        orig = p.read_text()
        assert orig.count(a) == 1, name
        try:
            p.write_text(orig.replace(a, b))
            STAMP.write_text('force-export' if f.startswith('model/') else tag())
            r = subprocess.run(['nice', '-n', '19', sys.executable, '-m', 'pytest', '-q', '-x',
                                '-p', 'no:cacheprovider'] + TESTS[name], cwd=CP, env=env,
                               capture_output=True, text=True)
            last = [l for l in r.stdout.splitlines() if l.strip()][-1:]
            failed = [l for l in r.stdout.splitlines() if l.startswith('FAILED')]
            print(f'{name:30s} {"caught" if r.returncode else "SURVIVED"}  {last} {failed[:2]}',
                  flush=True)
        finally:
            p.write_text(orig)
            STAMP.write_text('stale' if f.startswith('model/') else tag())


if __name__ == '__main__':
    main()
