"""W1 guards (N2's, kept), each case in its own process so that a crash shows as a signal.

1. A model read before the path table is attached raises a Python error (ValueError naming
   ``nalm_w1.attach``) for making an item -- exported and compiled.
2. Two items cannot share one kernel book: reassigning item A's book to item B raises on B's
   first kernel call (RuntimeError naming the owner) -- compiled.
3. A book and a path table cannot be pickled (TypeError).
4. The months run in order, each once: a kernel entry for month t before month t - 1 closed
   raises (RuntimeError), no wrong number.

usage:  python -m pytest -q test_guards_w1.py      (needs the build in W1_BUILD)
"""
import json
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PY = sys.executable
BUILD = Path(os.environ.get('W1_BUILD', '/root/alm_build/m2/w1/cybuild'))

PRELUDE = r'''
import sys, json, pickle
sys.path.insert(0, %(here)r)
sys.setrecursionlimit(100000)
import wenv, nalm_w1 as nw
nw.kernel()
def load(kind):
    if kind == 'cy':
        sys.path.insert(0, %(cy)r)
        import NW1_nomx_cy as M
    else:
        sys.path.insert(0, %(build)r)
        import NW1_nomx as M
    return M.mx_model
def attached(m):
    rec = nw.load_tape('0_rule_100')
    path = nw.open_path(0, 100)
    refs, tb = nw.path_tab(path, rec)
    nw.attach(m, refs, tb)
    return tb
def err(f):
    try:
        f()
        return 'no error'
    except Exception as e:
        return [type(e).__name__, str(e)[:200]]
'''


def run_case(body):
    src = PRELUDE % dict(here=str(HERE), cy=str(BUILD / 'cy'), build=str(BUILD)) + body
    p = subprocess.run([PY, '-c', src], capture_output=True, text=True, timeout=900, cwd=str(HERE))
    assert p.returncode == 0, 'exit %d (signal if < 0)\n%s' % (p.returncode, p.stderr[-3000:])
    return json.loads(p.stdout.strip().splitlines()[-1])


def _record(name, res):
    out = HERE / 'results' / 'guards.json'
    d = json.loads(out.read_text()) if out.exists() else {}
    d[name] = res
    out.write_text(json.dumps(d, indent=1))


def test_not_attached_nomx():
    r = run_case("m = load('nomx')\nprint(json.dumps({'item': err(lambda: m.Run[1.0].value(0))}))")
    _record('not_attached_nomx', r)
    assert r['item'][0] == 'ValueError' and 'nalm_w1.attach' in r['item'][1]


def test_not_attached_cy():
    r = run_case("m = load('cy')\nprint(json.dumps({'item': err(lambda: m.Run[1.0].value(0))}))")
    _record('not_attached_cy', r)
    assert r['item'][0] == 'ValueError' and 'nalm_w1.attach' in r['item'][1]


def test_shared_book_cy():
    r = run_case(r'''
m = load('cy')
tb = attached(m)
a = m.Run[1.0]
a.value(3)
b = m.Run[2.0]
b.bk = a.bk
res = {'shared': err(lambda: b.value(0)), 'a_still': a.value(5)}
print(json.dumps(res))''')
    _record('shared_book_cy', r)
    assert r['shared'][0] == 'RuntimeError' and 'two items cannot share' in r['shared'][1]


def test_pickle():
    r = run_case(r'''
m = load('cy')
tb = attached(m)
a = m.Run[1.0]
a.value(0)
print(json.dumps({'book': err(lambda: pickle.dumps(a.bk)), 'table': err(lambda: pickle.dumps(tb))}))''')
    _record('pickle', r)
    assert r['book'][0] == 'TypeError' and r['table'][0] == 'TypeError'


def test_month_order():
    r = run_case(r'''
from nkern import kreal as kr
m = load('cy')
tb = attached(m)
bk = kr.WBook(tb, 7.0)
res = {}
res['pre_before_open'] = err(lambda: kr.k_pre(bk, 7.0, 0))
kr.k_open(bk, 7.0, 1e6, 0.0)
res['close_before_plan'] = err(lambda: kr.k_close(bk, 7.0, 0))
res['pre_skipping'] = err(lambda: kr.k_pre(bk, 7.0, 2))
res['wrong_key'] = err(lambda: kr.k_pre(bk, 8.0, 0))
res['month_range'] = err(lambda: kr.k_pre(bk, 7.0, 600))
print(json.dumps(res))''')
    _record('month_order', r)
    for k in ('pre_before_open', 'close_before_plan', 'pre_skipping'):
        assert r[k][0] == 'RuntimeError', k
    assert r['wrong_key'][0] == 'RuntimeError' and r['month_range'][0] == 'IndexError'
