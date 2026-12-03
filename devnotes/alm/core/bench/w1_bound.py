"""W1 on the model compiled once from the small (parity) model, W1's inputs bound at load
(``model.compile.load_bound``), against W1 exported: every month of the runs on path 0 (cash,
value, collateral, units), liability values and key rates at every close; and the bound
model's answer to a month outside the declared range (it must raise naming the Cell and the
bound).  usage: python bench/w1_bound.py COMPILED_DIR W1_DIR [--months M] [RUN ...]
(COMPILED_DIR from ``bench/parity.py build``; W1_DIR from ``bench/w1_build.py``, exported)"""
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE.parent / 'tests'))          # the parity model's example strategies
import almcore_path  # noqa: E402,F401
almcore_path.setup()
import numpy as np  # noqa: E402

from model import export, compile as cmp  # noqa: E402

sys.path.insert(0, str(HERE))
import w1_parity as wp  # noqa: E402


def collect(m, runs, months):
    P = m.Path[0]
    out = {}
    for r in runs:
        R = P.Run[r]
        ts = range(R.v0(), min(R.last(), months) + 1)
        out[f'{r}'] = dict(
            cash=np.array([R.cash(t) @ P.fxv(t) for t in ts]),
            value=np.array([R.value(t) for t in ts]),
            coll=np.array([float((R.coll(t) @ P.fxv(t)).sum()) for t in ts]),
            units=np.array([sum(float(u.sum()) for u in R.qty(t).values()) for t in ts]))
    cl = [c for c in m.Path.closes if c <= months]
    out['liab'] = dict(value=np.array([P.liab_value(c) for c in cl]),
                       kr=np.array([P.liab_kr(c) for c in cl]).ravel())
    return out


if __name__ == '__main__':
    args = sys.argv[1:]
    months = 10 ** 9
    if '--months' in args:
        i = args.index('--months')
        months = int(args[i + 1])
        del args[i:i + 2]
    cdir, sdir = Path(args[0]).expanduser(), Path(args[1]).expanduser()
    runs = tuple(int(a) for a in args[2:]) or (0, 1, 2, 3, 4)
    t = {}
    t0 = time.perf_counter()
    src = export.load(sdir, export.PKG)
    ref = collect(src, runs, months)
    t['exported'] = time.perf_counter() - t0
    t0 = time.perf_counter()
    m = cmp.load_bound(cdir, sdir)
    t['bind'] = time.perf_counter() - t0
    t0 = time.perf_counter()
    got = collect(m, runs, months)
    t['bound_compiled'] = time.perf_counter() - t0
    try:
        R = m.Path[0].Run[runs[0]]
        R.cash(int(cmp._declared_T(cdir) or R.last()) + 10)
        beyond = 'no error'
    except Exception as e:                       # noqa: BLE001
        beyond = f'{type(e).__name__}: {str(e).splitlines()[0][:300]}'
    d = wp.diff(ref, got)
    rep = dict(runs=runs, months=months, seconds=t, horizon=int(m.Path.horizon),
               beyond_declared_range=beyond, worst_rel=max(v['rel'] for v in d.values()),
               not_bit_equal={k: v['rel'] for k, v in d.items() if not v['equal']}, detail=d)
    print(json.dumps(rep, indent=1))
