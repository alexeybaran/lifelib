"""Library-level parity: the oracle against the generic engine fed by the library formulas
(tables), the fused entry point, the chunked tables, 4 threads, and user CPR-by-age rates.

usage: python check_lib.py [py|compiled] [N]
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
compiled = len(sys.argv) > 1 and sys.argv[1] == 'compiled'
if compiled:
    import sysconfig
    tag = '314t' if sysconfig.get_config_var('Py_GIL_DISABLED') else '313'
    sys.path.insert(0, str(Path.home() / 'alm_build' / 'abs2' / f'lib{tag}'))
sys.path.insert(1, str(HERE))
sys.path.insert(2, str(HERE / 'tests'))

import numpy as np                      # noqa: E402
import market as M                      # noqa: E402
import oracle as O                      # noqa: E402
import params as P                      # noqa: E402
import pool as PL                       # noqa: E402
from loanlib import api, engine         # noqa: E402

print('engine:', engine.__file__)
n = int(sys.argv[2]) if len(sys.argv) > 2 else 12
pool = PL.make_pool(n, seed=3)
lnp = M.curves(1)
cp = np.array([P.PREPAY[k] for k in P.PREPAY_ORDER])
cd = np.array([P.DEFAULT[k] for k in P.DEFAULT_ORDER])
cd2 = cd.copy()
cd2[0] *= 20
cs = np.array([P.SEVERITY[k] for k in P.SEVERITY_ORDER])
mr, idx, _ = M.view(lnp, -1)
mr1, idx1 = mr[None, :].copy(), idx[None, :].copy()
lag = P.LAG
st = api.fresh_state(pool, lag)
sv = P.VDATES


def rel(a, b):
    a = np.asarray(a, float)
    b = np.asarray(b, float)
    return float(np.abs(a - b).max() / max(np.abs(b).max(), 1e-300))


worst = 0.0
for cdx in (cd, cd2):
    beh = O.Standard(default=dict(zip(P.DEFAULT_ORDER, cdx)))
    ref = O.run(pool, lnp, beh, dates=(0, 60), shocks=range(-1, 5))
    rf, ef, bf = api.project_fused(pool, 0, st, mr1, idx1, cp, cdx, cs, lag, save_v=sv, chunk=5)
    rs, es, bs = api.project_split(pool, 0, st, mr1, idx1, cp, cdx, cs, lag, save_v=sv, chunk=5)
    rc, ec, bc = api.project_chunked(pool, 0, st, mr1, idx1, cp, cdx, cs, lag, save_v=sv, chunk=5)
    print('fused == split bitwise:', np.array_equal(rf, rs), np.array_equal(ef, es),
          np.array_equal(bf, bs), ' chunked:', np.array_equal(rf, rc), np.array_equal(ef, ec),
          np.array_equal(bf, bc))
    e = max(rel(rf[0, 0, k], ref['rows'][r]) for k, r in enumerate(O.ROWS))
    es_err = 0.0
    for q, v in enumerate(sv):
        for i in range(n):
            o = O.state_of(ref['lstates'][i], v)
            es_err = max(es_err, abs(ef[i, q, 0] - o[0]) / 1e5, abs(bf[i, q] - o[2]),
                         max(abs(a - b) for a, b in zip(ef[i, q, 2:], o[3])) / 1e5)
            if o[0] > 0:
                es_err = max(es_err, abs(ef[i, q, 1] - o[1]))
    print('path rows rel err %.2e, states err %.2e' % (e, es_err))
    worst = max(worst, e, es_err)
    for v in (0, 60):
        q = sv.index(v)
        live = ref['cond'][(v, -1)]['live']
        views = M.date_views(lnp, v)
        mrv, idxv = np.ascontiguousarray(views[:, 0]), np.ascontiguousarray(views[:, 1])
        sub = api.take(pool, live)
        stv = api.state_at(ef, bf, q, live)
        a, _, _ = api.project_fused(sub, v, stv, mrv, idxv, cp, cdx, cs, lag, chunk=4)
        b, _, _ = api.project_split(sub, v, stv, mrv, idxv, cp, cdx, cs, lag, chunk=4)
        ee = max(rel(a[k, 0, j], ref['cond'][(v, k - 1)]['rows'][r])
                 for k in range(6) for j, r in enumerate(O.ROWS))
        print('date v=%d: %d live, 6 views fused == split %s, rel err %.2e'
              % (v, len(live), np.array_equal(a, b), ee))
        worst = max(worst, ee)
    rt, _, _ = api.project_fused(pool, 0, st, mr1, idx1, cp, cdx, cs, lag, save_v=sv, chunk=5,
                                 threads=4)
    print('threads 4 == 1:', np.array_equal(rt, rf))
print('WORST %.2e' % worst)
cpr = [min(1.0, a / 30.0) * 0.08 for a in range(P.NAGE)]
tab = np.array([[[1 - (1 - c) ** (1 / 12) for c in cpr]]])  # [1 row, 1 view, ages]
_, mdr, sev, _ = api.rate_tables(pool, 0, st, mr1, idx1, cp, cd, cs, lag)
rows_u, _ = api.project_tables(pool, 0, st, idx1, tab, mdr, sev, lag,
                               gp=np.zeros(n, np.int64), offp=pool['age0'])
ref_u = O.run(pool, lnp, O.ByAge(cpr=cpr), dates=())
print('user CPR by age: rel err %.2e'
      % max(rel(rows_u[0, 0, k], ref_u['rows'][r]) for k, r in enumerate(O.ROWS)))
