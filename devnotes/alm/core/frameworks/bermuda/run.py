"""Drivers of the FW-1 solve on a built (live, exported or compiled) framework model.

* ``solve_paths(m, paths, keys, workers=1)``: ``Path.collect()`` over the path ids (each path
  in a private item, released after its outputs are read); ``workers`` > 1 sets the model's
  collect workers (free-threaded Python; the export or a compiled package that supports it);
* ``solve_processes(folder, package, paths, keys, workers)``: the paths over a pool of worker
  **processes** (each loads the package once and takes the next path; any Python, the
  compiled package on 3.13);
* ``bel_table(per_path)``: the nine-path table and the BEL (call 5, 'max').

Every function returns plain data: {path id: solve dict}, with timings."""
from __future__ import annotations

import json
import math
import os
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
CORE = HERE.parent.parent


def _individual(res, s):
    x = res.individual[s]
    return (x.sba, x.liab0, x.v0) if hasattr(x, 'sba') else (x['sba'], x['liab0'], x['v0'])


def solve_paths(m, paths, keys=(0,), workers=1):
    """Solve ``paths`` for the trial configurations ``keys`` through Path.collect."""
    m.Path.path_ids = tuple(paths)
    m.Path.sba_keys = tuple(keys)
    if workers > 1:
        m._mx_collect_workers = int(workers)
    t0 = time.perf_counter()
    res = m.Path.collect()
    dt = time.perf_counter() - t0
    out = {}
    for s in paths:
        sba, liab0, v0 = _individual(res, s)
        out[int(s)] = {'sba': {int(k): dict(v) for k, v in sba.items()}, 'liab0': float(liab0),
                       'v0': float(v0)}
    return out, dt


_M = None


def _init(folder, package, cpus, counter, bind=None, solve_opts=None):
    """Worker process: pin to its CPU, load the package once (and bind a large case's
    inputs to it: ``bind`` = (exported folder, package), ``compile.bind``); ``solve_opts``:
    ``funding_solve`` options for every path (set before any path item is made)."""
    global _M
    with counter.get_lock():
        i = counter.value
        counter.value += 1
    if cpus:
        os.sched_setaffinity(0, {int(cpus[i % len(cpus)])})
    from model import export
    t0 = time.perf_counter()
    _M = export.load(folder, package)
    if bind:
        from frameworks.bermuda import compile as FC
        FC.bind(_M, export.load(*bind))
    if solve_opts is not None:
        _M.Path.sba_solve_opts = tuple(solve_opts)
    _M._fw_load_s = time.perf_counter() - t0
    _M._fw_worker = i


def _task(arg):
    s, keys = arg
    from frameworks.bermuda.bench_util import peak_rss_mb
    t0 = time.perf_counter()
    out, dt = solve_paths(_M, (s,), keys)
    return {'path': s, 'result': out[s], 'solve_s': dt, 'worker': _M._fw_worker,
            'load_s': _M._fw_load_s, 'pid': os.getpid(), 'peak_rss_mb': peak_rss_mb(),
            'start': t0}


def solve_processes(folder, package, paths, keys=(0,), workers=4, cpus=None, order=None,
                    bind=None, solve_opts=None):
    """The paths over ``workers`` processes, dynamically (each worker loads the package once
    and takes the next path when it finishes one; ``order``: the queue's order), pinned to
    ``cpus`` if given.  Wall time from the pool's start to the last path's end, model loading
    included."""
    import multiprocessing as mp
    ctx = mp.get_context('fork')
    counter = ctx.Value('i', 0)
    queue = list(paths) if order is None else list(order)
    t0 = time.perf_counter()
    with ctx.Pool(workers, initializer=_init,
                  initargs=(str(folder), package, cpus, counter, bind, solve_opts)) as pool:
        done = list(pool.imap_unordered(_task, [(s, tuple(keys)) for s in queue]))
    wall = time.perf_counter() - t0
    out = {d['path']: d['result'] for d in done}
    info = [{k: d[k] for k in ('path', 'worker', 'pid', 'solve_s', 'load_s', 'peak_rss_mb',
                               'start')} for d in done]
    return out, wall, info


def bel_table(per_path, key=0):
    """{'bel', 'binding', 'status', 'rows': [(path id, name, x, status, trials, xtol)], ...}:
    the BEL is the largest requirement (``aggregate.reduce(..., 'max')``) over the paths that
    converged; if any did not, ``status`` is 'incomplete' and ``not_converged`` names them --
    the number is then a lower bound, never silently a BEL (review m6).  The binding path is
    the largest x, ties to the lowest path id (deterministic).  ``monotonicity_verified``:
    every path's solve verified a step below its answer (review m2)."""
    from almcore import aggregate
    from . import model as FM
    rows = []
    for s in sorted(per_path):
        r = per_path[s]['sba'][key]
        rows.append((s, FM.PATH_NAMES[(s - FM.FIRST_ID) % FM.N_PATHS], r['x'], r['status'],
                     r['trials'], r['xtol']))
    ok = [row for row in rows if row[3] == 'converged']
    bad = [row[0] for row in rows if row[3] != 'converged']
    b = aggregate.reduce({row[0]: {'x': row[2]} for row in ok}, 'x', 'max') if ok else math.nan
    binding = max(ok, key=lambda r: (r[2], -r[0]))[0] if ok else None
    verified = all(per_path[s]['sba'][key].get('monotonicity_verified', False) for s in per_path)
    return {'bel': b, 'binding': binding, 'rows': rows, 'all_converged': not bad,
            'status': 'converged' if not bad else 'incomplete', 'not_converged': bad,
            'monotonicity_verified': verified}
