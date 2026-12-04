"""Unit costs of the ABS supplier's kernels, by direct calls on real arguments.

The compiled W1-ABS model (the small compiled model, W1-ABS's inputs bound) projects its whole
supplier while calls of the loan kernel are captured: the realised-path runs of the first deals,
and node calls with one view and with seven views at node months of about 0, 12, 60, 120 and
240 (the first call in each band).  Each captured call is then repeated with its first N loans
(N = 1, 10, 100, 1,000 where the call has them), the loans' states cut alike.  The item is the
loan-month projected (each loan from the node month to its last month with a flow:
``instr.projected_months``) and the loan-view-month (x views).  Fitted jointly over every point:
deal runs: time = a + c x loan-months; node runs: time = a + c1 x loan-months + c2 x
loan-view-months.  The tranche leg book and its valuation (``abslib.tranches.book`` /
``value``) are timed per call as captured (four tranches).

usage: python units_abs.py SMALLDIR W1ABSDIR OUT.json
"""
import json
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
os.environ.setdefault('ABS3_BUILD', '/root/alm_build/perf/abs3')
os.environ.setdefault('ALM_BUILD', '/root/alm_build/perf')
sys.path.insert(0, str(HERE.parent / 'abs3'))
import abs3_path  # noqa: E402,F401
sys.path.insert(0, str(HERE.parent / 'abs3' / 'bench'))
sys.path.insert(0, str(HERE.parent / 'core' / 'bench'))
sys.path.insert(1, str(HERE))

import numpy as np  # noqa: E402

import w1abs  # noqa: E402

pc = time.perf_counter
CAP = []
BOOKS = []
VALUES = []


def tmin(fn, reps=5, min_loop=0.02):
    per = []
    for _ in range(reps):
        k = 0
        t0 = pc()
        while True:
            fn()
            k += 1
            if pc() - t0 > min_loop or k >= 200:
                break
        per.append((pc() - t0) / k)
    return dict(min=min(per), median=float(np.median(per)), all=per)


BANDS = (0, 12, 60, 120, 240)


def fit_joint(X, t):
    """Least squares t = X @ coef, weighted by 1 / t; R^2 and the worst relative residual."""
    X, t = np.asarray(X, float), np.asarray(t, float)
    w = 1.0 / t
    coef, *_ = np.linalg.lstsq(X * w[:, None], t * w, rcond=None)
    pred = X @ coef
    ss = ((t - t.mean()) ** 2).sum()
    return dict(coef=[float(c) for c in coef], r2=float(1 - ((t - pred) ** 2).sum() / ss) if ss else None,
                max_rel_resid=float(np.max(np.abs(pred - t) / t)), points=len(t),
                rel_resid=[float(x) for x in (pred - t) / t])


def main():
    small, w1dir, outp = sys.argv[1], sys.argv[2], sys.argv[3]
    from loanlib import api
    from abslib import tranches as atr
    from instr import projected_months
    f_proj, f_book, f_value = api.project_fused, atr.book, atr.value
    seen = set()

    def cap_proj(*a, **k):
        nv = a[4].shape[0]
        v0 = int(a[1])
        kind = 'deal' if 'save_v' in k and len(k['save_v']) else 'node'
        band = max(b for b in BANDS if b <= v0)
        key = (kind, nv, band if kind == 'node' else len([c for c in CAP if c[0][0] == 'deal']))
        if key not in seen and (kind == 'node' or key[2] < 3):
            seen.add(key)
            CAP.append((key, a, k))
        return f_proj(*a, **k)

    def cap_book(*a, **k):
        if len(BOOKS) < 3:
            BOOKS.append((a, k))
        return f_book(*a, **k)

    def cap_value(*a, **k):
        if len(VALUES) < 3:
            VALUES.append((a, k))
        return f_value(*a, **k)

    api.project_fused, atr.book, atr.value = cap_proj, cap_book, cap_value
    m = w1abs.load_model(small, 'abs_model_cy', w1dir)
    P = m.Path[0]
    for x in range(int(m.Path.horizon) + 1):
        P.Market[x, -1].context()
    P.Supplier.tables()
    api.project_fused, atr.book, atr.value = f_proj, f_book, f_value
    out = dict(calls=[], book=None, value=None)
    for key, a, k in sorted(CAP, key=lambda c: str(c[0])):
        tape, v0, st = a[0], int(a[1]), a[2]
        n = len(next(iter(tape.values()))) if isinstance(tape, dict) else None
        nv, nw = a[4].shape
        lag = int(a[8])
        pts = []
        for N in (1, 10, 100, 1000):
            if n is None or N > n:
                continue
            rows = np.arange(N)
            t2 = api.take(tape, rows)
            st2 = {kk: np.ascontiguousarray(vv[rows]) for kk, vv in st.items()}
            args = (t2, v0, st2) + tuple(a[3:])
            lm = projected_months(t2, v0, lag, nw)
            pts.append(dict(n=N, loan_months=lm, loan_view_months=lm * nv, t=tmin(lambda: f_proj(*args, **k))))
        out['calls'].append(dict(kind=key[0], views=int(nv), nw=int(nw), v0=v0, loans=n, points=pts))
        print(key, n, nv, nw, v0, [(p['n'], p['loan_months'], round(p['t']['min'] * 1e3, 3)) for p in pts],
              file=sys.stderr, flush=True)
    fits = {}
    for kind in ('deal', 'node'):
        P_ = [(c['views'], p) for c in out['calls'] if c['kind'] == kind for p in c['points']]
        if not P_:
            continue
        if kind == 'deal':
            X = [[1.0, p['loan_months']] for _, p in P_]
        else:
            X = [[1.0, p['loan_months'], p['loan_view_months']] for _, p in P_]
        fits[kind] = fit_joint(X, [p['t']['min'] for _, p in P_])
        print(kind, fits[kind], file=sys.stderr, flush=True)
    out['fits'] = fits
    if BOOKS:
        a, k = BOOKS[0]
        out['book'] = tmin(lambda: f_book(*a, **k))
    if VALUES:
        a, k = VALUES[0]
        out['value'] = tmin(lambda: f_value(*a, **k))
    json.dump(out, open(outp, 'w'))
    print(json.dumps(dict(done=True)))


if __name__ == '__main__':
    sys.setrecursionlimit(100_000)
    main()
