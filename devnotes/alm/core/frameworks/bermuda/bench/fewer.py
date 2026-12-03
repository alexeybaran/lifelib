"""F2 (fewer trials): one solve of the nine paths with given solve options, in a fresh process,
on a built package; and the before / after comparison (trials per path, answers, statuses).

usage:
  python bench/fewer.py solve DIR PKG KEYS OUT.json [OPT=VALUE ...] [--bind SRC_DIR:SRC_PKG]
      KEYS: comma-separated configuration keys; OPT=VALUE: ``funding_solve`` options set
      through ``Path.sba_solve_opts`` (e.g. close=0 for the solver before F2)
  python bench/fewer.py compare BEFORE.json AFTER.json
"""
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
CORE = HERE.parent.parent.parent
sys.path.insert(0, str(CORE))
import almcore_path  # noqa: E402
almcore_path.setup()

from frameworks.bermuda import model as FM, run as RUN  # noqa: E402


def _val(v):
    for conv in (int, float):
        try:
            return conv(v)
        except ValueError:
            pass
    return v


def solve(folder, pkg, keys, out, *opts):
    from model import export
    bind = None
    if '--bind' in opts:
        i = opts.index('--bind')
        bind = tuple(opts[i + 1].split(':'))
        opts = opts[:i] + opts[i + 2:]
    so = tuple((k, bool(int(v)) if k == 'close' else _val(v))
               for k, v in (o.split('=') for o in opts))
    t0 = time.perf_counter()
    m = export.load(folder, pkg)
    if bind:
        from frameworks.bermuda import compile as FC
        FC.bind(m, export.load(*bind))
    m.Path.sba_solve_opts = so
    keys = tuple(int(k) for k in keys.split(','))
    paths = tuple(range(FM.FIRST_ID, FM.FIRST_ID + FM.N_PATHS))
    res, dt = RUN.solve_paths(m, paths, keys)
    rows = {f'{s}/{k}': {kk: r[kk] for kk in ('x', 'status', 'trials', 'phases', 'history')}
            for s, v in res.items() for k, r in v['sba'].items()}
    json.dump(dict(pkg=pkg, opts=so, keys=keys, solve_s=dt, total_s=time.perf_counter() - t0,
                   rows=rows, bel={k: RUN.bel_table(res, k)['bel'] for k in keys}),
              open(out, 'w'), indent=1)
    print(json.dumps(dict(opts=so, solve_s=round(dt, 1),
                          trials=sum(r['trials'] for r in rows.values()))))


def compare(a, b):
    A, B = json.load(open(a)), json.load(open(b))
    out = dict(before=A['opts'], after=B['opts'], per_key={})
    keys = sorted({k.split('/')[1] for k in A['rows']})
    for key in keys:
        rows = []
        for r in sorted(A['rows']):
            if r.split('/')[1] != key:
                continue
            ra, rb = A['rows'][r], B['rows'][r]
            rows.append(dict(path=int(r.split('/')[0]), trials_before=ra['trials'],
                             trials_after=rb['trials'], x_before=ra['x'], x_after=rb['x'],
                             dx=rb['x'] - ra['x'], status=(ra['status'], rb['status'])))
        out['per_key'][key] = dict(
            trials_before=sum(r['trials_before'] for r in rows),
            trials_after=sum(r['trials_after'] for r in rows),
            max_abs_dx=max(abs(r['dx']) for r in rows),
            bel_before=A['bel'][key], bel_after=B['bel'][key], rows=rows)
    print(json.dumps(out, indent=1))


if __name__ == '__main__':
    if sys.argv[1] == 'solve':
        solve(*sys.argv[2:])
    else:
        compare(*sys.argv[2:4])
