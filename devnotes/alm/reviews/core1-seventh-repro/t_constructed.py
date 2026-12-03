"""(c) Constructed near-tie problems: the lexicographic pass at relative ties 0, 1e-8 .. 1e-5,
cost scales 1e-3 / 1 / 100 (the pass's tolerance is ABSOLUTE, 1e-7 on reduced costs).
Problem (the authors' test shape): x in [0, 0.3]^20, sum x >= 1, min c.x, c_i = c0 (1 + d u_i).
For each regime: plans under seeds 0/7/13/99 and two 1e-12 relative perturbations of c, with
and without the pass; is the plan the cost-optimal one (the 3 cheapest at cap + 0.1 of the 4th)?
objective given up against the true optimum (absolute and relative)."""
import sys, json
sys.path.insert(0, '/home/user/alm_build/review-core1-adv/devnotes/alm/core')
import almcore_path; almcore_path.setup()
import numpy as np
from almcore.mandate import Model, Index, A, lp as L

rng = np.random.default_rng(3)
n = 20
u = rng.random(n)
keys = 1.0 + rng.random(n)


def solve(c, lex, seed):
    L.DEFAULT_OPTIONS['random_seed'] = seed
    ix = Index('x', n, attrs=dict(c=c))
    m = Model('t')
    x = m.var('x', ix)
    m.subject_to('need', x.sum() >= 1.0)
    m.subject_to('cap', x <= 0.3)
    m.minimize(cost=(A.c * x).sum())
    if lex:
        m.lexkey(x, keys)
    sol = m.solve()
    L.DEFAULT_OPTIONS['random_seed'] = 0
    return np.asarray(sol[x]), sol.diagnostics.get('lex')


def best(c):
    o = np.argsort(c)
    w = np.zeros(n); w[o[:3]] = 0.3; w[o[3]] = 0.1
    return w


out = []
for c0 in (1e-3, 1.0, 100.0):
    for d in (0.0, 1e-9, 1e-8, 1e-7, 1e-6, 1e-5, 1e-4):
        c = c0 * (1 + d * u)
        wbest = best(c)
        zb = float(c @ wbest)
        for lex in (False, True):
            plans, given = set(), []
            for tag, cc, sd in ([('seed', c, s) for s in (0, 7, 13, 99)]
                                + [('pert', c * (1 + 1e-12 * np.random.default_rng(k).standard_normal(n)), 0)
                                   for k in (1, 2)]):
                v, info = solve(cc, lex, sd)
                plans.add(tuple(np.round(v, 9)))
                given.append(float(c @ v) - zb)
            v0 = np.array(next(iter(plans)))
            rec = dict(c0=c0, rel_tie=d, abs_gap=c0 * d, lex=lex, n_plans=len(plans),
                       cost_optimal=bool(len(plans) == 1 and np.allclose(v0, wbest, atol=1e-9)),
                       given_up_abs_max=max(given), given_up_rel_max=max(given) / zb)
            out.append(rec)
            print(json.dumps(rec), flush=True)
