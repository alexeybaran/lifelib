"""Scenarios in parallel: Path.collect over G2++ paths with 1 / 2 / 4 workers (free-threaded
Python, exported or compiled model).  Liabilities: the annuity option (the core in isolation;
the product model's worker scaling is X-LIAB's).  usage:
  python bench/parallel.py build DIR T N_OPEN
  python bench/parallel.py run DIR PACKAGE WORKERS N_PATHS"""
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
import almcore_path  # noqa: E402
almcore_path.setup()

import numpy as np  # noqa: E402

from almcore.portfoliolib import RunSpec, StrategySpec  # noqa: E402
from model import export, prepare_books as pb  # noqa: E402


def build(folder, T, n_open):
    import w1_build
    book = pb.get_book(n_open)
    spec = RunSpec(horizon=T, strategy=StrategySpec('rule', w1_build.W1), label='parallel')
    return export.export(folder, T, opening_book=book, opening_weights=np.ones(book.npkg),
                         templates=pb.get_templates(T, w1_build.N_ISSUERS) if T == 600 else
                         pb.get_templates(T, w1_build.N_ISSUERS),
                         specs={0: spec}, liabilities='annuity', agg_runs=(0,),
                         agg_months=tuple(range(11, T, 12)))


def run(folder, pkg, workers, n_paths):
    import runlib as RL
    m = export.load(folder, pkg)
    m.Path.path_ids = tuple(range(1, n_paths + 1))
    if workers > 1:
        m._mx_collect_workers = workers
    t0 = time.perf_counter()
    res = m.Path.collect()
    dt = time.perf_counter() - t0
    tot = sum(sum(res.individual[s].runs[0]['cash'].values()) for s in m.Path.path_ids)
    print(json.dumps(dict(pkg=pkg, workers=workers, paths=n_paths, seconds=dt,
                          gil=getattr(sys, '_is_gil_enabled', lambda: True)(),
                          peak_rss_mb=RL.peak_rss_mb(), checksum=tot,
                          shortfall_t_last=res.sum.shortfall[max(res.sum.shortfall)])))


if __name__ == '__main__':
    if sys.argv[1] == 'build':
        print('export s', build(sys.argv[2], int(sys.argv[3]), int(sys.argv[4])))
    else:
        run(sys.argv[2], sys.argv[3], int(sys.argv[4]), int(sys.argv[5]))
