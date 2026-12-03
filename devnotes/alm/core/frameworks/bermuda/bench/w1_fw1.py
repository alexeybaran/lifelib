"""FW-1 at W1 size: the nine SBA paths, T = 600, the 5,000-unit opening book, ~1,000 candidates
at 49 annual decisions, two currencies, 1,000 MYGA policies (the core's W1, bench/w1_build.py),
with the framework's D&D haircuts and SBA strategy overrides.

usage:
  python bench/w1_fw1.py build DIR                    # export (package fw1_w1)
  python bench/w1_fw1.py compile DIR                  # compile (package core_model_cy)
  python bench/w1_fw1.py solve DIR PKG KEY [--workers N] [--procs N] [--paths a,b] [--order ...]
      KEY: 0 exact (default), 1 rule, 2 fast; --workers: collect workers (threads, 3.14t);
      --procs: worker processes (any Python; --cpus a,b,..: pin them); prints one JSON line
      --bind SRC_DIR:SRC_PKG: PKG (compiled from the small model) bound to the exported
      W1 inputs at load; --opts k=v,k=v: funding_solve options (e.g. close=0: the solver
      before F2)
  python bench/w1_fw1.py compile-small DIR            # T = 48 traced, ranges for 600
"""
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
CORE = HERE.parent.parent.parent
sys.path.insert(0, str(CORE))
sys.path.insert(0, str(CORE / 'bench'))
import almcore_path  # noqa: E402
almcore_path.setup()

import numpy as np  # noqa: E402

from frameworks.bermuda import assumptions as A, model as FM, run as RUN  # noqa: E402
from frameworks.bermuda.bench_util import peak_rss_mb  # noqa: E402

T = 600
XTOL_REL = 1e-7          # solver tolerance: 1e-7 of the liability value at the opening


def kw():
    import w1_build
    from model import prepare_books as pb
    book = pb.get_book(w1_build.N_OPEN)
    return dict(opening_book=book, opening_weights=np.ones(book.npkg),
                templates=pb.get_templates(T, w1_build.N_ISSUERS), supplier=dict(node_every=12),
                configs=A.default_configs(base=w1_build.W1), xtol=-XTOL_REL)


def small_kw():
    """The small model the compiler traces (owner, 2026-12-03): T = 48, the core's shipped
    18-unit opening book, candidate templates of 2 issuers, the same trial configurations;
    ranges declared for T = 600; W1's inputs bound at load (``compile.bind``)."""
    import w1_build
    from model import universe as U
    return dict(templates=U.template_books(48, every=12, n_issuers=2),
                configs=A.default_configs(base=w1_build.W1), xtol=-XTOL_REL,
                supplier=dict(node_every=12))


def main():
    cmd, folder = sys.argv[1], sys.argv[2]
    if cmd == 'build':
        t0 = time.perf_counter()
        s = FM.export(folder, T, package='fw1_w1', **kw())
        print(json.dumps({'export_s': s, 'total_s': time.perf_counter() - t0}))
        return
    if cmd == 'compile':            # package core_model_cy (and the export core_model)
        from frameworks.bermuda import compile as FC
        sys.exit(FC.compile_model(folder, T, **kw()))
    if cmd == 'compile-small':      # a small model compiled with ranges for T = 600
        from frameworks.bermuda import compile as FC
        sys.exit(FC.compile_model(folder, 48, ranges_T=T, **small_kw()))
    pkg, key = sys.argv[3], int(sys.argv[4])

    def opt(name, conv, default):
        return conv(sys.argv[sys.argv.index(name) + 1]) if name in sys.argv else default
    workers = opt('--workers', int, 1)
    procs = opt('--procs', int, 0)
    paths = opt('--paths', lambda x: [int(v) for v in x.split(',')],
                list(range(FM.FIRST_ID, FM.FIRST_ID + FM.N_PATHS)))
    order = opt('--order', lambda x: [int(v) for v in x.split(',')], None)
    cpus = opt('--cpus', lambda x: [int(v) for v in x.split(',')], None)
    bind = opt('--bind', lambda x: tuple(x.split(':')), None)     # SRC_DIR:SRC_PKG
    sopts = opt('--opts', lambda x: tuple((k, bool(int(v)) if k == 'close' else float(v))
                                          for k, v in (o.split('=') for o in x.split(','))),
                None)
    t0 = time.perf_counter()
    if procs:
        out, wall, workers_info = RUN.solve_processes(folder, pkg, paths, (key,), procs,
                                                      cpus=cpus, order=order, bind=bind,
                                                      solve_opts=sopts)
        load = None
    else:
        from model import export
        m = export.load(folder, pkg)
        if bind:
            from frameworks.bermuda import compile as FC
            FC.bind(m, export.load(*bind))
        if sopts is not None:
            m.Path.sba_solve_opts = sopts
        load = time.perf_counter() - t0
        out, wall = RUN.solve_paths(m, paths if order is None else order, (key,), workers)
        workers_info = None
    tab = RUN.bel_table(out, key)
    trials = {s: out[s]['sba'][key]['trials'] for s in out}
    res = dict(pkg=pkg, key=key, inner=A.INNER[key], workers=workers, procs=procs,
               solve_opts=sopts,
               paths=paths, load_s=load, solve_s=wall, total_s=time.perf_counter() - t0,
               bel=tab['bel'], binding=tab['binding'], rows=tab['rows'],
               all_converged=tab['all_converged'], trials=trials,
               trials_total=sum(trials.values()),
               seconds_per_trial=wall / max(1, sum(trials.values())) * max(1, procs or workers),
               per_path={s: out[s]['sba'][key] for s in out}, liab0=out[paths[0]]['liab0'],
               v0=out[paths[0]]['v0'], peak_rss_mb=peak_rss_mb(), workers_info=workers_info,
               gil=getattr(sys, '_is_gil_enabled', lambda: True)())
    print(json.dumps(res, default=float))


if __name__ == '__main__':
    main()
