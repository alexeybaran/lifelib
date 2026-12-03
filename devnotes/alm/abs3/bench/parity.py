"""live == exported == compiled on the ABS-3 fixture (tests/fixture.py: T = 48, paths 0 and the
stress path, the runs holding / buying / selling tranches).
usage: python bench/parity.py dry DIR     (export + the trace sample, no tracer)
       python bench/parity.py build DIR   (export + trace + compile; compile_stats.json)
       python bench/parity.py check DIR   (live, exported, compiled; prints one JSON report)"""
import json
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE.parent / 'tests'))
import abs3_path  # noqa: E402,F401

import numpy as np  # noqa: E402

import fixture as F  # noqa: E402
from absmodel import build as B, compile as cmp  # noqa: E402
from model import build as core_build  # noqa: E402

RUNS = (0, 1, 2, 3, 4, 5, 6)
PATHS = (0, F.STRESS)
DEALS = (-1, -2, -3, -4, 11, 23, 35)


def kw():
    return dict(specs=F.specs(), flow_candidates=True, liabilities='annuity',
                deals=B.make_deals(F.T, opening=F.OPENING, offers=F.OFFERS, n_new=100))


def collect(m):
    out = {}
    for s in PATHS:
        for i in DEALS:
            fb = m.Path[s].Supplier.flowbook(i)
            out[f'{s}/deal{i}'] = dict(R=fb.R, V=fb.V, E=fb.E.reshape(fb.E.shape[0], -1), K=fb.K.reshape(fb.K.shape[0], -1))
        for r in RUNS:
            R = m.Path[s].Run[r]
            rows = [R.month_row(t) for t in range(R.v0(), R.last() + 1)]
            out[f'{s}/{r}'] = dict(
                cash=np.array([x['cash'] for x in rows]), value=np.array([x['value'] for x in rows]),
                coll=np.array([x['coll'] for x in rows]),
                units=np.array([sum(float(u.sum()) for u in R.qty(t).values())
                                for t in range(R.v0(), R.last() + 1)]))
    return out


def diff(a, b):
    res = {}
    for k in a:
        d = {}
        for f in a[k]:
            x, y = np.asarray(a[k][f], float), np.asarray(b[k][f], float)
            nan_same = bool(np.array_equal(np.isnan(x), np.isnan(y)))
            ok = ~(np.isnan(x) | np.isnan(y))
            scale = max(np.abs(x[ok]).max(), 1e-300) if ok.any() else 1.0
            d[f] = dict(equal=bool(np.array_equal(x[ok], y[ok])) and nan_same,
                        rel=float(np.abs(x[ok] - y[ok]).max() / scale) if ok.any() else 0.0)
        res[k] = d
    return res


if __name__ == '__main__':
    folder = Path(sys.argv[2]).expanduser().resolve()
    if sys.argv[1] in ('dry', 'build'):
        if sys.argv[1] == 'build':
            sys.exit(cmp.compile_model(folder, F.T, jobs=4, **kw()))
        k = kw()
        from model import universe as U
        specs = dict(k.pop('specs'))
        specs.update(cmp.trace_specs(F.T, U.opening_book(), U.opening_weights()))
        print('export s', cmp.export(folder, F.T, specs=specs, **k))
        (folder / 'sample.py').write_text(cmp.SAMPLE.format(root=str(cmp.ROOT), pkg=cmp.PKG,
                                                            stress_id=core_build.STRESS_ID))
        t = time.perf_counter()
        rc = subprocess.run([sys.executable, 'sample.py'], cwd=folder).returncode
        print('sample exit', rc, 'seconds', time.perf_counter() - t)
        sys.exit(rc)
    t0 = time.perf_counter()
    out = {'live': collect(F.build())}
    tl = time.perf_counter() - t0
    times = {'live': tl}
    for pkg in ('abs_model', 'abs_model_cy'):
        t0 = time.perf_counter()
        out[pkg] = collect(cmp.load(folder, pkg))
        times[pkg] = time.perf_counter() - t0
    rep = {'live_vs_export': diff(out['live'], out['abs_model']),
           'export_vs_compiled': diff(out['abs_model'], out['abs_model_cy']),
           'live_vs_compiled': diff(out['live'], out['abs_model_cy'])}
    worst = {k: max(f['rel'] for d in v.values() for f in d.values()) for k, v in rep.items()}
    alleq = {k: all(f['equal'] for d in v.values() for f in d.values()) for k, v in rep.items()}
    print(json.dumps(dict(worst_rel=worst, bit_equal=alleq, seconds=times, detail=rep), indent=1))
