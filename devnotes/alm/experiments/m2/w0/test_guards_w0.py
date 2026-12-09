"""W0 guards (N2's and W1's, on the base model), each case in its own process so that a crash
shows as a signal rather than killing the test run.

1. An exported or compiled model read before the path registry is attached raises a Python error
   (ValueError naming ``w0alm.attach``) for making an item, and every Cell of the base Space
   ``Run`` (no book, no table) either returns or raises a Python error -- no segfault (N2).
2. Two items cannot share one kernel book: the book records its owner (the item's path and
   amount) and every kernel entry checks it; reassigning item A's book to item B raises on B's
   first kernel call; an item of another path with the same amount is refused too; a book and a
   path table cannot be pickled or copied (N2, W1).
3. The months run in order, each once: a kernel entry for month t before month t - 1 closed
   raises (W1).
4. The path's arrays the runs read are read-only.

usage:  python -m pytest -q test_guards_w0.py      (needs the build in W0_BUILD)
-> results/guards.json
"""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
PY = sys.executable
BUILD = Path(os.environ.get('W0_BUILD', '/root/alm_build/m2/w0/b_O0'))

PRELUDE = r'''
import sys, json, pickle, copy, inspect
sys.path.insert(0, %(here)r)
sys.setrecursionlimit(100000)
import w0env, w0alm, w0path
kr = w0path.kernel()
def load(kind):
    if kind == 'cy':
        sys.path.insert(0, %(cy)r)
        import W0_nomx_cy as M
    else:
        sys.path.insert(0, %(build)r)
        import W0_nomx as M
    return M.mx_model
def inputs():
    return {0: dict(mode='simple', n=100, liab='cap'),
            1: dict(mode='simple', n=100, liab='cap', capture='/root/alm_build/m2/capture_p1')}
def err(f):
    try:
        f()
        return 'no error'
    except Exception as e:
        return [type(e).__name__, str(e)[:200]]
ARGS = dict(t=5, k=0, n=0, g=0, j=0, r=0)
def cell_args():
    import w0form
    out = {}
    for nm, f in vars(w0form).items():
        if inspect.isfunction(f) and f.__module__ == w0form.__name__:
            out[nm] = [ARGS[p] for p in inspect.signature(f).parameters]
    return out
'''


def run_case(body):
    src = PRELUDE % dict(here=str(HERE), cy=str(BUILD / 'cy'), build=str(BUILD)) + body
    p = subprocess.run([PY, '-c', src], capture_output=True, text=True, timeout=900, cwd=str(HERE),
                       env={**os.environ, 'OPENBLAS_NUM_THREADS': '1'})
    assert p.returncode == 0, 'exit %d (signal if < 0)\n%s' % (p.returncode, p.stderr[-3000:])
    return json.loads(p.stdout.strip().splitlines()[-1])


def _record(name, res):
    out = HERE / 'results' / f'guards{os.environ.get("W0_TAG", "")}.json'
    d = json.loads(out.read_text()) if out.exists() else {}
    d[name] = res
    out.write_text(json.dumps(d, indent=1))


# ------------------------------------------------------------------ 1. not attached

NOT_ATTACHED = r'''
m = load(%(kind)r)
res = {'item': err(lambda: m.Run[0, 1.0].value(0)), 'path': err(lambda: m.Path[0])}
cells = {}
for nm, a in sorted(cell_args().items()):
    if not hasattr(m.Run, nm):
        continue
    r = err(lambda: getattr(m.Run, nm)(*a))
    cells[nm] = 'ok' if r == 'no error' else r
res['cells'] = cells
print(json.dumps(res))
'''


@pytest.mark.parametrize('kind', ['cy', 'nomx'])
def test_not_attached(kind):
    r = run_case(NOT_ATTACHED % dict(kind=kind))
    _record(f'not_attached_{kind}', r)
    assert r['item'][0] == 'ValueError' and 'w0alm.attach' in r['item'][1], r['item']
    assert r['path'][0] == 'ValueError' and 'w0alm.attach' in r['path'][1], r['path']
    errs = {k: v for k, v in r['cells'].items() if v != 'ok'}
    assert errs, 'expected the kernel Cells to raise'
    for k, v in errs.items():
        # a Python error, not a crash (the base Space's placeholder arrays have one element:
        # an element read past it is an IndexError)
        assert v[0] in ('ValueError', 'TypeError', 'AttributeError', 'IndexError'), (k, v)
    for k in ('opened', 'pre', 'value', 'cash', 'cash_rep', 'units', 'value_i', 'plan'):
        assert r['cells'][k] != 'ok', k


# ------------------------------------------------------------------ 2. shared book

SHARED_KERNEL = r'''
m = load('cy')
w0alm.attach(m, inputs())
tb = m.Path[0].tb
res = {}
bk = kr.WBook(tb, 0, 1.0)
res['owner'] = [bk.owner_p, bk.owner]
kr.k_open(bk, 0, 1.0, 550000.0, 0.0)
kr.k_pre(bk, 0, 1.0, 0)
for nm, f in (('open_other', lambda: kr.k_open(bk, 0, 2.0, 550000.0, 0.0)),
              ('pre_other', lambda: kr.k_pre(bk, 0, 2.0, 1)),
              ('pre_other_path', lambda: kr.k_pre(bk, 1, 1.0, 1)),
              ('pickle', lambda: pickle.dumps(bk)),
              ('copy', lambda: copy.copy(bk)),
              ('table_pickle', lambda: pickle.dumps(tb)),
              ('table_copy', lambda: copy.copy(tb)),
              ('none_book', lambda: kr.k_pre(None, 0, 1.0, 0)),
              ('none_table', lambda: kr.WBook(None, 0, 1.0))):
    res[nm] = err(f)
print(json.dumps(res))
'''


def test_shared_book_kernel():
    r = run_case(SHARED_KERNEL)
    _record('shared_book_kernel', r)
    assert r['owner'] == [0, 1.0]
    assert r['open_other'][0] == 'RuntimeError' and 'share' in r['open_other'][1]
    assert r['pre_other'][0] == 'RuntimeError'
    assert r['pre_other_path'][0] == 'RuntimeError'
    for k in ('pickle', 'copy', 'table_pickle', 'table_copy'):
        assert r[k][0] == 'TypeError', (k, r[k])
    assert r['none_book'][0] == 'ValueError'
    assert r['none_table'][0] == 'ValueError'


SHARED_MODEL = r'''
m = load(%(kind)r)
w0alm.attach(m, inputs())
res = {}
s1 = m.Run[0, 1.0]
v1 = s1.value(599)
s2 = m.Run[0, 2.0]
s2.bk = s1.bk                       # the second item made to use the first item's book
res['second'] = err(lambda: s2.value(599))
s3 = m.Run[1, 1.0]                  # same amount, other path
s3.bk = s1.bk
res['other_path'] = err(lambda: s3.value(599))
res['first_again'] = bool(m.Run[0, 1.0].value(599) == v1)
print(json.dumps(res))
'''


@pytest.mark.parametrize('kind', ['cy', 'nomx'])
def test_shared_book_model(kind):
    r = run_case(SHARED_MODEL % dict(kind=kind))
    _record(f'shared_book_model_{kind}', r)
    assert r['second'][0] == 'RuntimeError' and 'share' in r['second'][1], r['second']
    assert r['other_path'][0] == 'RuntimeError' and 'share' in r['other_path'][1], r['other_path']
    assert r['first_again']


# ------------------------------------------------------------------ 3. months in order

def test_month_order():
    r = run_case(r'''
m = load('cy')
w0alm.attach(m, inputs())
tb = m.Path[0].tb
bk = kr.WBook(tb, 0, 7.0)
res = {}
res['pre_before_open'] = err(lambda: kr.k_pre(bk, 0, 7.0, 0))
kr.k_open(bk, 0, 7.0, 1e6, 0.0)
res['close_before_plan'] = err(lambda: kr.k_close(bk, 0, 7.0, 0))
res['pre_skipping'] = err(lambda: kr.k_pre(bk, 0, 7.0, 2))
res['decide_before_pre'] = err(lambda: kr.k_decide(bk, 0, 7.0, 11, 0.0, 0.0))
res['wrong_key'] = err(lambda: kr.k_pre(bk, 0, 8.0, 0))
res['month_range'] = err(lambda: kr.k_pre(bk, 0, 7.0, 600))
print(json.dumps(res))''')
    _record('month_order', r)
    for k in ('pre_before_open', 'close_before_plan', 'pre_skipping', 'decide_before_pre'):
        assert r[k][0] == 'RuntimeError', k
    assert r['wrong_key'][0] == 'RuntimeError' and r['month_range'][0] == 'IndexError'


# ------------------------------------------------------------------ 4. read-only path arrays

def test_read_only_arrays():
    r = run_case(r'''
m = load('cy')
w0alm.attach(m, inputs())
P = m.Path[0]
s = m.Run[0, 0.0]
s.value(0)
res = {nm: err(lambda: getattr(P, nm).__setitem__(0, 1)) for nm in
       ('acc_a', 'fxf_a', 'isdec_a', 'csa_ccy_a')}
res['run_acc'] = err(lambda: s.acc_a.__setitem__(0, 1))
print(json.dumps(res))''')
    _record('read_only_arrays', r)
    for k, v in r.items():
        assert v[0] == 'ValueError' and 'read-only' in v[1], (k, v)
