"""Where a W1 trial's time goes (fresh process, one path): the path's shared work (market,
liabilities, the opening book's valuation -- paid by the first trial), then later trials, with
the time inside the core's package functions (the core's ``bench/runlib.instrument``: assetlib,
marketlib, portfoliolib, mandate calls; the rest is the Cells' own work).
usage: python bench/split.py DIR PKG KEY PATH"""
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
CORE = HERE.parent.parent.parent
sys.path[:0] = [str(CORE), str(CORE / 'bench')]
import almcore_path  # noqa: E402
almcore_path.setup()

import runlib as RL  # noqa: E402

from frameworks.bermuda.solve import TrialSummary  # noqa: E402
from frameworks.bermuda.bench_util import peak_rss_mb  # noqa: E402


def main(folder, pkg, key, path):
    from model import export
    RL.instrument()
    t0 = time.perf_counter()
    m = export.load(folder, pkg)
    load = time.perf_counter() - t0
    P = m.Path[int(path)]
    out = dict(pkg=pkg, key=int(key), path=int(path), load_s=load)
    t = time.perf_counter()
    L = P.sba_b0()
    out['liab0_s'] = time.perf_counter() - t
    t = time.perf_counter()
    P.sba_liab_end(int(key))
    out['liab_end_s'] = time.perf_counter() - t
    phases = []
    for i, f in enumerate((1.0, 0.97, 1.03)):
        for d in (RL.TIMED, RL.SELF, RL.COUNTS):
            d.clear()
        t = time.perf_counter()
        s = TrialSummary.from_tuple(P.sba_trial(L * f, int(key)))
        dt = time.perf_counter() - t
        inside = dict(sorted(((k, round(v, 3)) for k, v in RL.TIMED.items()),
                             key=lambda kv: -kv[1])[:12])
        phases.append(dict(trial=i, b=L * f, feasible=s.feasible, seconds=dt,
                           # (review m7) each second once: the core's exclusive times
                           package_s=round(sum(RL.SELF.values()), 3),
                           package_self=dict(sorted(((k, round(v, 3))
                                                     for k, v in RL.SELF.items()),
                                                    key=lambda kv: -kv[1])),
                           top=inside,
                           calls=dict(RL.COUNTS)))
    out['trials'] = phases
    out['peak_rss_mb'] = peak_rss_mb()
    print(json.dumps(out, default=float))


if __name__ == '__main__':
    main(*sys.argv[1:5])
