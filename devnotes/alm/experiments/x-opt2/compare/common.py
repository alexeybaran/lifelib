"""Shared input of the comparison: the decision data as plain arrays (what any library's user
starts from) and the mandate's row bounds.  Not counted as user code of any library."""
from types import SimpleNamespace

import numpy as np

from almopt.expr import INF


def raw(D, p):
    c, h = D.cand, D.held
    R = SimpleNamespace(p=p, C=D.C, J=D.J, nb=D.nb, fx=D.fx, base=D.base, L_kr=D.L_kr,
                        band=p.kr_tol_rel * np.abs(D.L_kr) + p.kr_tol_abs,
                        liab_lad=D.liab_lad.ravel(), cash0=D.ccys['cash0'],
                        liab_v=D.ccys['liab_v'], ng=D.sells.n,
                        pf=D.fxp['from'], pt=D.fxp['to'], prate=D.fxp['rate'],
                        pcost=D.fxp['cost'])
    # coefficients below HiGHS's small_matrix_value (1e-9) are dropped by HiGHS anyway; zero
    # them here because highspy's addConstr raises on the warning they cause
    tidy = lambda a: np.where(np.abs(a) < 1e-9, 0.0, a) if a.dtype.kind == 'f' else a
    R.c = SimpleNamespace(**{k: tidy(np.asarray(v)) for k, v in c.attrs.items()})
    R.h = SimpleNamespace(**{k: tidy(np.asarray(v)) for k, v in h.attrs.items()})
    R.nc, R.nh = c.n, h.n
    R.tb = p.tiebreak_eps * (1.0 + c['hash'])
    return R


def limit_rows(R, lim):
    """(keys, lo, hi) of a group limit, as the mandate defines it (keys present in holdings
    or candidates, exemptions, per-key bounds, trivial rows dropped)."""
    keys = np.union1d(getattr(R.h, lim.attr), getattr(R.c, lim.attr))
    keys = [int(k) for k in keys if k >= 0 and int(k) not in lim.exempt]
    b = {k: (lim.min_share, lim.max_share) for k in keys}
    for k, lo, hi in lim.per_key:
        if k in b:
            b[k] = (lo, hi)
    keys = [k for k in keys if b[k][0] > 0 or b[k][1] < INF]
    return keys, [b[k][0] * R.base for k in keys], [b[k][1] * R.base for k in keys]


HIGHS_OPTS = dict(solver='simplex', presolve='off', threads=1, random_seed=0, output_flag=False)
