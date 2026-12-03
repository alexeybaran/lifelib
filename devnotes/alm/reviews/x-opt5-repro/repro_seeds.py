"""The core's reproducibility tests (tests/test_mandate.py: lexicographic tie-break under seeds;
a 1e-6-relative cost difference under seeds and 1e-12 perturbations) re-written in almopt.pulp
(x-opt5): without keys, and with x-opt5's only tool, prob.tieBreak (a perturbation)."""
import os, sys
import numpy as np
sys.path.insert(0, os.environ['X5'])
from almopt.pulp import *
import almopt.lp as L

def face(tb):
    rng = np.random.default_rng(3)
    n = 20
    c = 1e-3 + 1e-13 * rng.standard_normal(n)
    keys = 1.0 + rng.random(n)
    picks, objs = set(), []
    for sd in (0, 7, 13, 21):
        L.DEFAULT_OPTIONS['random_seed'] = sd
        prob = LpProblem('t', LpMinimize)
        x = prob.add_variable_dicts('x', range(n), lowBound=0, upBound=0.3)
        prob += lpSum(float(c[i]) * x[i] for i in range(n)), 'cost'
        prob += lpSum(x[i] for i in range(n)) >= 1.0, 'need'
        if tb:
            prob.tieBreak(x, tb * keys)
        prob.solve()
        v = value(x)
        picks.add(tuple(np.round(v, 9)))
        objs.append(float(c @ v))
    L.DEFAULT_OPTIONS['random_seed'] = 0
    cs = np.sort(c); best = 0.3 * cs[:3].sum() + 0.1 * cs[3]
    return len(picks), max(objs) - best

def relative(tb, c0, d):
    keys = np.array([1.9, 1.1])
    plans = set()
    for sd, pr in ((0, 0), (7, 0), (13, 0), (0, 1), (0, 2)):
        c = np.array([c0, c0 * (1 + d)])
        if pr and d:
            c = c * (1 + 1e-12 * np.random.default_rng(pr).standard_normal(2))
        L.DEFAULT_OPTIONS['random_seed'] = sd
        prob = LpProblem('t', LpMinimize)
        x = prob.add_variable_dicts('x', range(2), lowBound=0, upBound=1)
        prob += float(c[0]) * x[0] + float(c[1]) * x[1], 'cost'
        prob += x[0] + x[1] >= 1.0, 'need'
        if tb:
            prob.tieBreak(x, tb * keys)
        prob.solve()
        plans.add(tuple(np.round(value(x), 9)))
    L.DEFAULT_OPTIONS['random_seed'] = 0
    return plans

for tb in (0.0, 1e-9, 1e-12):
    n, gap = face(tb)
    print(f'face test, tieBreak scale {tb:g}: distinct plans over seeds 0/7/13/21 = {n} (core: 1); objective given up {gap:.2e}')
for tb in (0.0, 1e-9):
    for c0 in (1e-3, 1e-1, 10.0):
        for d, want in ((1e-6, (1.0, 0.0)), (1e-5, (1.0, 0.0)), (0.0, (0.0, 1.0))):
            p = relative(tb, c0, d)
            print(f'relative test tieBreak {tb:g} c0={c0:g} d={d:g}: plans {sorted(p)}  core wants {{{want}}}  {"OK" if p == {want} else "DIFFERENT"}')
