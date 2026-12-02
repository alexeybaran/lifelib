"""Exported scoped collect with collect workers on free-threaded Python (GIL off).

Run:
  PYTHONPATH=/home/user/alm_build/p-scope/modelx /home/user/.venv-alm-ft/bin/python r09_freethreaded_export.py

Path is collected over 16 paths on 4 workers; each path item bisects with scoped
Trial.collect(_space, x) calls (serial inside the worker).  Variants:
  plain    : Trial items read only the path item and their own Cells
  durable  : Trial items also read a durable, unlocked Cells of a static Space
             (Data.curve(t)) -- the case the design's 6.3 says must be locked
  locked   : as durable, exported with locked_spaces=['Data']
Checks answers against the serial run and that the registry is empty afterwards.
"""
import importlib
import pathlib
import shutil
import sys
import tempfile
import modelx as mx

tmp = pathlib.Path(tempfile.mkdtemp(prefix='pscope_ft_'))
sys.path.insert(0, str(tmp))


def bisect(pred, lo, hi, tol):
    while hi - lo > tol:
        mid = 0.5 * (lo + hi)
        if pred(mid):
            hi = mid
        else:
            lo = mid
    return hi


def _solve():
    return bisect(lambda x: Trial.collect(_space, x).sum.gap >= 0.0, 0.0, 1e4, 1e-6)


def _gap_plain():
    return sum(x - path.need() * (1 + 0.0001 * t) for t in range(20))


def _gap_durable():
    return sum(x - path.need() * Data.curve(t) for t in range(20))


def build(variant):
    m = mx.new_model('FT_' + variant)
    Data = m.new_space('Data')
    Data.new_cells('curve', lambda t: 1 + 0.0001 * t)
    Trial = m.new_space('Trial', formula=lambda path, x, one: None, refs={'ones': (0,), 'Data': Data})
    Trial.new_cells('gap', _gap_plain if variant == 'plain' else _gap_durable)
    Trial.set_collect(over={'one': 'ones'}, outputs=lambda: {'sum': {'gap': gap()}})
    Path = m.new_space('Path', formula=lambda k: None,
                       refs={'Trial': Trial, 'ks': tuple(range(16)), 'bisect': bisect})
    Path.new_cells('need', lambda: 100.0 + k)
    Path.new_cells('solve', _solve)
    Path.set_collect(over={'k': 'ks'}, outputs=lambda: {'individual': {'x': solve()}})
    return m


for variant, locked in (('plain', None), ('durable', None), ('locked', ['Data'])):
    m = build(variant)
    name = 'ft_' + variant
    m.export(tmp / name, **({'locked_spaces': locked} if locked else {}))
    live = {k: r.x for k, r in m.Path.collect().individual.items()}
    m.close()
    pkg = importlib.import_module(name)
    sysmod = importlib.import_module(name + '._mx_sys')
    e = pkg.mx_model
    bad = 0
    for rep in range(10):
        e.Path._mx_collect_cache.clear()
        e.Data._v_curve.clear() if hasattr(e.Data, '_v_curve') and isinstance(e.Data._v_curve, dict) else None
        e._mx_collect_workers = 4
        try:
            got = {k: r.x for k, r in e.Path.collect().individual.items()}
        except Exception as exc:
            print(variant, 'rep', rep, 'raised', type(exc).__name__, exc)
            bad += 1
            continue
        if got != live:
            bad += 1
    print('%-8s GIL=%s  10 parallel runs, mismatches vs live: %d; registry left: %d; Trial cache: %d' % (
        variant, sys._is_gil_enabled(), bad, len(sysmod._SCOPES), len(e.Trial._mx_collect_cache)))

shutil.rmtree(tmp, ignore_errors=True)
