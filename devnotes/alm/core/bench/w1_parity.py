"""Exported vs compiled W1 on the FULL horizon (600 months): every month of runs 0-3 on path 0
(cash, value, collateral, units), liability values and key rates at every close; and the
compiled model's answer to an argument outside a declared range (it must raise naming the Cell
and the bound).  usage: python bench/w1_parity.py DIR [RUN ...]  (DIR from bench/w1_build.py
... compile; runs 0-4 by default)"""
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import almcore_path  # noqa: E402,F401
almcore_path.setup()
import numpy as np  # noqa: E402

from model import export  # noqa: E402

RUNS = (0, 1, 2, 3, 4)


def collect(m):
    P = m.Path[0]
    out = {}
    for r in RUNS:
        R = P.Run[r]
        ts = range(R.v0(), R.last() + 1)
        out[f'{r}'] = dict(
            cash=np.array([R.cash(t) @ P.fxv(t) for t in ts]),
            value=np.array([R.value(t) for t in ts]),
            coll=np.array([float((R.coll(t) @ P.fxv(t)).sum()) for t in ts]),
            units=np.array([sum(float(u.sum()) for u in R.qty(t).values()) for t in ts]))
    cl = [c for c in m.Path.closes]
    out['liab'] = dict(value=np.array([P.liab_value(c) for c in cl]),
                       kr=np.array([P.liab_kr(c) for c in cl]).ravel())
    return out


def diff(a, b):
    res = {}
    for k in a:
        for f in a[k]:
            x, y = a[k][f], b[k][f]
            ok = ~(np.isnan(x) | np.isnan(y))
            scale = max(np.abs(x[ok]).max(), 1e-300) if ok.any() else 1.0
            res[f'{k}.{f}'] = dict(equal=bool(np.array_equal(x[ok], y[ok])),
                                   rel=float(np.abs(x[ok] - y[ok]).max() / scale) if ok.any() else 0.0)
    return res


if __name__ == '__main__':
    folder = Path(sys.argv[1]).expanduser()
    if len(sys.argv) > 2:
        RUNS = tuple(int(a) for a in sys.argv[2:])
    t = {}
    out = {}
    for pkg in ('core_model', 'core_model_cy'):
        t0 = time.perf_counter()
        m = export.load(folder, pkg)
        out[pkg] = collect(m)
        t[pkg] = time.perf_counter() - t0
    # beyond a declared range: month T + 10 of run 0 (declared t in [-1, T + 1))
    try:
        R = m.Path[0].Run[0]
        R.cash(R.last() + 10 + 1)
        beyond = 'no error'
    except Exception as e:                       # noqa: BLE001
        beyond = f'{type(e).__name__}: {str(e).splitlines()[0][:300]}'
    d = diff(out['core_model'], out['core_model_cy'])
    rep = dict(seconds=t, beyond_declared_range=beyond,
               worst_rel=max(v['rel'] for v in d.values()),
               not_bit_equal={k: v['rel'] for k, v in d.items() if not v['equal']}, detail=d)
    print(json.dumps(rep, indent=1))
