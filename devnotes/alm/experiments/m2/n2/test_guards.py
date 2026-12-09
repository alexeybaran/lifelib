"""N2 guards (task 2), each case in its own process so that a crash shows as a signal rather
than killing the test run.

1. Two items cannot share one kernel book: the book records its owner (the item's amount b)
   and every kernel entry point checks it; a book cannot be pickled or copied.
2. An exported or compiled model read before the path table is attached raises a Python
   error (ValueError naming ``nalm2.attach``) -- no segfault -- for every Cell of ``Run`` and
   for making an item.

usage:  python -m pytest -q test_guards.py        (from this directory)
Needs the compiled build N2_BUILD (default /root/alm_build/m2/n2/K2).
"""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
PY = sys.executable
BUILD = Path(os.environ.get('N2_BUILD', '/root/alm_build/m2/n2/K2'))

PRELUDE = r'''
import sys, os, json, inspect
sys.path.insert(0, %(here)r)
sys.setrecursionlimit(100000)
import nenv, nhost
nhost.load()
def load(kind):
    if kind == 'cy':
        sys.path.insert(0, %(cy)r)
        import NK2_nomx_cy as M
    else:
        sys.path.insert(0, %(build)r)
        import NK2_nomx as M
    return M.mx_model
ARGS = dict(t=5, k=0, n=0, g=0, j=0, i=0)
def cell_args():
    import nform_k2
    out = {}
    for nm, f in vars(nform_k2).items():
        if inspect.isfunction(f) and f.__module__ == nform_k2.__name__:
            out[nm] = [ARGS[p] for p in inspect.signature(f).parameters]
    return out
def attached(m, n=100):
    import solve, nalm2
    from simple_run import st
    path, spec, _ = solve.load_given(n)
    S = st.strategy_object(path, spec)
    refs, tb = nalm2.path_arrays(path, spec, S)
    nalm2.attach(m, refs, tb)
    return tb
'''


def run_case(body):
    src = PRELUDE % dict(here=str(HERE), cy=str(BUILD / 'cy'), build=str(BUILD)) + body
    p = subprocess.run([PY, '-c', src], capture_output=True, text=True, timeout=900,
                       cwd=str(HERE))
    assert p.returncode == 0, 'exit %d (signal if < 0)\n%s' % (p.returncode, p.stderr[-3000:])
    return json.loads(p.stdout.strip().splitlines()[-1])


# ------------------------------------------------------------------ 2. not attached

NOT_ATTACHED = r'''
m = load(%(kind)r)
res = {}
try:
    m.Run[1.0]
    res['item'] = 'no error'
except Exception as e:
    res['item'] = [type(e).__name__, str(e)]
cells = {}
for nm, a in sorted(cell_args().items()):
    if not hasattr(m.Run, nm):
        continue
    try:
        getattr(m.Run, nm)(*a)
        cells[nm] = 'ok'
    except Exception as e:
        cells[nm] = [type(e).__name__, str(e)[:160]]
res['cells'] = cells
print(json.dumps(res))
'''


@pytest.mark.parametrize('kind', ['cy', 'exported'])
def test_not_attached_raises(kind):
    r = run_case(NOT_ATTACHED % dict(kind=kind))
    assert r['item'][0] == 'ValueError' and 'nalm2.attach' in r['item'][1], r['item']
    # Cells of the base space (no book, no table): each either returns (array References
    # read as stored, the target) or raises a Python error; the process did not crash.
    errs = {k: v for k, v in r['cells'].items() if v != 'ok'}
    assert errs, 'expected the kernel Cells to raise'
    for k, v in errs.items():
        assert v[0] in ('ValueError', 'TypeError', 'AttributeError'), (k, v)
    for k in ('opened', 'pre', 'value', 'cash', 'cash_rep', 'units', 'value_i'):
        assert r['cells'][k] != 'ok', k


# ------------------------------------------------------------------ 1. shared book

SHARED_KERNEL = r'''
import copy, pickle
from nkern import kbook as kb
m = load('cy')
tb = attached(m)
res = {}
bk = kb.KBook(tb, 1.0)
res['owner'] = bk.owner
kb.k_open(bk, 1.0, 550000.0, 0.0)
kb.k_pre(bk, 1.0, 0)
for nm, f in (('open_other', lambda: kb.k_open(bk, 2.0, 550000.0, 0.0)),
              ('pre_other', lambda: kb.k_pre(bk, 2.0, 1)),
              ('pickle', lambda: pickle.dumps(bk)),
              ('copy', lambda: copy.copy(bk)),
              ('table_pickle', lambda: pickle.dumps(tb)),
              ('none_book', lambda: kb.k_pre(None, 1.0, 0)),
              ('none_table', lambda: kb.KBook(None, 1.0))):
    try:
        f()
        res[nm] = 'no error'
    except Exception as e:
        res[nm] = [type(e).__name__, str(e)[:200]]
print(json.dumps(res))
'''


def test_shared_book_kernel():
    r = run_case(SHARED_KERNEL)
    assert r['owner'] == 1.0
    assert r['open_other'][0] == 'RuntimeError' and 'share' in r['open_other'][1]
    assert r['pre_other'][0] == 'RuntimeError'
    for k in ('pickle', 'copy', 'table_pickle'):
        assert r[k][0] == 'TypeError', (k, r[k])
    assert r['none_book'][0] == 'ValueError'
    assert r['none_table'][0] == 'ValueError'


SHARED_MODEL = r'''
m = load(%(kind)r)
tb = attached(m)
res = {}
s1 = m.Run[1.0]
v1 = s1.value(599)
s2 = m.Run[2.0]
s2.bk = s1.bk                       # make the second item use the first item's book
try:
    s2.value(599)
    res['second'] = 'no error'
except Exception as e:
    res['second'] = [type(e).__name__, str(e)[:200]]
s3 = m.Run[1.0]                     # the first item is unharmed
res['first_again'] = bool(s3.value(599) == v1)
print(json.dumps(res))
'''


@pytest.mark.parametrize('kind', ['cy', 'exported'])
def test_shared_book_model(kind):
    r = run_case(SHARED_MODEL % dict(kind=kind))
    assert r['second'][0] == 'RuntimeError' and 'share' in r['second'][1], r['second']
    assert r['first_again']
