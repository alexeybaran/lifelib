"""Unit cost of the modelx machinery itself, on a tiny model built for the purpose: a Cell
evaluation (cache miss), a cache hit, an item-space creation -- exported (pure Python) and
compiled (modelx-cython dbca747, ranges declared as the core declares them).  Also the
instrumentation's own cost per wrapped call (instr.wrap), to correct exclusive times.

usage: python units_cells.py build DIR     (live model -> export -> compile, ~1-2 min)
       python units_cells.py run DIR PKG   (PKG = tiny_model | tiny_model_cy; one JSON line)
       python units_cells.py wrapper       (instrumentation cost; one JSON line)
"""
import json
import subprocess
import sys
import time
from pathlib import Path

import _paths  # noqa: F401
import numpy as np

pc = time.perf_counter
REPEATS = 5
SIZES = (1, 10, 100, 1000, 10000)


def _chain(t):
    return 0.0 if t < 0 else chain(t - 1) + 1.0


def _leaf(t):
    return float(t)


def _arr(t):
    return base * float(t)


def _item_c():
    return float(i)


def _item_key(i):
    return None


SAMPLE = '''
import sys
from tiny_model import mx_model as m
S = m.S
for t in range(50):
    S.chain(t); S.leaf(t); S.arr(t)
for i in range(5):
    m.I[i].c()
'''


def build(folder):
    import modelx as mx
    folder = Path(folder).resolve()
    folder.mkdir(parents=True, exist_ok=True)
    m = mx.new_model('TinyModel')
    S = m.new_space('S')
    S.base = np.ones(1000)
    S.new_cells('chain', _chain)
    S.new_cells('leaf', _leaf)
    S.new_cells('arr', _arr)
    item = m.new_space('I', formula=_item_key)
    item.new_cells('c', _item_c)
    import shutil
    if (folder / 'tiny_model').exists():
        shutil.rmtree(folder / 'tiny_model')
    m.export(folder / 'tiny_model')
    m.close()
    big = 2147483647
    spec = {'spaces': {'S': {'cells_param_size': {'t': (-1, 200001)}},
                       'I': {'cells_param_size': {'i': big}}}}
    (folder / 'spec.py').write_text(repr(spec) + '\n')
    (folder / 'sample.py').write_text(SAMPLE)
    entry = ('import sys, threading\nsys.setrecursionlimit(20_000)\n'
             'threading.stack_size(268_435_455)\n'
             'from modelx_cython.cli import entry_point_main\n'
             "sys.argv[0] = 'modelx_cython'\nentry_point_main()\n")
    t0 = pc()
    with open(folder / 'compile.log', 'w') as f:
        r = subprocess.run([sys.executable, '-c', entry, 'tiny_model', '--sample', 'sample.py',
                            '--spec', 'spec.py', '--log-level', 'INFO'], cwd=folder,
                           stdout=f, stderr=subprocess.STDOUT)
    print(json.dumps(dict(compile_s=pc() - t0, exit=r.returncode)))


def _time(fn, reps=REPEATS):
    out = []
    for _ in range(reps):
        t0 = pc()
        fn()
        out.append(pc() - t0)
    return out


def run(folder, pkg):
    sys.path.insert(0, str(Path(folder).resolve()))
    import importlib
    sys.setrecursionlimit(100_000)
    mod = importlib.import_module(pkg)
    m = mod.mx_model
    S = m.S
    res = dict(pkg=pkg, sizes=list(SIZES), repeats=REPEATS, cases={})

    def loop_only(n):
        def f():
            for t in range(n):
                pass
        return f

    cases = res['cases']
    for n in SIZES:
        rec = {}
        # evaluation: a leaf Cell, every argument new (fresh model state per repeat: the cache
        # is cleared by clear_all-free means -- new arguments offset per repeat)
        ev, hit, chain_ev, arr_ev, item_new, item_hit = [], [], [], [], [], []
        for rep in range(REPEATS):
            off = 10_000 * (rep + 1) + (0 if n < 10_000 else 50_000 * rep)
            off = (rep + 1) * 20_000
            rng = range(off, off + n)
            t0 = pc()
            for t in rng:
                S.leaf(t)
            ev.append(pc() - t0)
            t0 = pc()
            for t in rng:
                S.leaf(t)
            hit.append(pc() - t0)
            t0 = pc()
            for t in rng:
                S.arr(t)
            arr_ev.append(pc() - t0)
            t0 = pc()
            for t in rng:
                S.chain(t)            # evaluates chain(t); chain(t-1) is a hit after the first
            chain_ev.append(pc() - t0)
            ids = range(off, off + min(n, 1000))
            t0 = pc()
            for i in ids:
                m.I[i]
            item_new.append(pc() - t0)
            t0 = pc()
            for i in ids:
                m.I[i]
            item_hit.append(pc() - t0)
        lo = _time(loop_only(n))
        rec = dict(leaf_eval_s=ev, leaf_hit_s=hit, arr1000_eval_s=arr_ev, chain_eval_s=chain_ev,
                   item_create_s=item_new, item_hit_s=item_hit, items=min(n, 1000), loop_s=lo)
        cases[n] = rec
    print(json.dumps(res))


def wrapper():
    """Cost of instr.wrap per call: the exclusive time a wrapped no-op records (``self``) and
    the time it adds to the frame that calls it (``parent``), from a parent that makes K calls
    of a no-op, wrapped and not."""
    import instr
    import types as _t

    ns = _t.SimpleNamespace()

    def noop(x):
        return x
    ns.noop = noop

    def parent(k):
        f = ns.noop
        for i in range(k):
            f(i)
    ns.parent = parent
    K = 100_000
    plain = min(_time(lambda: parent(K), 7))
    instr.wrap(ns, 'noop', 'calib.noop')
    instr.wrap(ns, 'parent', 'calib.parent')
    instr.reset()
    walls = []
    for _ in range(7):
        instr.reset()
        t0 = pc()
        ns.parent(K)
        walls.append(pc() - t0)
    r = instr.REC
    self_per = r['calib.noop'].excl / r['calib.noop'].n
    parent_excess = (r['calib.parent'].excl - plain) / K
    wall_per = (min(walls) - plain) / K
    print(json.dumps(dict(K=K, plain_parent_s=plain, self_excl_per_call_s=self_per,
                          parent_excl_excess_per_child_s=parent_excess,
                          wall_excess_per_call_s=wall_per,
                          bookkeeping_per_call_s=instr.OVER[0] / r['calib.noop'].n)))


if __name__ == '__main__':
    a = sys.argv
    if a[1] == 'build':
        build(a[2])
    elif a[1] == 'run':
        run(a[2], a[3])
    else:
        wrapper()
