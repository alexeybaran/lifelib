"""(c) Two columns, x1 + x2 >= 1, x <= 1; c1 = c0, c2 = c0 (1 + d); key2 < key1 (the pass
prefers x2).  Overridden (x2 = 1) iff the pass treats the gap c0 d as a tie: an absolute test."""
import sys, json
sys.path.insert(0, '/home/user/alm_build/review-core1-adv/devnotes/alm/core')
import almcore_path; almcore_path.setup()
import numpy as np
from almcore.mandate import Model, Index, A, lp as L
keys = np.array([1.9, 1.1])
print('c0      rel_d   abs_gap  plan(x1,x2) seeds0/7/13/99+2pert   given_up_rel')
for c0 in (1e-4, 1e-3, 1e-2, 1e-1, 1.0, 10.0):
    for d in (1e-8, 1e-7, 1e-6, 1e-5, 1e-4):
        plans = set(); g = []
        for sd, pr in ((0, 0), (7, 0), (13, 0), (99, 0), (0, 1), (0, 2)):
            c = np.array([c0, c0 * (1 + d)])
            if pr:
                c = c * (1 + 1e-12 * np.random.default_rng(pr).standard_normal(2))
            L.DEFAULT_OPTIONS['random_seed'] = sd
            m = Model('t'); x = m.var('x', Index('x', 2, attrs=dict(c=c)))
            m.subject_to('need', x.sum() >= 1.0); m.subject_to('cap', x <= 1.0)
            m.minimize(cost=(A.c * x).sum()); m.lexkey(x, keys)
            v = np.asarray(m.solve()[x]); L.DEFAULT_OPTIONS['random_seed'] = 0
            plans.add(tuple(np.round(v, 9))); g.append((np.array([c0, c0 * (1 + d)]) @ v - c0) / c0)
        print(f'{c0:7.0e} {d:7.0e} {c0*d:8.0e}  {sorted(plans)}  {max(g):.1e}')
