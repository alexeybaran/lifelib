"""Drivers of the FW-1 solve on a built (live, exported or compiled) framework model.

* ``solve_paths(m, paths, keys, workers=1)``: ``Path.collect()`` over the path ids (each path
  in a private item, released after its outputs are read); ``workers`` > 1 sets the model's
  collect workers (free-threaded Python; the export or a compiled package that supports it);
* ``solve_processes(folder, package, paths, keys, workers)``: the paths spread over worker
  **processes**, each loading the package and collecting its share (any Python; the compiled
  package on 3.13);
* ``bel_table(per_path)``: the nine-path table and the BEL (call 5, 'max').

Every function returns plain data: {path id: solve dict}, with timings."""
from __future__ import annotations

import json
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


def _worker_cmd(folder, package, paths, keys):
    code = ('import sys, json; sys.path.insert(0, %r); import almcore_path; '
            'from frameworks.bermuda import run; '
            'print("RESULT " + json.dumps(run._worker(%r, %r, %r, %r)))'
            % (str(CORE), str(folder), package, list(paths), list(keys)))
    return [sys.executable, '-c', code]


def _worker(folder, package, paths, keys):
    from model import export
    t0 = time.perf_counter()
    m = export.load(folder, package)
    load = time.perf_counter() - t0
    out, dt = solve_paths(m, paths, keys)
    from frameworks.bermuda.bench_util import peak_rss_mb
    return {'paths': {str(s): v for s, v in out.items()}, 'load_s': load, 'solve_s': dt,
            'peak_rss_mb': peak_rss_mb()}


def assign(paths, workers, order=None):
    """Paths over workers, round robin in the given order (default: as listed)."""
    order = list(paths) if order is None else list(order)
    out = [[] for _ in range(max(1, workers))]
    for i, s in enumerate(order):
        out[i % len(out)].append(s)
    return [o for o in out if o]


def solve_processes(folder, package, paths, keys=(0,), workers=4, cpus=None, order=None):
    """Spread ``paths`` over ``workers`` processes (pinned to ``cpus`` if given); wall time
    from the first start to the last finish."""
    groups = assign(paths, workers, order)
    t0 = time.perf_counter()
    procs = []
    for i, g in enumerate(groups):
        cmd = _worker_cmd(folder, package, g, keys)
        if cpus is not None:
            cmd = ['taskset', '-c', str(cpus[i % len(cpus)])] + cmd
        procs.append(subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                      text=True, env=dict(os.environ)))
    results = []
    for p in procs:
        o, e = p.communicate()
        if p.returncode != 0:
            raise RuntimeError(f'worker failed ({p.returncode}):\n{e[-4000:]}')
        line = [ln for ln in o.splitlines() if ln.startswith('RESULT ')][-1]
        results.append(json.loads(line[7:]))
    wall = time.perf_counter() - t0
    out = {}
    for r in results:
        for s, v in r['paths'].items():
            v['sba'] = {int(k): x for k, x in v['sba'].items()}
            out[int(s)] = v
    return out, wall, [{k: r[k] for k in ('load_s', 'solve_s', 'peak_rss_mb')} for r in results]


def bel_table(per_path, key=0):
    """{'bel', 'binding', 'rows': [(path id, name, x, status, trials, xtol)]} -- the BEL is
    the largest requirement (``aggregate.reduce(..., 'max')``)."""
    from almcore import aggregate
    from . import model as FM
    rows = []
    for s in sorted(per_path):
        r = per_path[s]['sba'][key]
        rows.append((s, FM.PATH_NAMES[(s - FM.FIRST_ID) % FM.N_PATHS], r['x'], r['status'],
                     r['trials'], r['xtol']))
    xs = {s: {'x': x} for s, _, x, *_ in rows}
    b = aggregate.reduce(xs, 'x', 'max')
    binding = max(rows, key=lambda r: (r[2], -r[0]))[0]
    return {'bel': b, 'binding': binding, 'rows': rows,
            'all_converged': all(r[3] == 'converged' for r in rows)}
