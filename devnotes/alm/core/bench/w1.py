"""W1: the outer projection at full size on one path (fresh process per call; the caller
repeats under taskset -c 0).  Prints one JSON line.
usage: python bench/w1.py MODEL_DIR PACKAGE RUN [--T T]"""
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
import almcore_path  # noqa: E402
almcore_path.setup()

import runlib as RL  # noqa: E402
from model import export  # noqa: E402


def main():
    folder, pkg, r = sys.argv[1], sys.argv[2], int(sys.argv[3])
    s = int(sys.argv[sys.argv.index('--s') + 1]) if '--s' in sys.argv else 0
    RL.instrument()
    t0 = time.perf_counter()
    m = export.load(folder, pkg)
    T = int(m.Path.horizon)
    if '--T' in sys.argv:
        T = int(sys.argv[sys.argv.index('--T') + 1])
    load_s = time.perf_counter() - t0
    ph, mem, rows, R = RL.run_phased(m, s, r, T)
    created = sum(R.cohort(d).npkg for d in R.qty(R.last()) if 0 < d < 10**5) if False else None
    dec = [t for t in range(R.v0(), R.last() + 1) if R.is_decision(t)]
    bought = [int(len(R.decision(t)['units'])) if R.decision(t)['book'] else 0 for t in dec]
    res = dict(pkg=pkg, run=r, s=s, T=T, load_s=load_s, phases=ph, mem=mem,
               peak_rss_mb=RL.peak_rss_mb(), summary=RL.summary(rows),
               decisions=len(dec), created=int(sum(bought)), bought_per_decision=bought,
               offered=int(R.decision(dec[0])['n_offered']) if dec else 0,
               live=[x['live_packages'] for x in rows], calls=dict(RL.COUNTS))
    print(json.dumps(res, default=float))


if __name__ == '__main__':
    main()
