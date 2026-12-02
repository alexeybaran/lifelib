"""Common harness of X-OPT3: instances (X-OPT2's generator, read-only from ../x-opt2), the raw
decision arrays every candidate starts from, the data sequence for repeated decisions, timing
and result output.

Every candidate module in ``cands/`` offers

    build(R)            -> M          the model, written as that library's user would
    solve(M)            -> status     hand the model to the solver and run it; sets
                                      M.t_solver (the solver's own run time) where it can
    extract(M)          -> (obj, xb, duals)   objective incl. tie-break and constant,
                                      purchases (array), {row name: dual} of non-zero duals
    update(M, R) (opt.) -> M          change the data in place for the next decision
"""
import json
import os
import platform
import resource
import statistics
import sys
import time
from types import SimpleNamespace

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
XOPT2 = os.path.join(os.path.dirname(ROOT), 'x-opt2')
for p in (XOPT2, ROOT):
    if p not in sys.path:
        sys.path.insert(0, p)
RAW = os.environ.get('XOPT3_RAW') or os.path.join(ROOT, 'results', 'raw')
os.makedirs(RAW, exist_ok=True)

HIGHS_OPTS = dict(solver='simplex', presolve='off', threads=1, random_seed=0, output_flag=False)


def instance(N, M, seed=0, sell_granularity='group'):
    """(D, p, R): almopt's decision data, the mandate parameters, the raw arrays."""
    from xo import gen
    from almopt import xmandate as xm
    from compare.common import raw
    inst = gen.Instance(N=N, M=M, seed=seed)
    st, ca, lt, mk = inst.state(), inst.cands(), inst.target(), inst.mkt()
    md = xm.default_mandate(sell_granularity=sell_granularity)
    p = md.params
    D = xm.decision_data(p, st, ca, lt, mk)
    R = raw(D, p)
    return D, p, R, md


# ------------------------------------------------------------------ data sequence

_CAND_PERT = ('kr', 'lad', 'vccy', 'carry', 'cost', 'price', 'inv', 'absinv', 'dvd', 'v',
              'vcash')
_HELD_PERT = ('kr', 'lad', 'vccy', 'carry', 'cost', 'proceeds', 'inv', 'absinv', 'dvd', 'v',
              'vcash')


def perturb(R, k, scale=0.02):
    """Decision ``k`` of a sequence: the same instruments and book (same sparsity) under a
    different market -- every exposure, value, cost and carry and the liability targets move
    by a deterministic multiplicative shock (1 + scale * z).  Decision 0 is the base."""
    if k == 0:
        return R
    rng = np.random.default_rng(1000 + k)
    S = SimpleNamespace(**vars(R))
    lvl = 1.0 + scale * rng.standard_normal()           # a common market level move

    def sh(a):
        return a * (lvl + scale * rng.standard_normal(a.shape))
    S.c = SimpleNamespace(**vars(R.c))
    S.h = SimpleNamespace(**vars(R.h))
    for k_ in _CAND_PERT:
        setattr(S.c, k_, sh(getattr(R.c, k_)))
    for k_ in _HELD_PERT:
        setattr(S.h, k_, sh(getattr(R.h, k_)))
    S.c.absinv = np.abs(S.c.inv)
    S.h.absinv = np.abs(S.h.inv)
    S.L_kr = sh(R.L_kr)
    S.band = R.p.kr_tol_rel * np.abs(S.L_kr) + R.p.kr_tol_abs
    S.liab_lad = sh(R.liab_lad)
    S.cash0 = sh(R.cash0)
    return S


# ------------------------------------------------------------------ measurement

def rss_mb():
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024


def cur_rss_mb():
    with open('/proc/self/statm') as f:
        return int(f.read().split()[1]) * os.sysconf('SC_PAGE_SIZE') / 2**20


def stats(xs):
    xs = [x for x in xs if x is not None]
    if not xs:
        return None
    return dict(min=min(xs), median=statistics.median(xs), n=len(xs))


def emit(name, rec):
    rec = dict(rec, load=os.getloadavg()[0], python=platform.python_version(),
               gil=getattr(sys, '_is_gil_enabled', lambda: True)(),
               ts=time.strftime('%Y-%m-%dT%H:%M:%S'))
    with open(os.path.join(RAW, name), 'a') as f:
        f.write(json.dumps(rec, default=float) + '\n')
    print(json.dumps(rec, default=float)[:300], flush=True)


def load_cand(lib):
    """``lib`` is a module name in cands/ optionally with a variant after ':'."""
    mod, _, var = lib.partition(':')
    m = __import__('cands.' + mod, fromlist=['build'])
    if var and hasattr(m, 'variant'):
        m.variant(var)
    return m


def reference_objective(R):
    """The objective by hand-built matrices on HiGHS (cands/scipy_m)."""
    from cands import highs_lowlevel_m as ref
    M = ref.build(R)
    ref.solve(M)
    return ref.extract(M)[0]
