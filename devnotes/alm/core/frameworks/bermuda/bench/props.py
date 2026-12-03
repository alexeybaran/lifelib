"""FW-1 properties on a built (exported or compiled) model -- each mode prints one JSON line.

  python bench/props.py scan DIR PKG KEY PATH XSTAR [--coarse 0.05:21] [--fine 1e-4:21]
      the predicate on a grid around XSTAR (from a solve): where it switches; feasible above?
  python bench/props.py memory DIR PKG KEY PATH N [--keep]
      N trials in one process (fresh): peak RSS.  Released (default, as the solve does) or
      --keep (the Trial items held: the control that shows the measurement sees a leak)
  python bench/props.py trial DIR PKG KEY PATH B
      one trial cold in a fresh process: its summary (bit-identity across processes / orders)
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

import numpy as np  # noqa: E402

from frameworks.bermuda.solve import TrialSummary, scan  # noqa: E402
from frameworks.bermuda.bench_util import peak_rss_mb  # noqa: E402


def _opt(name, default):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else default


def _grid(spec, x):
    half, n = spec.split(':')
    return [x * (1.0 + r) for r in np.linspace(-float(half), float(half), int(n))]


def main():
    mode, folder, pkg, key, path = sys.argv[1:6]
    key, path = int(key), int(path)
    from model import export
    t0 = time.perf_counter()
    m = export.load(folder, pkg)
    P = m.Path[path]
    load = time.perf_counter() - t0

    def trial(b):
        return TrialSummary.from_tuple(P.sba_trial(b, key))

    if mode == 'scan':
        xstar = float(sys.argv[6])
        grid = sorted(set(_grid(_opt('--coarse', '0.05:21'), xstar) +
                          _grid(_opt('--fine', '1e-4:21'), xstar)))
        t1 = time.perf_counter()
        sc = scan(trial, grid)
        rows = sc['rows']
        least = min((r[0] for r in rows if r[1]), default=None)
        out = dict(mode=mode, key=key, path=path, xstar=xstar, n=len(rows),
                   switches=sc['switches'], monotone=sc['monotone'],
                   least_feasible_on_grid=least,
                   infeasible_above_xstar=[r[0] for r in rows if r[0] >= xstar and not r[1]],
                   feasible_below_xstar=[r[0] for r in rows if r[0] < xstar and r[1]],
                   rows=rows, seconds=time.perf_counter() - t1, load_s=load,
                   peak_rss_mb=peak_rss_mb())
    elif mode == 'memory':
        n = int(sys.argv[6])
        keep = '--keep' in sys.argv
        L = P.sba_b0()
        bs = [L * (0.9 + 0.3 * i / max(1, n - 1)) for i in range(n)]
        held = []
        rss = []
        t1 = time.perf_counter()
        for b in bs:
            if keep:                    # the control: the trial items kept alive
                R = P.Trial[b, key]
                for t in range(R.v0(), R.last() + 1):
                    R.cash(t)
                held.append(R)
            else:
                trial(b)
            rss.append(peak_rss_mb())
        out = dict(mode=mode, key=key, path=path, n=n, keep=keep, peak_rss_mb=peak_rss_mb(),
                   rss_after_each=rss, seconds=time.perf_counter() - t1, load_s=load)
    elif mode == 'trial':
        b = float(sys.argv[6])
        t1 = time.perf_counter()
        s = trial(b)
        out = dict(mode=mode, key=key, path=path, b=b, summary=s.as_tuple()[:-1],
                   seconds=time.perf_counter() - t1, load_s=load)
    else:
        raise SystemExit(f'unknown mode {mode}')
    print(json.dumps(out, default=float))


if __name__ == '__main__':
    main()
