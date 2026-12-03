"""Ninth check: rejection + retry on a 10x narrower face (2e-11, below HiGHS's dual tolerance 1e-10).
Problem: a 20-column near-tie block (costs c0 + a_j, a_j absolute in [0, amax]) that must cover 1 unit
(x_j <= 0.3), plus a 'rejecting' block: column z with cost -cz (a carry-like gain) under a scaled row
S*z <= S whose dual is -cz/S (|dual| < 2e-10 when S large): the first keyed pass leaves the row free
and the keys (positive) drop z -> objective rises by cz -> rejected; the retry (tol 2e-11) holds the
row if |dual| > 2e-11.  Seeds 0/7/13/99, perturbations 1e-12 (two), column order shuffled."""
import sys
sys.path.insert(0, '/home/user/alm_build/review-core1-adv/devnotes/alm/core')
import almcore_path; almcore_path.setup()
import numpy as np
from almcore.mandate import Model, Index, A, lp as L
RUNS = ((0, 0), (7, 0), (13, 0), (99, 0), (0, 1), (0, 2))


def solve(c0, amax, cz, S, seed, pert, n=20, rs=3, shuffle=None):
    rng = np.random.default_rng(rs)
    a = amax * rng.random(n)
    c = np.r_[c0 + a, -cz]
    keys = np.r_[1.0 + rng.random(n), 3.0]
    if pert:
        c = c * (1 + 1e-12 * np.random.default_rng(pert).standard_normal(len(c)))
    w = np.r_[np.ones(n), 0.0]
    z = np.r_[np.zeros(n), S]
    icap = np.r_[np.full(n, 1 / 0.3), 0.0]
    idx = np.arange(n + 1)
    if shuffle is not None:
        idx = np.random.default_rng(shuffle).permutation(n + 1)
    L.DEFAULT_OPTIONS['random_seed'] = seed
    try:
        m = Model('t')
        x = m.var('x', Index('x', n + 1, attrs=dict(c=c[idx], w=w[idx], z=z[idx], icap=icap[idx])))
        m.subject_to('need', (A.w * x).sum() >= 1.0)
        m.subject_to('zrow', (A.z * x).sum() <= S)
        m.subject_to('cap', (A.icap * x) <= 1.0)
        m.minimize(cost=(A.c * x).sum())
        m.lexkey(x, keys[idx])
        sol = m.solve()
        v = np.zeros(n + 1)
        v[idx] = np.asarray(sol[x])
        lx = sol.diagnostics.get('lex', {})
        return tuple(np.round(v, 9)), (lx.get('how'), bool(lx.get('rejected')), bool(lx.get('retry_of')),
                                       bool((lx.get('retry_of') or {}).get('rejected')))
    finally:
        L.DEFAULT_OPTIONS['random_seed'] = 0


print('c0     amax     cz      S       dual     distinct  z-values  supports(20)  lex(how,rejected,retried,first rejected)')
for c0 in (1e-3, 1.0):
    for amax in (0.0, 5e-11, 1e-10, 3e-10):
        for cz, S in ((1e-5, 1e4), (1e-5, 2e5), (1e-5, 1e6), (1e-3, 1e8), (1e-6, 1e4)):
            plans, hows = set(), set()
            for sd, pr in RUNS:
                p, h = solve(c0, amax, cz, S, sd, pr)
                plans.add(p); hows.add(h)
            for sh in (5, 6):
                p, h = solve(c0, amax, cz, S, 0, 0, shuffle=sh)
                plans.add(p); hows.add(h)
            zs = sorted({p[-1] for p in plans})
            sup = sorted({tuple(np.nonzero(np.array(p[:-1]) > 1e-9)[0]) for p in plans})
            print(f'{c0:.0e} {amax:7.0e} {cz:7.0e} {S:7.0e} {cz/S:8.1e} {len(plans):4d}  {zs}  {sup}  {sorted(hows)}', flush=True)
