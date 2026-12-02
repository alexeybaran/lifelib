"""W1 (scaled): the outer projection on the compiled model with a scaled opening book.

One fresh process per call (the caller repeats it under taskset -c 0).  The compiled package
is the T-month build; the opening book and its weights are References assigned on the fresh
instance before anything is computed.  Prints one JSON line.
usage: python bench/w1.py MODEL_DIR N_OPEN SCEN   (N_OPEN < 0: sustained book of -N units) [--runtime compiled|export]"""
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import almcore_path  # noqa: E402,F401

import numpy as np  # noqa: E402

from model import export, prepare_books, run as R  # noqa: E402


def main():
    folder, n, s = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
    rt = sys.argv[sys.argv.index('--runtime') + 1] if '--runtime' in sys.argv else 'compiled'
    R.instrument()
    t0 = time.perf_counter()
    m = export.load(folder, 'xint_model_cy' if rt == 'compiled' else 'xint_model')
    if n != 0:
        book = prepare_books.get_book(n)
        m.Assets.opening_book = book
        m.Assets.opening_weights = np.ones(book.npkg)
    T = int(m.Portfolio.horizon)
    load_s = time.perf_counter() - t0
    rss0 = R.rss_mb()
    ph, out = R.run(m, s, T)
    rows = out['rows']
    res = dict(runtime=rt, n_open=n, scen=s, T=T, load_s=load_s, phases=ph,
               packages=dict(R.TIMED), calls=dict(R.COUNTS), summary=R.summary(out),
               rss_before_run_mb=rss0, rss_after_mb=R.rss_mb(), peak_rss_mb=R.peak_rss_mb(),
               live_packages=[r['live_packages'] for r in rows],
               live_flows=[r['live_flows'] for r in rows],
               cohorts=[r['cohorts'] for r in rows],
               decisions=len(out['decisions']),
               offered=sum(d['n_offered'] for d in out['decisions']),
               selected=sum(d['n_selected'] for d in out['decisions']),
               sale_months=sum(1 for r in rows if r['units_sold'] > 0))
    print(json.dumps(res, default=float))


if __name__ == '__main__':
    main()
